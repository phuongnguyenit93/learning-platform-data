# N+1 When Generating Embedded Resources in Spring HATEOAS

An endpoint may return only a single page of an order list, yet building the representation triggers dozens or hundreds of SQL queries. This situation typically arises when the assembler iterates through each entity, reads lazy associations to build embedded resources, and Hibernate fetches the related data with a separate query for each item.

This is the **N+1 query** problem. Spring HATEOAS does not generate N+1 on its own; the root cause lies in how the application loads data before and during mapping entities to representations. This lesson uses an order list with embedded customer and items to analyze the cause, choose a fetch plan, handle pagination, and verify the actual query count.

## 1. Embedded Resources Can Expose Data Access Costs

Suppose an API returns a list of orders. Each order has:

- Basic fields such as order number, status, and total amount.
- A customer summary.
- A list of line items, each with product name and quantity.
- `self`, `customer`, and `items` links.

A HAL representation might look like this:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "number": "ORD-0042",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/42"
          },
          "customer": {
            "href": "/orders/42/customer"
          },
          "items": {
            "href": "/orders/42/items"
          }
        },
        "_embedded": {
          "customer": {
            "id": 7,
            "displayName": "Nguyen Van An"
          },
          "items": [
            {
              "id": 501,
              "productName": "Mechanical Keyboard",
              "quantity": 1
            }
          ]
        }
      }
    ]
  }
}
~~~

The client receives all the required data in one response. However, constructing the response may require reading multiple tables. If each association read emits a separate SQL statement, the query count scales with the number of orders or line items.

Two costs must be distinguished:

- **Database query count**: the number of round trips the application makes to the database.
- **Representation size**: the amount of data serialized and transferred over the network.

Eliminating N+1 does not automatically shrink the response. Conversely, embedding too much data can bloat the response even with a single query. Both the fetch plan and the embedded scope need optimization.

## 2. What Is an N+1 Query?

N+1 occurs when an application executes one query to fetch N root records, and then triggers N more queries to fetch related data.

For example, an endpoint loading 20 orders:

~~~sql
-- First query: fetch 20 orders
select id, number, status, customer_id
from orders
where status = 'PAID';

-- Then each order loads its customer with a separate query
select id, display_name from customers where id = 7;
select id, display_name from customers where id = 8;
select id, display_name from customers where id = 9;
-- ... continuing for the remaining orders
~~~

The query count is:

\[
Q(N) = 1 + N
\]

With N = 20, the application can run 21 queries. With N = 100, the query count climbs to 101 even though the endpoint only changed the page size.

If the assembler also reads a lazy collection for each order, the query count can grow further:

\[
Q(N) = 1 + N_{\text{customer}} + N_{\text{line collections}} + M_{\text{product}}
\]

Here, `N_line collections` is the number of order-line collections initialized per order. If each line item also accesses a lazy product, the query count further depends on the total number of items and how many products are not yet loaded in the persistence context.

N+1 is especially insidious because the response still has the correct data. Only latency and database load spike dramatically as the item count grows.

## 3. Why Do Assemblers Easily Trigger N+1?

An entity may declare lazy associations:

~~~java
@Entity
class Order {

    @Id
    private Long id;

    private String number;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // getters
}
~~~

When the repository loads a list of Orders, Hibernate may fetch only the columns of the `orders` table and create proxies or persistent collections for the associations.

The assembler reads associations to build the representation:

~~~java
OrderModel toModel(Order order) {

    String customerName = order.getCustomer().getDisplayName();

    List<ItemModel> items = order.getLines().stream()
        .map(line -> new ItemModel(
            line.getId(),
            line.getProduct().getName(),
            line.getQuantity()
        ))
        .toList();

    return new OrderModel(
        order.getId(),
        order.getNumber(),
        customerName,
        items
    );
}
~~~

When `getCustomer()`, `getLines()`, or `getProduct()` is called, Hibernate can execute SQL to initialize the association. If the assembler is invoked sequentially for each order, those accesses repeat per item.

The problem does not lie in creating a Link or calling `toModel()` itself. The problem is that the mapping traverses an object graph that was not loaded for the endpoint's needs.

## 4. Pinpointing Where Queries Originate

N+1 can appear across multiple stages:

| Stage | Example |
|---|---|
| Repository | Loads a list of entities without loading needed associations |
| Assembler | Calls getters on lazy associations to build embedded data |
| HAL builder | Receives an entity or lazy collection and iterates over it to embed |
| Representation processor | Reads associations to enrich fields or links |
| JSON serialization | Serializer invokes lazy getters while writing the response |
| Service loop | Calls a repository once per entity |

Observe the SQL emitted across the entire request, not just inside the repository method. A repository may execute a single query, while the assembler and serializer emit many more queries afterward.

Link builders use `methodOn(...)` to create a controller proxy and build URIs. Creating this proxy does not invoke the real controller method and should not query the database. If a controller method or helper is called directly via normal code in the assembler, that is another execution path that must be checked.

## 5. Bad Example: Querying Repositories Inside an Assembler

An implementation pattern prone to N+1 is injecting repositories into an assembler:

~~~java
@Component
class OrderModelAssembler {

    private final CustomerRepository customerRepository;
    private final OrderLineRepository lineRepository;

    OrderModelAssembler(
            CustomerRepository customerRepository,
            OrderLineRepository lineRepository) {
        this.customerRepository = customerRepository;
        this.lineRepository = lineRepository;
    }

    OrderModel toModel(Order order) {

        Customer customer = customerRepository
            .findById(order.getCustomer().getId())
            .orElseThrow();

        List<OrderLine> lines =
            lineRepository.findByOrderId(order.getId());

        return new OrderModel(
            order.getId(),
            order.getNumber(),
            customer.getDisplayName(),
            lines.stream()
                .map(this::toItemModel)
                .toList()
        );
    }
}
~~~

When `toModel()` runs for each order, the assembler makes two repository calls. With 30 orders, those two calls alone can issue 60 queries, not counting the initial query and product loading.

An assembler should focus on converting already-available data into representations and building links. Deciding which data to load belongs in the query/service layer, where the full requirements of the endpoint are visible.

## 6. Fetch Plans Must Be Driven by the Representation

Before changing queries, determine exactly which data the response needs.

For example, an order list endpoint needs:

| Data in Representation | Source |
|---|---|
| id, number, status, total | orders |
| customer.id, customer.displayName | customers |
| item.id, item.quantity, item.unitPrice | order_lines |
| item.productName | products |
| self, customer, items links | URIs built from routes and IDs |

From this list, design a fetch plan that loads only the required associations. Do not load the entire entity graph just because the entity has many relationships.

A useful rule of thumb is: **each read use case has its own query plan**. A list endpoint, a detail endpoint, and a reporting endpoint may need different subsets of data even when all read from the Order table.

## 7. Solution 1: Fetch Join for Appropriate Associations

JPQL fetch join instructs the persistence provider to load an association in the same query as the root entity.

For example, when customer and an items collection are needed for a bounded set of orders:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @Query("""
        select distinct o
        from Order o
        left join fetch o.customer
        left join fetch o.lines line
        left join fetch line.product
        where o.status = :status
        """)
    List<Order> findForRepresentation(
        @Param("status") OrderStatus status
    );
}
~~~

This query fetches the order, customer, line, and product in a single SQL join statement. The assembler can traverse the already-initialized associations without issuing separate queries per order.

Use `left join fetch` when an order must still appear even if it has no customer or no items yet. Use `join fetch` when the association is mandatory and records lacking that association should be excluded.

`distinct` expresses non-duplicated root entities in JPQL when a collection join produces multiple result rows for the same order. Even so, the SQL result may still contain multiple rows because each line item produces a joined row.

### Do Not Arbitrarily Fetch-Join Multiple Collections in Parallel

Suppose Order has both `lines` and `payments`. Fetching both collections in one query can create a Cartesian product between the two element sets.

A single order with 5 lines and 4 payments can produce 20 result rows for that one order. As the number of collections and elements grows, the intermediate data volume can vastly exceed the final data to be serialized.

Hibernate also warns that fetching multiple to-many associations in parallel can cause Cartesian products and poor performance. Consider DTO projections or loading each collection via a separate query by ID set.

## 8. Solution 2: EntityGraph for Use-Case-Specific Fetch Plans

Spring Data JPA supports `@EntityGraph` to specify associations to load for a repository method.

Example:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines",
        "lines.product"
    })
    Optional<Order> findWithDetailsById(Long id);
}
~~~

When a detailed representation is needed for a single order, an entity graph clearly declares the associations required by that use case.

You can use a named entity graph defined on the entity or a dynamic graph via `attributePaths`. Nested paths such as `lines.product` describe multi-level associations.

EntityGraph describes a fetch plan for the persistence provider. It does not guarantee in every case that all data will be loaded in exactly one SQL statement. Inspect the actual SQL, especially when the graph contains large collections or multiple to-many associations.

EntityGraph typically fits detail endpoints or a bounded set of associations. For paginated lists with multiple collections, consider the two-step loading strategy in a later section.

## 9. Solution 3: DTO Projections to Fetch Only Needed Representation Data

If the assembler only needs a few fields, loading full entities is unnecessary. Spring Data JPA supports DTO projections so queries return objects containing only the necessary data.

Declare the read models:

~~~java
package com.example.orders.read;

import java.math.BigDecimal;

public record OrderSummaryRow(
    Long id,
    String number,
    Long customerId,
    String customerName,
    BigDecimal total
) {}
~~~

~~~java
package com.example.orders.read;

import java.math.BigDecimal;

public record OrderLineRow(
    Long orderId,
    Long id,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}
~~~

The repository loads summaries using a constructor expression:

~~~java
public interface OrderReadRepository
        extends Repository<Order, Long> {

    @Query("""
        select new com.example.orders.read.OrderSummaryRow(
            o.id,
            o.number,
            c.id,
            c.displayName,
            o.total
        )
        from Order o
        left join o.customer c
        where o.status = :status
        """)
    List<OrderSummaryRow> findSummariesByStatus(
        @Param("status") OrderStatus status
    );
}
~~~

Another repository loads all line items for the list of IDs:

~~~java
public interface OrderLineReadRepository
        extends Repository<OrderLine, Long> {

    @Query("""
        select new com.example.orders.read.OrderLineRow(
            line.order.id,
            line.id,
            product.name,
            line.quantity,
            line.unitPrice
        )
        from OrderLine line
        join line.product product
        where line.order.id in :orderIds
        order by line.order.id, line.id
        """)
    List<OrderLineRow> findRowsByOrderIds(
        @Param("orderIds") Collection<Long> orderIds
    );
}
~~~

Two queries can fetch the data for the entire list. The first query fetches summaries and customers; the second fetches all line items along with product names for the order ID list.

The result requires no entity graph initialization, and the assembler never touches lazy getters.

## 10. Grouping Data by ID Instead of Querying per Order

After obtaining both result sets, the service groups line items by order ID.

~~~java
Map<Long, List<OrderLineView>> itemsByOrder =
    lineRows.stream().collect(
        Collectors.groupingBy(
            OrderLineRow::orderId,
            LinkedHashMap::new,
            Collectors.mapping(
                row -> new OrderLineView(
                    row.id(),
                    row.productName(),
                    row.quantity(),
                    row.unitPrice()
                ),
                Collectors.toList()
            )
        )
    );
~~~

Then combine them with the summaries:

~~~java
List<OrderView> views = summaries.stream()
    .map(row -> {
        CustomerSummaryView customer =
            row.customerId() == null
                ? null
                : new CustomerSummaryView(
                    row.customerId(),
                    row.customerName()
                );

        return new OrderView(
            new OrderSummaryView(
                row.id(),
                row.number(),
                row.total()
            ),
            customer,
            itemsByOrder.getOrDefault(row.id(), List.of())
        );
    })
    .toList();
~~~

The query count no longer depends linearly on the number of orders. For a non-empty list, the service runs one query for summaries and one query for line items.

If the list is empty, skip the second query. Do not execute an `IN (...)` query with an empty ID list because syntax and behavior can vary across providers or databases.

## 11. Solution 4: Two-Step Loading for Paginated Endpoints

Fetch-joining a collection directly in a paginated query can cause the database to return multiple rows per root entity. An order with multiple line items appears across multiple SQL rows, preventing the provider from applying a simple page limit as it does when loading only the root entity.

Hibernate often must fetch the entire joined result and paginate in memory, or emit a warning, depending on configuration and version. If a SQL limit were applied directly to joined rows, an order's collection could even be truncated. That is why caution is needed when combining `Page<Order>` with collection fetch joins.

A safer strategy is:

1. Query the page of order IDs or summaries.
2. Fetch all required associations for the page's ID set in a second query.
3. Group the data by order ID.
4. Map into view models preserving the original page order.

With DTO projections, the summary query can return `Page<OrderSummaryRow>`:

~~~java
@Query(
    value = """
        select new com.example.orders.read.OrderSummaryRow(
            o.id,
            o.number,
            c.id,
            c.displayName,
            o.total
        )
        from Order o
        left join o.customer c
        where o.status = :status
        """,
    countQuery = """
        select count(o)
        from Order o
        where o.status = :status
        """
)
Page<OrderSummaryRow> findPageSummaries(
    @Param("status") OrderStatus status,
    Pageable pageable
);
~~~

The service loads line items only for the IDs on the page:

~~~java
@Transactional(readOnly = true)
public Page<OrderView> findPage(
        OrderStatus status,
        Pageable pageable) {

    Page<OrderSummaryRow> page =
        orderReadRepository.findPageSummaries(status, pageable);

    if (page.isEmpty()) {
        return page.map(row -> toView(row, List.of()));
    }

    List<Long> ids = page.getContent().stream()
        .map(OrderSummaryRow::id)
        .toList();

    Map<Long, List<OrderLineView>> itemsByOrder =
        loadItemsByOrder(ids);

    return page.map(row ->
        toView(
            row,
            itemsByOrder.getOrDefault(row.id(), List.of())
        )
    );
}
~~~

In this example, the summary query and the items query are the two main data queries. `Page` may need an additional count query to compute total elements; thus the total SQL count is usually two or three depending on whether Spring Data needs to run the count query.

If the client only needs to know whether a next page exists without the total element count, consider `Slice` to avoid the count query.

When the second query uses `where id in :ids`, results are not guaranteed to preserve input ID order. Preserve order from `page.getContent()` when assembling data, as shown in `page.map(...)` above.

## 12. Solution 5: Batch Fetching When All Associations Cannot Be Joined

Sometimes a join fetch produces a result set that is too large, or multiple collections create an unacceptable Cartesian product. Hibernate provides batch fetching to group multiple lazy associations into a single `IN` query.

Example:

~~~java
import org.hibernate.annotations.BatchSize;

@Entity
class Order {

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @BatchSize(size = 32)
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

Or configure a default for lazy associations:

~~~properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
~~~

When the application traverses multiple uninitialized associations within the same persistence context, Hibernate can load a batch of associations in one query instead of one query per association.

If there are N collections and batch size B, the number of collection-loading queries is typically close to:

\[
Q_{\text{batch}} \approx \left\lceil \frac{N}{B} \right\rceil
\]

Plus the query for root entities and other associations.

Batch fetching reduces round trips, though it does not load every association in a single query. It is a mitigation for N+1 when fetch join or projection does not fit. Measure query counts and batch sizes against real data.

`@BatchSize` is a Hibernate-specific annotation, not part of the JPA standard. It applies to lazy associations while the persistence context remains active when those associations are accessed.

## 13. Do Not Use EAGER to Fix N+1

Switching an association from LAZY to EAGER is rarely the right fix.

`FetchType.EAGER` requires the provider to load the association when the entity is fetched, but does not force the provider to use a join in the same SQL statement. The provider may issue secondary queries per association and still produce N+1.

EAGER on an entity also forces use cases that do not need the association to load extra data, making the object graph large and unpredictable.

Keep mappings lazy by default where appropriate, and define fetch plans per query or use case using fetch join, EntityGraph, projections, or batch fetching.

## 14. Separate Data-Reading Transactions from Serialization

A common mistake is returning JPA entities from a controller and letting Jackson read lazy associations while serializing the response.

If Open Session in View is enabled, the persistence context may remain open during serialization. The request succeeds, yet SQL keeps firing after the controller has returned.

The configuration:

~~~properties
spring.jpa.open-in-view=false
~~~

helps catch cases early where a controller returns an entity with unloaded associations. In that setup, build DTOs/view models inside the service transaction.

Example:

~~~java
@Service
class OrderQueryService {

    @Transactional(readOnly = true)
    public List<OrderView> findViews(OrderStatus status) {
        // Query the necessary data and build OrderView here.
    }
}
~~~

`readOnly = true` does not eliminate N+1 by itself. It only marks the transaction as read-only and may allow the persistence provider to optimize certain operations. The fetch plan must still be designed properly.

When the service returns plain DTOs, the serializer no longer needs to initialize lazy associations. The assembler can run outside the transaction without emitting SQL.

## 15. Building HAL Embedded Resources from Preloaded Data

Spring HATEOAS provides `HalModelBuilder` to construct representations following the HAL structure. The builder can embed an object or collection under a specified relation.

Example view models:

~~~java
public record OrderSummaryView(
    Long id,
    String number,
    BigDecimal total
) {}

public record CustomerSummaryView(
    Long id,
    String displayName
) {}

public record OrderLineView(
    Long id,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderView(
    OrderSummaryView summary,
    CustomerSummaryView customer,
    List<OrderLineView> items
) {}
~~~

The assembler accepts only preloaded `OrderView` instances:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderHalAssembler implements
        RepresentationModelAssembler<OrderView, RepresentationModel<?>> {

    @Override
    public RepresentationModel<?> toModel(OrderView order) {

        Long id = order.summary().id();

        Link self = linkTo(
            methodOn(OrderController.class).one(id)
        ).withSelfRel();

        Link customerLink = linkTo(
            methodOn(OrderController.class).customer(id)
        ).withRel("customer");

        Link itemsLink = linkTo(
            methodOn(OrderController.class).items(id)
        ).withRel("items");

        HalModelBuilder builder = HalModelBuilder
            .halModelOf(order.summary())
            .link(self)
            .link(itemsLink)
            .embed(order.items(), LinkRelation.of("items"));

        if (order.customer() != null) {
            builder.preview(order.customer())
                .forLink(customerLink);
        }

        return builder.build();
    }
}
~~~

`preview(...).forLink(...)` creates a customer preview inside `_embedded` while advertising the corresponding link relation. `embed(collection, relation)` places the items list into `_embedded` under the `items` relation.

The assembler neither calls repositories nor reads JPA associations. It only converts already-loaded data into a HAL model and builds URIs. As a result, database query count does not increase with the number of models built.

## 16. Using CollectionModel and RepresentationModelAssembler at the Right Scope

For a simple collection representation, `RepresentationModelAssembler` provides `toModel()` and `toCollectionModel()` to transform domain objects into representation models.

~~~java
CollectionModel<OrderModel> model =
    orderModelAssembler.toCollectionModel(orders);
~~~

This standardizes item model creation and collection links. However, `toCollectionModel()` does not optimize database queries on its own. If `toModel()` reads lazy associations, N+1 still occurs for every element.

Make sure the assembler's input has been loaded with an appropriate fetch plan or converted to DTOs. The assembler is a hypermedia mapping layer, not a place to run per-item queries.

For HAL, `HalModelBuilder` fits when explicit control over `_embedded` and previews is needed. For standard collection resources, `CollectionModel` and an assembler are usually simpler.

## 17. Distinguishing Embedded Data from Link-Only Representations

Not every relationship needs full embedded data.

You can provide only the customer link:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/orders/42/customer"
    }
  }
}
~~~

Clients load the customer only when actually needed. This reduces the data queried and response size, at the cost of clients potentially making an extra HTTP request.

A small preview often strikes a better balance:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/orders/42/customer"
    }
  },
  "_embedded": {
    "customer": {
      "displayName": "Nguyen Van An"
    }
  }
}
~~~

Embed only the fields clients need for display or decision-making. There is no need to embed the entire customer entity, addresses, payment history, and every customer association inside each order.

## 18. Checking for N+1 Using Hibernate Statistics

Do not evaluate query plans solely by reading code. Measure the number of prepared SQL statements in an integration test or during real request execution.

Hibernate statistics can be enabled in the test environment:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Example integration test using Hibernate `Statistics`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class OrderRepresentationQueryTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    EntityManager entityManager;

    @Autowired
    EntityManagerFactory entityManagerFactory;

    @Test
    void createsEmbeddedRepresentationsWithoutNPlusOne() throws Exception {

        // Fixtures are created earlier in the test.
        entityManager.flush();
        entityManager.clear();

        SessionFactory sessionFactory =
            entityManagerFactory.unwrap(SessionFactory.class);

        Statistics statistics = sessionFactory.getStatistics();
        statistics.clear();

        mockMvc.perform(
                get("/orders")
                    .param("status", "PAID")
                    .param("page", "0")
                    .param("size", "20")
                    .accept(MediaTypes.HAL_JSON)
            )
            .andExpect(status().isOk());

        long statementCount =
            statistics.getPrepareStatementCount();

        assertThat(statementCount).isLessThanOrEqualTo(3L);
    }
}
~~~

MockMvc executes the entire MVC request, including the service query, assembler, and serialization. With a two-step fetch plan, the three expected queries are the summary page query, the line items query for all IDs, and the count query if Spring Data needs to run it. If query count rises with the number of orders or line items, recheck the assembler and fetch plan.

Statistics are SessionFactory-level metrics. If tests run in parallel, other tests can alter the counters. Isolate query-count tests, avoid running them concurrently with tests sharing the same SessionFactory, or use request/thread-scoped SQL tracking tools.

## 19. Checking Query Count Across Collection Sizes

A test that only checks whether an endpoint returns HTTP 200 cannot detect N+1. Check query count as item count grows.

Expected comparison example:

| Order Count | N+1 Design | Batch-Loading Design |
|---:|---:|---:|
| 5 | 6 or more | Around 2–3 |
| 20 | 21 or more | Around 2–3 |
| 100 | 101 or more | Around 2–3 |

Exact numbers depend on count queries, associations, and batch sizes. What must be verified is that query count does not increase by one per order or per item.

In addition to query count, monitor:

- Total database time.
- Number of rows returned from joins.
- Response payload size.
- Mapping and serialization duration.
- Memory consumption when constructing embedded collections.
- Number of follow-up requests clients must make if switching from embedded to link-only.

A single query returning hundreds of thousands of rows due to a Cartesian product is not an optimization. The goal is to minimize round trips while keeping result sets reasonably sized.

## 20. Signs That a Fetch Plan Is Unsuitable

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Query count scales with order count | Lazy association loaded inside loop | Check getters in assembler |
| Query count scales with line count | Product or line association loaded individually | Check nested associations |
| Slow response despite low query count | Join returns too many rows or response is huge | Inspect execution plan and payload |
| Memory spikes when loading a page | Embedding oversized collection or loading many entities | Limit embedded data and use pagination |
| LazyInitializationException when OSIV is disabled | Mapping reads association outside transaction | Build DTOs inside service transaction |
| Queries fire after controller returns | Jackson or processor reads lazy properties | Return fully populated representation DTOs |
| Duplicated item data | Joining multiple collections creates Cartesian product | Split queries or group by ID |
| Pagination returns abnormal element counts | Collection fetch join combined with limit/offset | Query page IDs/summaries first, then load associations |

## 21. Choosing a Strategy by Endpoint Type

| Endpoint | Typically Suitable Strategy |
|---|---|
| Single order detail | EntityGraph or fetch join for required associations |
| Small, unpaginated list | Fetch join on one appropriate collection or DTO projection |
| Large paginated list | Page summaries + items query by ID set |
| Multiple to-many collections | Split queries, DTO projections, or batch fetching |
| Embedded with only a few fields | DTO projection |
| Lazy associations unsuitable for joins | Batch fetching to reduce round trips |
| Workflow-specific data shapes | Dedicated query/read model per representation |

No single annotation solves every N+1 problem. Choose based on entity count, association cardinality, pagination needs, and how much data clients actually require.

## 22. Checklist When Building Embedded Representations

Before finalizing a Spring HATEOAS endpoint with embedded resources, verify:

1. All fields and embedded relations required in the response have been listed.
2. Each association has been classified as to-one or to-many.
3. The assembler does not call repositories per entity.
4. The fetch plan loads only required associations.
5. Multiple collections are not fetch-joined in parallel if there is Cartesian product risk.
6. Pagination is not applied directly on a collection fetch-join query.
7. For large pages, DTO projections or two-step ID loading have been considered.
8. Lazy associations are accessed inside a controlled transaction.
9. The serializer receives DTOs/view models instead of an incomplete JPA entity graph.
10. Query counts are verified with a sufficiently large number of entities.
11. Payload size and serialization time are also measured.
12. Relations and links are still generated correctly after separating queries from the assembler.

N+1 when creating embedded resources usually comes from the assembler or serializer accessing unloaded associations. When the fetch plan is designed around the representation, the service can load data in batches, group by ID, and convert to DTOs before Spring HATEOAS builds the HAL model. This approach keeps query counts stable as lists grow while helping control payload size, pagination, and hypermedia structure.

## References

- [Spring HATEOAS Reference — HAL ModelBuilder](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.building)
- [Spring HATEOAS API — HalModelBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html)
- [Spring HATEOAS API — RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring Data JPA — EntityGraph](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/EntityGraph.html)
- [Spring Data — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Hibernate ORM User Guide — Association fetching and batch fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/)
- [Hibernate ORM — A Short Guide, Association fetching](https://docs.hibernate.org/stable/orm/introduction/html_single/#fetching)
