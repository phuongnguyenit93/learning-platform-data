# Using EAGER for Every Relationship to Fix LazyInitializationException

When a Hibernate application throws `LazyInitializationException`, a common knee-jerk reaction is to switch every association to `FetchType.EAGER` so Hibernate loads all data upfront. This approach sometimes makes the exception disappear on a specific screen, but usually creates much bigger performance problems: every time an entity is loaded, it may pull in a wide data graph, extra SQL statements, N+1 queries, more objects on the heap, and longer connection hold times.

**Setting all relationships to EAGER is not the right fix for LazyInitializationException.** You need to determine what data is actually needed for each use case, load that data inside the transaction using an explicit fetch plan, and then return a DTO or fully prepared data outside the persistence boundary.

This lesson belongs to the **Common Pitfalls** chapter of the *Data Persistence Relational Access ORM Hibernate* module. It explains why lazy loading fails, JPA default fetch types, the impact of EAGER, ways to fetch data at the right time via JOIN FETCH, EntityGraph, DTO projections, and Hibernate utilities, as well as how to organize transactions, OSIV, SQL testing, and error diagnosis.

## 1. Lazy Loading and Common Errors

Hibernate generally does not load every association immediately when reading an entity. For a lazy association, the provider may create a proxy or persistent collection representing the related data. The actual data is read when code accesses the association.

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

When reading `Order`:

~~~java
Order order = entityManager.find(Order.class, 100L);
~~~

Hibernate may load the `Order` row first, while `Customer` and `lines` are not yet loaded. While the `Session` is still active, accessing:

~~~java
String customerName = order.getCustomer().getName();
int lineCount = order.getLines().size();
~~~

can cause Hibernate to execute additional SQL to fetch the data.

The problem arises if code accesses an association after the `Session` has closed or the entity has become detached:

~~~java
Order order = orderService.loadOrder(100L);

// The service has finished its transaction and the Session may have closed.
String name = order.getCustomer().getName();
~~~

If `Customer` is an uninitialized proxy, Hibernate no longer has a `Session` to run the query. It may throw `LazyInitializationException`.

A commonly seen message:

~~~text
org.hibernate.LazyInitializationException:
could not initialize proxy - no Session
~~~

For collections, the message may mention that the collection could not be initialized because there is no `Session`.

## 2. Session, Persistence Context, and Detached Entities

An entity is managed by Hibernate when it belongs to the persistence context of an active `Session`/`EntityManager`.

~~~text
                 persist()
   New entity  ------------->  Managed entity
                                   |
                                   | Session closes,
                                   | clear(), detach()
                                   v
                              Detached entity
                                   |
                                   | merge()
                                   v
                         Managed copy in new context
~~~

- **New/transient:** a new object, not yet managed by a persistence context.
- **Managed/persistent:** an entity currently managed by a `Session`/`EntityManager`.
- **Detached:** an entity that was previously managed but no longer belongs to that persistence context.
- **Removed:** an entity marked for deletion in the persistence context.

Lazy proxies or collections typically need a persistence context to load uninitialized data. When an object is detached, already-loaded fields can still be read; uninitialized associations may not be readable.

**`LazyInitializationException` does not mean the data does not exist.** It means Hibernate cannot perform lazy loading at the moment the code requests the data.

## 3. Why Shouldn't You Switch Every Relationship to EAGER?

Suppose an `Order` links to `Customer`, `OrderLines`, `Payments`, `Shipment`, `Notes`, and other associations:

~~~text
Order
  |-- Customer
  |     |-- Addresses
  |     |-- Contacts
  |
  |-- OrderLines
  |     |-- Product
  |     |     |-- Category
  |     |     |-- Reviews
  |
  |-- Payments
  |-- Shipment
  |     |-- TrackingEvents
  |
  |-- Notes
~~~

If associations are declared EAGER across the board, a use case that only needs the order number and customer name can still cause Hibernate to load large amounts of unnecessary data.

Consequences can include:

1. More SQL because the provider loads associations via secondary SELECTs.
2. N+1 queries when loading a list of entities.
3. Multiplied rows when joining multiple to-many associations.
4. More managed entities and collections in the L1 cache.
5. Higher heap allocation, GC pressure, and hydration time.
6. Longer transaction duration and JDBC connection hold times.
7. Increased lock/wait exposure if transactions do more work.
8. Complex query plans and more data transferred over the network.
9. Difficulty predicting SQL generated by a repository call.
10. A small endpoint loading a much larger graph than actually needed.

**EAGER is a requirement on association fetch semantics, not a guarantee that Hibernate will always use a single SQL JOIN.**

## 4. FetchType EAGER Does Not Mean JOIN FETCH

Two notions must be kept separate:

- **Fetch timing/requirement:** whether an association needs to be initialized eagerly or can be lazy.
- **Fetch strategy/SQL plan:** whether Hibernate uses a JOIN, separate SELECTs, batching, or another approach to fetch the data.

`FetchType.EAGER` requires the provider to supply the association with eager fetch semantics when the entity is fetched. The provider may use a join or secondary selects depending on the query, mapping, and dialect.

Example JPQL query selecting only `Order`:

~~~java
List<Order> orders = entityManager.createQuery(
    "select o from Order o",
    Order.class
).getResultList();
~~~

If `Order` has an EAGER association and the query does not fetch-join that association, Hibernate still has to satisfy the eager requirement. It may issue additional SELECTs after the main query. When the list has many `Order`s, those secondary SELECTs can create N+1.

Therefore:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

does not guarantee the SQL will always be:

~~~sql
select o.*, c.*
from orders o
join customers c on c.id = o.customer_id;
~~~

Inspect the actual SQL and query plan rather than inferring from the annotation alone.

## 5. Default Fetch Types in Jakarta Persistence

Jakarta Persistence defines different defaults by association type:

| Mapping | Default fetch type |
| --- | --- |
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |
| `@Basic` | `EAGER` |

For to-one associations, `EAGER` is the default if unspecified. For to-many, `LAZY` is the default.

This causes many applications to accidentally have EAGER fetching even though the developer did not write the annotation parameter:

~~~java
@ManyToOne
private Customer customer; // Default EAGER

@OneToMany(mappedBy = "order")
private List<OrderLine> lines; // Default LAZY
~~~

In applications that need fetch plan control, it is usually best to declare them explicitly:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

### LAZY Has Varying Levels of Strictness

According to Jakarta Persistence, `LAZY` is a hint to the provider, whereas `EAGER` is a requirement. The provider may fetch earlier when required by mapping or runtime needs.

Hibernate supports lazy to-one via proxies or bytecode enhancement depending on the case. For some one-to-one associations—especially inverse/optional ones—lazy loading capability also depends on mapping and enhancement. Therefore, verify the actual SQL; do not assume every `LAZY` annotation guarantees no early query.

## 6. EAGER on To-One Can Also Cause N+1

Example:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @ManyToOne // EAGER by default
    private Customer customer;
}
~~~

A query fetching 100 `Order`s can produce:

~~~text
1 query fetching 100 Orders
100 secondary selects fetching Customers
----------------------------------------
101 SQL executions
~~~

Hibernate may choose a different fetch plan in some situations, but you should not rely on an assumption that EAGER always joins.

If a list endpoint needs customer names, define an explicit fetch query or DTO projection. Global EAGER mapping forces every use case to pay the association cost, even use cases that do not need it.

## 7. EAGER Does Not Guarantee the Entire Object Graph Is Ready

Suppose:

~~~text
Order
  |-- Customer (EAGER)
        |-- Addresses (LAZY)
              |-- Country (LAZY)
~~~

Loading `Order` may initialize `Customer`, but `Addresses` remains lazy. Accessing:

~~~java
order.getCustomer()
     .getAddresses()
     .get(0)
     .getCountry()
     .getName();
~~~

can still throw `LazyInitializationException` if a deeper association is uninitialized and the `Session` has closed.

Switching every association on every entity to EAGER to avoid errors will cause the graph to grow wider over time. That makes fetch behavior across the application hard to control and does not solve the root cause of accessing entities past the persistence boundary.

**You must load the exact graph the use case needs**, not every graph that could possibly exist.

## 8. Mapping Fetch Plan vs. Use-Case Fetch Plan

The mapping describes relationships and default behavior. A specific use case determines which data needs to be fetched.

| Use case | Data needed |
| --- | --- |
| Order list page | Order ID, created date, total, Customer name |
| Order detail page | Order, Customer, OrderLines, Product name |
| Revenue report | Certain scalar/aggregate values |
| Update order status | Order and the status to change |
| CSV export | Columns for the file, no full entity graph needed |
| Notification email | Customer email and some Order details |

An EAGER mapping applies to all use cases. A fetch plan at the query/service level can select the exact associations for each screen or workflow.

This is why mappings should stay relatively lazy and data should be loaded via query-specific plans.

## 9. Approach 1: Use JOIN FETCH When a Query Needs an Association

JPQL/HQL fetch join instructs Hibernate to fetch the association within the query.

~~~java
List<Order> orders = entityManager.createQuery(
    """
    select o
    from Order o
    join fetch o.customer
    where o.status = :status
    """,
    Order.class
)
.setParameter("status", OrderStatus.OPEN)
.getResultList();
~~~

In this example, `Customer` is fetched alongside `Order` for this use case, even though the `Customer` mapping is `LAZY`.

If the association is optional, use `left join fetch` so Orders without the association are not filtered out:

~~~java
Order order = entityManager.createQuery(
    """
    select o
    from Order o
    left join fetch o.customer
    where o.id = :id
    """,
    Order.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

### When to Use It?

- A detail query needs to-one associations.
- You want to avoid lazy access after the `Session` closes.
- You want the SQL/fetch plan visible directly in the query.
- You need precise control over which associations are fetched.

Fetch join is a per-query decision and does not require changing the mapping to EAGER.

## 10. Fetch Joining a Collection

When a collection is needed:

~~~java
Order order = entityManager.createQuery(
    """
    select distinct o
    from Order o
    left join fetch o.lines
    where o.id = :id
    """,
    Order.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

`distinct` expresses the intent to eliminate duplicate root entities in query results. Hibernate 6 includes mechanisms to deduplicate root entities caused by fetch joins in certain entity results; you should still follow appropriate query semantics and version behavior rather than applying `DISTINCT` mechanically to every query.

Joining a collection increases the SQL row count proportionally to the number of elements. If an `Order` has 100 lines, the `Order` data may be repeated across many rows of the result set before Hibernate constructs the object graph.

### Do Not Fetch Join Every Collection at Once

~~~java
select distinct o
from Order o
left join fetch o.lines
left join fetch o.payments
left join fetch o.notes
~~~

If an `Order` has 10 lines, 4 payments, and 5 notes, the join result can produce up to 10 × 4 × 5 = 200 combinations for a single `Order`, depending on cardinality and join conditions. This is row multiplication.

Multiple bag collections can also trigger Hibernate errors such as `MultipleBagFetchException`. Use narrow fetch plans, DTOs, or multiple controlled queries.

## 11. Do Not Paginate Directly with a Collection Fetch Join

A collection fetch join query combined with `setFirstResult`/`setMaxResults` may not align with pagination over root `Order`s because SQL rows are multiplied by the collection. Hibernate may have to paginate in memory or emit warnings/failures depending on configuration/version.

You can enable a guard:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

### Workaround: Page IDs First, Fetch Details Afterward

~~~java
List<Long> ids = entityManager.createQuery(
    """
    select o.id
    from Order o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", OrderStatus.OPEN)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

Then fetch the graph for those page IDs:

~~~java
List<Order> orders = entityManager.createQuery(
    """
    select distinct o
    from Order o
    left join fetch o.customer
    left join fetch o.lines
    where o.id in :ids
    """,
    Order.class
)
.setParameter("ids", ids)
.getResultList();
~~~

An `IN` query does not guarantee preserving the order of the ID list; if ordering matters, re-sort according to the page ID sequence or use a query with explicit ordering. Also handle empty ID lists.

Another option is DTO projection, especially when the page only needs a few fields.

## 12. Approach 2: Use JPA EntityGraph

`EntityGraph` lets you declare a fetch plan without writing fetch joins in JPQL.

~~~java
@Entity
@NamedEntityGraph(
    name = "Order.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(value = "lines", subgraph = "lineGraph")
    },
    subgraphs = {
        @NamedSubgraph(
            name = "lineGraph",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
public class Order {
    // ...
}
~~~

Using the graph:

~~~java
EntityGraph<?> graph = entityManager.getEntityGraph(
    "Order.detail"
);

Map<String, Object> hints = new HashMap<>();
hints.put("jakarta.persistence.fetchgraph", graph);

Order order = entityManager.find(
    Order.class,
    orderId,
    hints
);
~~~

The graph specifies attributes to fetch for that operation. With `fetchgraph`, listed attributes are treated as eager for the operation; unlisted attributes are treated as lazy per graph semantics, although a provider may fetch more.

### Load Graph and Fetch Graph

| Hint | General meaning |
| --- | --- |
| `jakarta.persistence.fetchgraph` | Listed attributes are eager; the rest are treated as lazy |
| `jakarta.persistence.loadgraph` | Listed attributes are eager; the rest retain mapping defaults |

An `EntityGraph` is a fetch plan, not a guarantee that the provider must use a single SQL JOIN.

## 13. Spring Data JPA with @EntityGraph

If the repository uses Spring Data JPA:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines",
        "lines.product"
    })
    Optional<Order> findDetailedById(Long id);
}
~~~

`@EntityGraph` in this example is a Spring Data JPA annotation. It lets you declare associations to fetch for a repository method.

For list endpoints, be careful when the graph contains collections and the query has pagination. `EntityGraph` does not eliminate the row multiplication limitation of collection fetching.

## 14. Approach 3: DTO Projection to Return Only Needed Data

An endpoint often does not need to return a full entity. A DTO projection selects only the required columns.

~~~java
public record OrderSummary(
    Long id,
    String customerName,
    BigDecimal total
) {}
~~~

Query:

~~~java
List<OrderSummary> summaries = entityManager.createQuery(
    """
    select new com.example.store.api.OrderSummary(
        o.id,
        c.name,
        o.total
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """,
    OrderSummary.class
)
.setParameter("status", OrderStatus.OPEN)
.getResultList();
~~~

A DTO is not a managed entity. Required values are placed into the DTO; the serializer does not need to touch lazy proxies/collections.

Advantages:

- Selects only needed columns.
- Does not hold entity graphs in the L1 persistence context.
- Avoids accidental lazy loading during JSON serialization.
- Easy to define an API contract.
- Reduces data transferred over JDBC and heap usage.
- Allows list/report queries to be tuned independently.

For nested collections, you can use two queries: one query fetching the page of `Order` summaries, and another fetching line DTOs by the list of `Order` IDs, then grouping them in the application layer.

## 15. Approach 4: Map Entities to DTOs While the Session Is Still Open

If a use case needs the entity graph, you can still keep mapping inside the service transaction:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderDetailDto getDetail(Long id) {
        Order order = repository.findDetailedById(id)
            .orElseThrow();

        return new OrderDetailDto(
            order.getId(),
            order.getCustomer().getName(),
            order.getLines().stream()
                .map(line -> new OrderLineDto(
                    line.getProduct().getName(),
                    line.getQuantity()
                ))
                .toList()
        );
    }
}
~~~

Here, the associations needed for the DTO must be fetched inside the transaction, for example via `EntityGraph` or an appropriate query. DTO mapping happens **before the transactional method finishes**.

The controller receives the DTO:

~~~java
@GetMapping("/orders/{id}")
public OrderDetailDto detail(@PathVariable Long id) {
    return orderQueryService.getDetail(id);
}
~~~

The controller does not navigate a lazy entity graph.

`@Transactional(readOnly = true)` does not fetch associations by itself. It only sets transaction/read-only hints per Spring/provider configuration; the fetch plan still must be defined.

## 16. Place Transaction Boundaries in the Right Spot

A common cause is that the transaction ends too early:

~~~java
public Order loadOrder(Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

If the repository opens its own transaction and the method returns a detached entity outward, calling code may access lazy associations after the persistence context closes.

A better approach is to create a service use case with a clear transaction:

~~~java
@Transactional(readOnly = true)
public OrderDetailDto loadOrderDetail(Long id) {
    Order order = repository.findDetailedById(id)
        .orElseThrow();

    return mapper.toDetailDto(order);
}
~~~

Principles:

- The transaction starts before loading data.
- A fetch plan is chosen for the use case.
- Necessary lazy associations are read/mapped within the transaction.
- DTOs/value objects leave the service boundary.
- The `Session` closes when the unit of work completes.
- Do not pass `Session`/`EntityManager` out to controllers or background threads.

In Spring proxy mode, transactional methods must be invoked through the proxy in the way supported by the framework. Self-invocation within the same bean may not trigger the transaction interceptor.

## 17. Why Not Open Sessions Manually Everywhere?

A temporary workaround:

~~~java
Session session = sessionFactory.openSession();
// load entity, access associations
session.close();
~~~

If the lifecycle is managed accurately, an open `Session` allows lazy loading. However, opening `Session`s arbitrarily in controllers/mappers can create:

- Multiple uncoordinated sessions/transactions.
- Hard-to-control connection lifecycles.
- Long-lived persistence contexts.
- Inconsistency with the Spring transaction manager.
- Difficulty testing and rolling back.
- Connection leaks if not closed on every exception path.

With Spring Data JPA, prefer transaction boundaries at the service layer and let the framework manage `EntityManager`. Native Hibernate apps can manage `Session` themselves, but must maintain a clear unit-of-work lifecycle.

## 18. Does Open Session in View (OSIV) Solve It?

Open Session in View keeps the `EntityManager`/`Session` open throughout a web request, which can allow lazy loading when a controller or JSON serializer accesses an association.

This can make some `LazyInitializationException`s disappear, but has trade-offs:

- Queries can be emitted while serializing the response.
- Controllers/serializers can accidentally cause N+1.
- SQL is no longer confined to the service transaction.
- Latency becomes unpredictable.
- Sessions/persistence contexts live longer.
- Database access can happen after the business transaction.
- It becomes difficult to know what graph an endpoint actually needs.

OSIV **is not the default answer for fetch planning**. It may fit certain web applications with clear policies, but should not be relied on to mask all lazy access.

For APIs that require control over query count and transaction boundaries, it is usually best to disable OSIV after migrating to DTOs/fetch plans in services. If disabling it, fix places doing lazy loading outside services first.

## 19. Why Can EAGER Make the Error Disappear While Creating N+1?

Suppose a list page has 100 `Order`s. A developer changes:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

The screen stops throwing the exception because `Customer` is loaded with eager semantics. However, Hibernate may execute:

~~~text
SELECT ... FROM orders;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
...
~~~

That is still N+1 if the provider executes a secondary select for each `Customer`.

A specific query with fetch join expresses the intent properly:

~~~java
select o from Order o join fetch o.customer
~~~

**EAGER changes the default mapping for all use cases; fetch join changes the fetch plan for one specific query.**

## 20. EAGER Can Increase Row Multiplication

If a root entity has multiple to-many associations and those associations are fetched in the same query, SQL results can multiply rows.

~~~text
Order #100:
  8 lines
  3 payments
  4 notes

Joining all three collections:
  8 × 3 × 4 = 96 potential rows
~~~

Even though Hibernate eventually constructs one `Order` object, the database still processes the rows and the driver transfers duplicate data. When associations are large, memory and hydration CPU can spike sharply.

Do not replace blanket EAGER with blanket `JOIN FETCH`. Choose associations according to screen and cardinality.

## 21. Using Hibernate.initialize() Selectively

In some cases, code needs a specific lazy collection without changing the query/mapping:

~~~java
Order order = entityManager.find(Order.class, orderId);

Hibernate.initialize(order.getLines());

List<OrderLine> lines = order.getLines();
~~~

`Hibernate.initialize()` must be called while the collection/proxy is still attached to an open `Session`. If the entity is detached, calling this method cannot re-find the `Session` on its own and will generally still throw `LazyInitializationException`.

You can check status:

~~~java
boolean initialized =
    Hibernate.isInitialized(order.getLines());
~~~

This is a Hibernate-specific API. Use it for deliberate cases; do not call `initialize` in a large loop if doing so creates N+1.

`Hibernate.initialize(collection)` initializes the collection itself; associations inside each element may remain lazy. If a DTO needs the `Product` name of each `OrderLine`, fetch `Product` or map it while the `Session` is open.

## 22. Batch Fetching Instead of Global EAGER

When needing to load many lazy associations of the same type, Hibernate can use batch fetching to reduce the number of SELECTs.

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines;
~~~

Or configure a default:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

Instead of one SELECT per collection, Hibernate can group identifiers into a batch query depending on capability/version/driver.

Batch fetching is useful when associations are only accessed in certain use cases. It keeps the mapping lazy while reducing round trips when multiple proxies/collections are initialized.

The batch size value should be benchmarked. Too large a value can create huge `IN` clauses or load more data than needed.

## 23. Fetch Profiles and Other Hibernate Mechanisms

Hibernate also has its own fetch plan mechanisms such as fetch profiles and mapping-level fetch options. They can be useful when an application needs to enable a group of associations by use case.

Whichever mechanism is chosen, the principles remain the same:

- Identify the data the use case needs.
- Enable the fetch plan at the appropriate operation.
- Measure SQL and row counts.
- Keep the transaction/persistence context open while mapping data.
- Return DTOs when entity semantics are not needed externally.

Do not stack multiple overlapping fetch mechanisms without inspecting the final SQL.

## 24. To-One LAZY and Bytecode Enhancement

With `@ManyToOne` or `@OneToOne`, lazy loading can be implemented via proxies or bytecode enhancement depending on the mapping.

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

When accessing `getCustomer()`, Hibernate can initialize the proxy if the `Session` is still active.

There are cases where the provider needs to know whether an association exists, or an inverse/optional association makes proxying difficult. Bytecode enhancement can improve lazy loading capabilities for certain mappings.

However:

- `LAZY` is a hint under Jakarta Persistence.
- The provider may fetch earlier.
- Proxy/enhancement behavior depends on the Hibernate version.
- Proper build enhancement is required if the project uses it.
- Enhancement should not become a workaround for returning entity graphs directly from APIs.

Verify SQL and runtime behavior on actual mappings.

## 25. Do Not Serialize Entity Graphs Directly to JSON

A controller returning an entity:

~~~java
@GetMapping("/orders/{id}")
public Order get(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

The JSON serializer may invoke getters:

~~~text
order.getCustomer()
order.getLines()
line.getProduct()
product.getCategory()
...
~~~

If the `Session` has closed, it may throw `LazyInitializationException`. If OSIV is open, the serializer may trigger bursts of SQL and N+1.

A cleaner API solution:

~~~java
@GetMapping("/orders/{id}")
public OrderDetailDto get(@PathVariable Long id) {
    return orderQueryService.getDetail(id);
}
~~~

The DTO contains only fields allowed to be public and loaded per the fetch plan. This reduces the risk of exposing internal fields, serialization cycles, and unintended queries.

## 26. When Can EAGER Be Used?

EAGER is not always wrong. It can be reasonable when:

- The association is genuinely always needed for almost every entity load.
- Cardinality is low and stable.
- Query plans are measured and do not produce N+1.
- It does not unintentionally pull in a deep graph.
- Integration tests prove SQL and latency are acceptable.

A small to-one association that is almost always needed may fit EAGER in some domains. However, the default EAGER on `@ManyToOne`/`@OneToOne` does not mean developers must keep that default.

For relationships that can grow large like `@OneToMany`/`@ManyToMany`, `LAZY` is usually the safer choice to avoid loading unnecessary collections.

## 27. When to Choose Each Solution?

| Need | Typically appropriate solution |
| --- | --- |
| Detail query needing a to-one | JOIN FETCH or EntityGraph |
| Detail query needing a small collection | JOIN FETCH/EntityGraph, measure row count |
| List page needing a few fields | DTO projection |
| List page needing a to-one name | DTO join or fetch join to-one |
| List page needing a collection | Page IDs then fetch, or separate DTO query |
| A collection needing deliberate initialization | `Hibernate.initialize` inside Session |
| Many lazy collections of the same type accessed | Batch fetching |
| Entity used outside transaction | Map to DTO/value object before detaching |
| Legacy web app relying on OSIV | Gradually move fetch logic into service boundary |
| Association always small and always needed | Can consider EAGER after measuring |

## 28. Complete Example: LAZY Entities, Query-Selected Graph

Mapping:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
~~~

Repository:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines",
        "lines.product"
    })
    Optional<Order> findDetailedById(Long id);
}
~~~

DTO:

~~~java
public record OrderDetailDto(
    Long id,
    String customerName,
    List<OrderLineDto> lines
) {}

public record OrderLineDto(
    String productName,
    int quantity
) {}
~~~

Service:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderDetailDto getDetail(Long id) {
        Order order = repository.findDetailedById(id)
            .orElseThrow();

        List<OrderLineDto> lines = order.getLines().stream()
            .map(line -> new OrderLineDto(
                line.getProduct().getName(),
                line.getQuantity()
            ))
            .toList();

        return new OrderDetailDto(
            order.getId(),
            order.getCustomer().getName(),
            lines
        );
    }
}
~~~

The repository fetch plan ensures the requested associations are loaded within the transaction. The service maps to a DTO before the persistence context closes. Entity mappings stay `LAZY` for other use cases.

## 29. List Endpoint Example Using DTO Projection

A list page may not need the `Order` entity:

~~~java
public record OrderListItem(
    Long id,
    String customerName,
    Instant createdAt,
    BigDecimal total
) {}
~~~

Query:

~~~java
@Query(
    """
    select new com.example.store.api.OrderListItem(
        o.id,
        c.name,
        o.createdAt,
        o.total
    )
    from Order o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """
)
Page<OrderListItem> findSummaryPage(
    OrderStatus status,
    Pageable pageable
);
~~~

Spring Data may generate a count query or require declaring a count query depending on JPQL/complexity. DTO projection keeps the list endpoint from hydrating `OrderLines`, `Payments`, or unnecessary graphs.

If `customer` is optional, use `left join` instead of `join` and an appropriate DTO constructor.

## 30. Mistakes in Hasty Fixes

### Anti-pattern A: Switching everything to EAGER

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;

@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
~~~

Loads unneeded data for every use case, risks N+1, and creates large graphs.

### Anti-pattern B: Enabling OSIV just to make the exception disappear

~~~properties
spring.jpa.open-in-view=true
~~~

Can mask transaction boundary bugs and cause queries to run during serialization. If keeping OSIV, you must understand and control the query lifecycle.

### Anti-pattern C: Calling getters outside the Session

~~~java
Order order = service.findOrder(id);
return order.getLines().size();
~~~

The entity is detached and the collection is uninitialized.

### Anti-pattern D: Initializing every association in a loop

~~~java
for (Order order : orders) {
    Hibernate.initialize(order.getCustomer());
    Hibernate.initialize(order.getLines());
}
~~~

Can turn into N+1. Use batch fetching, a graph, or an appropriate query.

### Anti-pattern E: Merging a detached entity just to get lazy data

`merge()` copies the state of a detached entity into a managed instance. It is not a fetch plan API for populating all associations. Re-query the entity with the right fetch plan.

### Anti-pattern F: Keeping Sessions alive indefinitely

Keeping a `Session` open long-term so every proxy can always lazy-load bloats the persistence context, retains references, and causes concurrency/lifecycle issues.

## 31. Diagnosing LazyInitializationException

When encountering the exception, identify the association and timing of access:

1. Which proxy/entity type does the stack trace point to?
2. Which collection/association is uninitialized?
3. Which service/repository loaded the entity?
4. Where did the transaction end?
5. Was the `Session` closed, cleared, or detached before the getter ran?
6. Was the getter called by a controller, mapper, template, or JSON serializer?
7. Is OSIV enabled or not?
8. Does the use case actually need that association?

Example:

~~~text
failed to lazily initialize a collection of role:
com.example.Order.lines
could not initialize proxy - no Session
~~~

This indicates `Order.lines` was uninitialized when code accessed it and no `Session` was available.

Do not catch the exception and return an empty list. That turns a fetch/lifecycle bug into an incorrect data response.

## 32. Checking Whether an Association Is Already Loaded

Hibernate:

~~~java
boolean loaded = Hibernate.isInitialized(order.getLines());
~~~

Jakarta Persistence:

~~~java
boolean loaded = entityManagerFactory
    .getPersistenceUnitUtil()
    .isLoaded(order, "lines");
~~~

These APIs are useful for diagnostics/tests. Do not use them to drive business logic like "if not loaded, skip the data"; the use case should explicitly declare the data it needs.

`PersistenceUnitUtil.isLoaded` has overloads for checking entities and attributes; specific semantics follow the Jakarta Persistence API.

## 33. Testing Query Count to Catch EAGER/N+1

A test should verify not only the right response, but also the number of SQL statements.

With Hibernate Statistics:

~~~java
Statistics statistics = sessionFactory.getStatistics();

statistics.clear();

orderQueryService.getDetail(orderId);

long statements = statistics.getPrepareStatementCount();
~~~

Expected numbers depend on test setup, cache state, provider version, and fetch plan. Do not hard-code a global threshold for all use cases; define meaningful baselines for specific queries.

For a list of 50 `Order`s, test:

- Does statement count grow linearly with the number of `Order`s?
- Is there a separate SELECT per `Customer`?
- Does collection fetching produce excessive rows?
- Does the DTO projection select only needed columns?
- Does SQL count stay stable when increasing page size?

You can use a datasource proxy or SQL capture in integration tests to observe actual queries.

## 34. Testing After Disabling OSIV

If the application plans to disable OSIV, integration tests should simulate the exact lifecycle:

1. Call the transactional service.
2. Service returns a DTO or entity per contract.
3. Transaction ends and persistence context closes.
4. Serialize the response or access the object outside the service.
5. Verify no unexpected lazy loading occurs.
6. Verify the response still contains all required fields.

A test that only invokes a repository method inside a test transaction can hide bugs because the test framework keeps the persistence context open longer than a real request.

## 35. Batch Fetching Does Not Replace Fetch Planning

Suppose an endpoint loads 100 `Order`s, then accesses `Customer` on each `Order`. Batch fetching can group lazy loads into a handful of queries instead of 100 queries.

However, if the endpoint only needs the customer name, a DTO query can be more efficient because:

- It does not instantiate 100 `Order` entities if unnecessary.
- It does not hold `Customer` entities in L1.
- It fetches only the needed ID/name.
- The query shape is easier to optimize.

Batch fetching is a tool to reduce round trips when lazy associations are needed, not a reason to skip use-case fetch design.

## 36. EntityGraph Does Not Guarantee a Single SQL Statement

An `EntityGraph` asks the provider to load specified attributes according to graph semantics. The provider still retains the right to choose an appropriate SQL fetch strategy.

After adding an `EntityGraph`, measure SQL statement count, returned rows, result set size, hydration time, memory impact, pagination behavior, query plan, and index usage.

If an `EntityGraph` includes multiple to-many collections, it can still cause row multiplication or secondary selects. Do not treat a graph as a "turn on performance" annotation.

## 37. LazyInitializationException in Mappers and Serializers

A mapper can accidentally call lazy getters:

~~~java
OrderDto toDto(Order order) {
    return new OrderDto(
        order.getId(),
        order.getCustomer().getName(),
        order.getLines().stream()
            .map(line -> line.getProduct().getName())
            .toList()
    );
}
~~~

This mapper is only safe if all needed associations are loaded while the `Session` is open.

If the mapper is invoked after the transaction, it can throw `LazyInitializationException`. Place the mapper inside a transactional service or use a projection query to construct the DTO directly.

Mapping libraries such as MapStruct do not automatically make lazy associations safe; generated code still invokes getters.

## 38. Lazy Loading and Circular Serialization

Bidirectional mapping:

~~~java
class Order {
    private Customer customer;
}

class Customer {
    private List<Order> orders;
}
~~~

JSON serialization can traverse:

~~~text
Order -> Customer -> Orders -> Customer -> Orders -> ...
~~~

This can cause recursion, load an oversized graph, or expose unintended data.

DTOs let you choose the direction and depth of the response. Jackson annotations like ignore/back-reference can handle certain serialization cycles, but do not replace fetch planning and API modeling.

## 39. What Not to Do When Facing This Error

| Knee-jerk reaction | Problem |
| --- | --- |
| Switch all associations to EAGER | Loads wide graphs and adds query overhead |
| Enable OSIV without measuring | Lazy queries run in view/serialization |
| Catch exception and return empty collection | Hides bugs and returns wrong data |
| Open a global Session | Not thread-safe, persistence context bloats |
| Call initialize for every entity in a loop | Can cause N+1 |
| Merge detached object to fetch | Not a fetch plan |
| Serialize entity directly | Triggers lazy loads/cycles |
| Disable transaction management | Does not fix persistence lifecycle |

## 40. Proper Troubleshooting Workflow

~~~text
LazyInitializationException
          |
          v
Identify uninitialized association
          |
          v
Find where Session/transaction ended
          |
          v
Does the use case need that association's data?
          |
      +---+---+
      |       |
     No      Yes
      |       |
      v       v
Remove the   Choose a fetch plan
access       JOIN FETCH / EntityGraph
             DTO projection / batch
                 |
                 v
             Map DTO inside transaction
                 |
                 v
             Session closes at proper scope
                 |
                 v
             Test SQL count and response
~~~

Steps:

1. Read the stack trace to identify the association.
2. Determine whether the use case needs the association.
3. If not needed, remove the getter/access in the mapper/serializer.
4. If needed, load the association within a transaction using an appropriate fetch plan.
5. If only a few fields are needed, use a DTO projection.
6. Map the entity to a DTO before the `Session` closes.
7. Measure SQL count and result size to avoid N+1/row multiplication.
8. Test with OSIV disabled if that is the target architecture.

## 41. Very Large Associations Need Pagination

If an `Order` has hundreds of thousands of `OrderLine`s, loading the entire collection is unreasonable even when the `Session` is open and no exception occurs.

Instead of:

~~~java
order.getLines().forEach(this::process);
~~~

query by page/chunk:

~~~java
List<OrderLineRow> page = entityManager.createQuery(
    """
    select new com.example.OrderLineRow(
        line.id,
        line.productName,
        line.quantity
    )
    from OrderLine line
    where line.order.id = :orderId
      and line.id > :lastId
    order by line.id
    """,
    OrderLineRow.class
)
.setParameter("orderId", orderId)
.setParameter("lastId", lastId)
.setMaxResults(500)
.getResultList();
~~~

This is an illustrative projection example; constructor/types must match the actual entity. Large datasets should be processed in pages rather than initializing the entire collection just to avoid a lazy exception.

## 42. Fetching and Transaction Consistency

A wider fetch plan can also change when data is read. If associations are loaded via secondary SELECTs inside a transaction with a given isolation level, reads may observe database state according to that isolation level's semantics.

Do not assume a join and multiple SELECTs always have identical consistency across every isolation level/database.

For use cases requiring snapshot consistency, choose transaction isolation and query strategy based on business requirements. EAGER is not a tool for guaranteeing consistency.

## 43. Performance Trade-Offs of the Options

| Approach | Advantages | Risks/limitations |
| --- | --- | --- |
| EAGER mapping | Association requested early | Applies broadly, secondary selects/N+1 |
| JOIN FETCH to-one | Clear SQL, fewer round trips | May widen rows |
| JOIN FETCH to-many | Fetches collection in query | Row multiplication, pagination issues |
| EntityGraph | Fetch plan separated from JPQL | Provider still chooses SQL strategy |
| DTO projection | Fetches only needed columns, no L1 entity graph | No managed entity semantics |
| Batch fetching | Reduces lazy-load query count | May still load unneeded entities |
| `Hibernate.initialize` | Explicitly loads a proxy/collection | Needs open Session; loop risks N+1 |
| OSIV | Allows lazy access during request | Late queries, hard to control |
| Transaction service + DTO | Clear boundary, stable response | Requires designing DTO/fetch query |

## 44. Comparing Three Endpoints

### Endpoint A: Order summary

Only needs ID, date, and Customer name. DTO projection is a natural choice:

~~~java
select new OrderSummary(o.id, o.createdAt, c.name)
from Order o
join o.customer c
where o.status = :status
~~~

### Endpoint B: Order detail

Needs Customer and Lines. Use `EntityGraph` or selective fetch join, and map to DTO inside the transaction.

### Endpoint C: Export millions of OrderLines

Do not load an `Order` graph with all `Line`s. Use keyset pagination/DTOs/JDBC streaming in chunks, maintain proper Session/transaction boundaries, and monitor memory.

The same entity model can have three different fetch plans. That is why global EAGER mapping is usually unsuitable.

## 45. Fetch Plan Design Checklist

- Is the association actually needed in this use case?
- Is the full entity needed or only a few scalar fields?
- Is the cardinality to-one or to-many?
- Can a DTO projection be used?
- If using fetch join, will result rows be heavily multiplied?
- Are you paginating a collection fetch join?
- Does the EntityGraph load too deep a graph?
- Are there N+1 secondary selects?
- Is the DTO mapped inside the transaction?
- Do controllers/serializers invoke lazy getters?
- Is the Session shared or held open too long?
- Is OSIV masking queries outside the service?
- Does batch fetching fit the access pattern?
- Have SQL count, row count, and latency been measured?

## 46. Self-Check Exercises

**1. When does `LazyInitializationException` usually occur?** When code accesses an uninitialized proxy/collection while no `Session` is available.

**2. Is switching every association to EAGER a good fix?** No; it can load too much data and cause N+1.

**3. Does EAGER mean JOIN?** No; the provider may use secondary selects.

**4. What is the default of `@ManyToOne`?** EAGER.

**5. What is the default of `@OneToMany`?** LAZY.

**6. Is `@OneToOne` LAZY always guaranteed?** LAZY is a hint; behavior depends on provider/mapping/enhancement.

**7. If a list only needs Customer name, what should be used?** DTO projection or controlled to-one fetch query.

**8. What problems can `JOIN FETCH` on a collection cause?** Row multiplication and incorrect/difficult pagination.

**9. Does `EntityGraph` enforce a single SQL JOIN?** No.

**10. Can `Hibernate.initialize` be used after the Session closes?** No, the proxy/collection needs a `Session` to initialize.

**11. Does batch fetching solve all N+1 issues?** No; it reduces certain lazy-load round trips depending on the access pattern.

**12. Can OSIV hide bugs?** Yes, but it can push SQL into controllers/serialization.

**13. Should entities be serialized directly?** Usually no; DTOs control response shapes and fetch boundaries better.

**14. Does `@Transactional(readOnly=true)` fetch associations automatically?** No; a separate fetch plan is still required.

**15. Does MapStruct automatically solve lazy loading?** No; generated mappers still call getters.

**16. Can already-loaded fields be read on a detached entity?** Yes; uninitialized associations may not be accessible.

**17. Is `merge` a way to fetch associations?** No; `merge` copies state into a managed instance.

**18. How do you check if an association is initialized?** `Hibernate.isInitialized` or `PersistenceUnitUtil.isLoaded`.

**19. What should be tested to detect EAGER causing N+1?** SQL statement count as the number of root entities increases.

**20. For very large collections, what is a reasonable approach?** DTO/keyset pagination or chunk processing, rather than initializing the whole graph.

## 47. Summary

Using `FetchType.EAGER` for every relationship just to make `LazyInitializationException` disappear is a common anti-pattern. It alters fetch behavior across the entire mapping, which can pull in secondary SQL statements, N+1 queries, row multiplication, large object graphs, and memory pressure. Nor does it guarantee that every deep association is initialized.

A sustainable approach:

1. Understand `LazyInitializationException` as accessing lazy data when no `Session` is available.
2. Keep mappings lazy on associations that are not always needed; declare fetch types explicitly.
3. Select data per use case with `JOIN FETCH`, `EntityGraph`, or DTO projections.
4. Keep transaction/service boundaries wide enough to load and map required data.
5. Return DTOs/value objects to controllers instead of serializing entity graphs.
6. Use batch fetching or `Hibernate.initialize` selectively where appropriate.
7. Do not paginate directly over collection fetch joins without handling row multiplication.
8. Treat OSIV as a policy with trade-offs, not a default fix.
9. Measure SQL count, result rows, heap, and latency to catch N+1/overfetching.
10. For very large collections, process in pages/chunks rather than loading the entire graph.

**The goal is to load the right data, at the right time, in the right transaction.** When fetch plans are designed per use case, the application both avoids lazy access outside the `Session` and maintains predictable performance and memory usage.

## References

- [Jakarta Persistence 3.2 Specification — Fetching and entity graphs](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/)
- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 User Guide — Fetching](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM 7.2 Javadocs — LazyInitializationException](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/LazyInitializationException.html)
- [Hibernate ORM 6.6 Javadocs — Hibernate.initialize](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Hibernate.html)
- [Spring Data JPA — EntityGraph](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Spring Framework — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
