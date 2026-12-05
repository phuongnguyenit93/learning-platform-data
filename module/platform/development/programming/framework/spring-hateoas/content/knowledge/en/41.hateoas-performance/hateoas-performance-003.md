# N+1 When Generating Links

In APIs using Spring HATEOAS, a collection endpoint often converts multiple entities into representations containing self links, relations to related resources, and action links. If building each representation triggers a separate database query to read lazy associations or check permissions, the SQL count can scale with the number of items. This is the **N+1 query** problem.

For example, an endpoint returning 50 orders only needs one query to fetch the list, yet the assembler queries the customer for each order. The total query count can become 1 + 50. If the assembler also queries payments or checks cancellation eligibility individually for each order, the query count rises further.

A key distinction: **building URIs with WebMvcLinkBuilder, linkTo(), or methodOn() does not by itself call the database**. N+1 issues usually stem from the data the assembler reads to construct the representation, lazily initialized JPA associations, or repository/service calls placed inside the link-building loop. Optimizing in the right place lets the API preserve hypermedia controls while maintaining stable performance.

## 1. How Does an N+1 Query Form?

N+1 is a query pattern in which the application executes one query to fetch N items, followed by one additional query per item to fetch related data:

~~~text
GET /orders
  Query 1: SELECT * FROM orders
  Query 2: SELECT * FROM customers WHERE id = ?
  Query 3: SELECT * FROM customers WHERE id = ?
  ...
  Query N+1: SELECT * FROM customers WHERE id = ?
~~~

With N orders, the query count grows to roughly 1 + N. If there are multiple independent lazy associations, the total query count can approach 1 + N + N or higher. Rising SQL counts increase round trips, database wait time, connection pool pressure, and endpoint tail latency.

In Spring HATEOAS, N+1 typically shows up in the following places:

- The assembler calls getters on lazy associations such as customer, items, or payments.
- The assembler calls a repository/service on every entity-to-model conversion.
- Conditional link logic accesses lazy data, such as checking whether an order has a payment.
- Authorization policies run a separate database query for each resource.
- Nested representations cause the serializer to touch lazy associations while writing JSON.

Having many links does not automatically mean having N+1. A resource can build many links from already-available IDs without issuing any extra queries.

## 2. Distinguishing Link Generation Cost from Data Fetching Cost

The following snippet creates a self link from the order's ID:

~~~java
Link self = linkTo(methodOn(OrderController.class)
        .one(order.getId()))
        .withSelfRel();
~~~

Spring HATEOAS uses controller mappings to build the URI. The method call on the proxy created by methodOn() records the handler and arguments; it does not execute the controller body, send an HTTP request, or query a repository.

In contrast, the following operations can trigger SQL:

~~~java
String customerName = order.getCustomer().getName();
int itemCount = order.getItems().size();
boolean hasPayment = paymentRepository.existsByOrderId(order.getId());
~~~

The first two getters can initialize lazy proxies/collections. Calling existsByOrderId() definitely issues a separate query if invoked on every iteration. If the assembler uses these results to add relations or affordances, the N+1 issue can be misdiagnosed as link generation cost.

Design principle: **an assembler should turn already-loaded data into a representation**. Deciding which data to load and how to load it belongs to the query/service layer; permission evaluation should use a prepared context or a bulk query.

## 3. Examples That Cause N+1 in an Assembler

Suppose the Order entity has a many-to-one association to Customer. The association is lazily loaded:

~~~java
@Entity
class Order {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    // getters
}
~~~

A simple assembler reads the customer's name to include in the representation:

~~~java
@Component
class OrderModelAssembler {

    EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation representation = new OrderRepresentation(
                order.getId(),
                order.getStatus().name(),
                order.getCustomer().getName());

        return EntityModel.of(
                representation,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomer().getId())).withRel("customer"));
    }
}
~~~

If the repository loads only Order without Customer, each call to getCustomer().getName() can emit a SELECT. When the endpoint maps a collection, Hibernate may run one query for orders and then one customer query per order.

Another anti-pattern is querying inside the assembler:

~~~java
EntityModel<OrderRepresentation> toModel(Order order) {
    Customer customer = customerRepository.findById(order.getCustomer().getId())
            .orElseThrow();

    boolean hasPayment = paymentRepository.existsByOrderId(order.getId());

    // Build representation and links from customer/hasPayment.
}
~~~

If the assembler is invoked N times, the two repository calls can generate up to 2N additional queries. Moving the queries into another helper method while still calling that method inside the loop does not fix N+1.

## 4. Identifying N+1 with SQL Logs and Metrics

Before optimizing, identify which query is repeating and where it is triggered.

In development/test environments, enable Hibernate SQL and bind parameter logging:

~~~properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.properties.hibernate.generate_statistics=true
spring.jpa.open-in-view=false
~~~

Bind parameter loggers may vary by Hibernate version. Do not leave bind logging enabled long-term in production if statements contain sensitive data.

Look for these signs:

- The same SELECT pattern repeating with different IDs.
- Query count growing nearly linearly as collection item count increases.
- The endpoint is slow even though the initial query returns little data.
- SQL appears only when the assembler runs or when the response is serialized.
- Disabling relations/fields backed by lazy associations causes query count to drop sharply.

Hibernate Statistics can report prepared statement counts as well as entity/collection fetches. Tools like datasource-proxy or p6spy can capture per-request query counts, per-query durations, and duplicate SQL. When comparing runs, keep data, caches, and page sizes consistent so results remain meaningful.

## 5. Preloading Associations with EntityGraph

For a to-one association such as Order.customer, a common approach is declaring an EntityGraph on the repository method:

~~~java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRepository extends JpaRepository<Order, UUID> {

    @EntityGraph(attributePaths = "customer")
    @Query("select o from Order o where o.status = :status")
    List<Order> findForRepresentation(@Param("status") OrderStatus status);
}
~~~

EntityGraph instructs the persistence provider to load customer together with orders according to the query's fetch plan. For to-one associations, the provider can usually execute this in a single SQL join, allowing the assembler to read customer without running an extra query per order.

The service fetches the data and maps models:

~~~java
@Service
class OrderQueryService {

    private final OrderRepository repository;
    private final OrderModelAssembler assembler;

    OrderQueryService(OrderRepository repository, OrderModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @Transactional(readOnly = true)
    CollectionModel<EntityModel<OrderRepresentation>> findPendingOrders() {
        List<EntityModel<OrderRepresentation>> models =
                repository.findForRepresentation(OrderStatus.PENDING)
                        .stream()
                        .map(assembler::toModel)
                        .toList();

        return CollectionModel.of(models);
    }
}
~~~

The transaction wraps data loading and model construction. Even so, do not rely on Open Session in View to accidentally load lazy associations while serializing the response. Load the data needed for the representation before leaving the service layer, then map to DTOs.

EntityGraph is a fetch plan, not a directive that every association should become eager. Only include in the graph the associations actually required by the endpoint's representation.

## 6. Using JOIN FETCH for Appropriate Associations

JPQL fetch join is another option:

~~~java
@Query("""
       select o
       from Order o
       join fetch o.customer
       where o.status = :status
       """)
List<Order> findWithCustomerByStatus(@Param("status") OrderStatus status);
~~~

Fetch join loads the association within the same query. For to-one associations, this is often a simple way to avoid N+1. Use LEFT JOIN FETCH if the association can be null and the order still needs to appear in the results.

Be cautious when fetch-joining to-many collections. An order with multiple items multiplies SQL rows; fetching multiple collections can produce a Cartesian product, duplicating data and sharply increasing the amount of data read. Hibernate can deduplicate entities in the persistence context, but the cost of transferring and processing rows still remains.

Do not casually use collection fetch joins directly with pagination. The database paginates over joined rows rather than the parent entity set; Hibernate may fall back to in-memory pagination or emit warnings. For large pages, this both wastes memory and makes results harder to predict.

## 7. Batch Fetching for Lazy Associations

When not all required associations can be joined, Hibernate batch fetching groups multiple lazy keys into an IN query instead of issuing one query per entity.

It can be configured on the association:

~~~java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 50)
private List<OrderItem> items = new ArrayList<>();
~~~

Or configured as an application-wide default:

~~~properties
spring.jpa.properties.hibernate.default_batch_fetch_size=50
~~~

With 120 orders, a batch size of 50 can reduce collection loading from around 120 queries to a handful of batched queries. The exact number depends on the association, persistence context, dialect, and access pattern.

Batch fetching mitigates N+1 but does not necessarily reduce the query count to one. It fits scenarios requiring controlled lazy loading or where joining collections produces too many rows. Measure query count and data volume again after enabling batching.

## 8. Using DTO Projections to Fetch Only Needed Representation Data

If the assembler only needs ID, status, and customer name, loading the full entity graph is unnecessary. A DTO projection can retrieve the exact fields in a single query:

~~~java
public record OrderLinkData(
        UUID id,
        OrderStatus status,
        UUID customerId,
        String customerName) {
}
~~~

The repository uses a constructor projection:

~~~java
@Query("""
       select new com.example.orders.OrderLinkData(
           o.id, o.status, c.id, c.name)
       from Order o
       join o.customer c
       where o.status = :status
       """)
List<OrderLinkData> findLinkData(@Param("status") OrderStatus status);
~~~

The assembler receives the already-populated DTO:

~~~java
@Component
class OrderModelAssembler {

    EntityModel<OrderRepresentation> toModel(OrderLinkData data) {
        OrderRepresentation representation = new OrderRepresentation(
                data.id(), data.status().name(), data.customerName());

        return EntityModel.of(
                representation,
                linkTo(methodOn(OrderController.class)
                        .one(data.id())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(data.customerId())).withRel("customer"));
    }
}
~~~

Projections separate data retrieval from hypermedia construction. They also prevent accidentally triggering lazy loading when the serializer reads an entity. In return, DTO projections must be maintained alongside representation needs; when an endpoint needs different data, a dedicated projection can be created instead of loading the entire aggregate.

## 9. Consolidating Permission and State Checks into Bulk Queries

Another source of N+1 is checking action links via a service for each order:

~~~java
for (Order order : orders) {
    boolean canCancel = permissionService.canCancel(authentication, order.getId());
    // Add cancel link if canCancel.
}
~~~

If canCancel() queries the database on every call, the collection can generate N permission queries. Instead, fetch the set of cancellable IDs in one pass:

~~~java
@Query("""
       select o.id
       from Order o
       where o.id in :orderIds
         and o.owner.username = :username
         and o.status = :status
       """)
Set<UUID> findCancellableOrderIds(
        @Param("orderIds") Collection<UUID> orderIds,
        @Param("username") String username,
        @Param("status") OrderStatus status);
~~~

The service prepares the context once:

~~~java
Set<UUID> cancellableIds = orderRepository.findCancellableOrderIds(
        orderIds, authentication.getName(), OrderStatus.PENDING);

List<EntityModel<OrderRepresentation>> models = orders.stream()
        .map(order -> assembler.toModel(
                order, cancellableIds.contains(order.getId())))
        .toList();
~~~

The assembler simply reads the precomputed boolean to decide whether to add the action link. For policies based on authorities already present in Authentication, checks can run directly in memory without any query. For complex policies, design a bulk policy method that accepts a collection of resource IDs and returns results keyed by ID.

Bulk queries must preserve the system's exact authorization rules. Do not replace an accurate policy with a simpler check just to reduce queries; optimizations must preserve access-control semantics.

## 10. Combining Data for Paginated Collections

For paginated endpoints, avoid direct collection fetch joins when to-many associations must be loaded. A safer pattern uses two steps:

1. Fetch the page of order IDs matching filters and sorting, along with a count query if a Page is needed.
2. Load the representation data for the IDs on that page via a bulk query, then reorder according to the page's ID order.

Repository example:

~~~java
@Query(
    value = "select o.id from Order o where o.status = :status",
    countQuery = "select count(o) from Order o where o.status = :status")
Page<UUID> findPageIds(
        @Param("status") OrderStatus status, Pageable pageable);

@EntityGraph(attributePaths = "customer")
@Query("select o from Order o where o.id in :ids")
List<Order> findPageDetails(@Param("ids") Collection<UUID> ids);
~~~

The service can build models in exact page order:

~~~java
Page<UUID> idPage = repository.findPageIds(status, pageable);

Map<UUID, Order> byId = idPage.isEmpty()
        ? Map.of()
        : repository.findPageDetails(idPage.getContent()).stream()
                .collect(Collectors.toMap(Order::getId, Function.identity()));

Page<Order> orderPage = idPage.map(byId::get);
return orderPage.map(assembler::toModel);
~~~

This illustrates the bulk-load skeleton; the snippet skips the detail query when the page is empty, then maps IDs back to entities in the original page order. You can convert Page<Order> into a PagedModel using PagedResourcesAssembler and map each item through the assembler. The key point is that query count does not grow with the number of items on the page.

If only to-one data is needed, a single Page query with EntityGraph may suffice. For to-many associations, consider projections, batch fetching, or the two-step approach above. Always inspect the actual SQL to ensure the database paginates over the parent ID set.

## 11. Do Not Let the Serializer Trigger Lazy Loading

A subtle bug occurs when a service returns entities directly and the Jackson/HAL serializer reads lazy properties afterward. When Open Session in View is enabled, the session may remain open during serialization, so the request succeeds without error while firing many late SQL queries.

Example of a DTO that accidentally retains an entity:

~~~java
public record OrderRepresentation(UUID id, Customer customer) {
}
~~~

If the serializer traverses into Customer, it can load further associations unexpectedly. Replace it with a flat DTO:

~~~java
public record OrderRepresentation(
        UUID id, String customerName, String status) {
}
~~~

Set spring.jpa.open-in-view=false in tests or appropriate applications to catch lazy access outside transactions. This does not replace fetch planning; it surfaces data-loading boundary bugs early instead of masking them behind a long-lived open session.

## 12. Measuring Query Count in Tests

You can enable Hibernate Statistics in tests and assert that SQL count does not grow linearly with order count. Example with a repository using EntityGraph:

~~~java
import java.util.List;
import java.util.UUID;

import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.hateoas.EntityModel;

import jakarta.persistence.EntityManager;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(properties = {
        "spring.jpa.properties.hibernate.generate_statistics=true",
        "spring.jpa.open-in-view=false"
})
class OrderRepresentationQueryTest {

    @Autowired
    EntityManager entityManager;

    @Autowired
    OrderRepository repository;

    @Test
    void loadsCustomerDataWithoutOneQueryPerOrder() {
        // Fixture creates multiple Orders with distinct Customers before measuring.
        entityManager.flush();
        entityManager.clear();

        SessionFactory sessionFactory =
                entityManager.getEntityManagerFactory().unwrap(SessionFactory.class);
        Statistics statistics = sessionFactory.getStatistics();
        statistics.clear();

        List<Order> orders = repository.findForRepresentation(OrderStatus.PENDING);

        OrderModelAssembler assembler = new OrderModelAssembler();
        List<EntityModel<OrderRepresentation>> models = orders.stream()
                .map(assembler::toModel)
                .toList();

        assertThat(models).hasSameSizeAs(orders);
        assertThat(statistics.getPrepareStatementCount()).isEqualTo(1);
    }
}
~~~

The test assumes the repository query loads customer via EntityGraph and the assembler only reads already-loaded fields. Fixtures must be created before clearing statistics; if the test runs helper queries to verify fixtures, do those before statistics.clear(). Exact query counts may differ when adding filters, tenant lookups, or count queries; set assertions according to the test's query contract.

For paginated endpoints, there is usually at least one page query and one count query. With the two-step ID-and-detail approach, the query count might be two or three, yet it must remain stable when increasing page size within the same bounds. The goal is to detect query count growing per item, not to force every endpoint down to a single SQL statement.

## 13. Optimization Workflow

When a collection endpoint is slow, you can proceed in this order:

1. Measure endpoint duration, query count, total SQL time, and returned row count.
2. Identify repeated queries using SQL logs or a datasource proxy.
3. Locate lazy getters, repository calls, and policy calls in the assembler/mapper.
4. List the exact fields, associations, and link conditions the representation needs.
5. Choose EntityGraph, to-one fetch join, batch fetching, DTO projections, or bulk lookups.
6. Map DTOs/models inside the read transaction; avoid letting the serializer initialize lazy associations.
7. Re-measure with production-like page sizes and data.
8. Verify that relations, affordances, and access permissions remain intact after optimizing.

Do not optimize by removing business links that clients need. Optimize how data used to determine links is fetched and how representations are built.

## 14. Common Mistakes

**Blaming linkTo() for N+1:** link builders construct URIs from mappings; look for queries inside lazy getters or services called during assembly.

**Calling repositories in the assembler per item:** switch to bulk queries or prepare context before the loop.

**Using EAGER on every association:** can load unnecessary data, create huge joins, and slow down other endpoints. Choose fetch plans per use case.

**Fetch-joining multiple collections at once:** can multiply rows and create a Cartesian product. Use batch fetching, projections, or a two-step query.

**Fetch-joining collections with pagination:** easily causes in-memory pagination or unexpected results. Paginate parent IDs first, then bulk-load details.

**Relying on Open Session in View:** the serializer can trigger lazy queries after the service returns. Switch to DTOs and load data intentionally.

**Measuring only duration without counting queries:** N+1 can be hidden by local caches. Measure query count with controlled caching and sufficiently large datasets.

**Optimizing queries while breaking authorization:** bulk permission lookups must be equivalent to the old policy and still re-checked on command endpoints.

## 15. Checklist for Avoiding N+1 When Generating Links

- The assembler does not call repositories/services per entity.
- Links are built from already-available IDs and data; URLs are not assembled from hard-coded conventions.
- To-one associations needed for the representation are loaded via EntityGraph or an appropriate fetch join.
- To-many associations are handled with batch fetching, projections, or separate batched queries.
- Action links use a precomputed permission context or bulk authorization lookup.
- DTOs do not retain lazy entities for the serializer to touch later.
- Pagination does not fetch-join collections arbitrarily.
- Open Session in View is evaluated and explicitly tested.
- SQL logs/metrics show query count does not grow linearly with item count.
- Tests verify both query budgets and hypermedia contents.

N+1 when generating links is usually N+1 when **preparing data for the representation**. Spring HATEOAS can generate hundreds of links from IDs without querying the database; the issue appears when each link depends on a lazy association or an individual permission check. When the query layer preloads required data, the assembler simply turns data into representations, and tests assert query counts across collection sizes, the API can keep hypermedia navigability with stable performance.

## References

- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring Data JPA Reference – EntityGraph](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Hibernate ORM User Guide – Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Spring Boot Reference – Open EntityManager in View](https://docs.spring.io/spring-boot/reference/data/sql.html)
