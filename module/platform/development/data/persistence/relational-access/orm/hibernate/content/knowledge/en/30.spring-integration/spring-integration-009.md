# Open Session in View and Deciding Where Data Loading Is Permitted

When integrating Spring with Hibernate, an API may run fine with `spring.jpa.open-in-view=true` yet throw `LazyInitializationException` after switching to `false`. At the same time, some endpoints that "work fine" with Open Session in View issue hundreds of SQL queries while Jackson serializes JSON, even though the service has only a single query.

The common root of both symptoms is **the boundary where database access is permitted**. Which data does the service fetch? Does the controller only return the response or is it allowed to trigger lazy loading? Can the JSON serializer execute SQL? Does an open `EntityManager` mean a transaction is still open?

**Open Session in View (OSIV)** is a pattern that keeps a Hibernate `Session` or JPA `EntityManager` available during web request handling so `LAZY` associations can be loaded while rendering the view. In Spring Data JPA, the technical name is typically **Open EntityManager in View (OEIV)**. Both variants share a similar goal, though they use different infrastructure.

OSIV can be useful for traditional server-rendered MVC applications. However, it can also:

- Mask the fact that a service did not load enough data for the response.
- Allow SQL to execute inside views, mappers, or JSON serializers.
- Cause N+1 queries that are hard to spot during repository reviews.
- Mix data read at different points in time / transactions.
- Prolong persistence context lifetimes and complicate resource measurement.
- Couple API responses deeply to entity mappings, increasing the risk of bloated payloads or data leaks.

This lesson explains the OSIV lifecycle in **Spring MVC + Spring Data JPA + Hibernate**, when to enable/disable it, how to design fetch plans inside services, DTO projections, `EntityGraph`, pagination, and testing approaches to prove **no queries occur outside intended boundaries**.

---

## 1. Lazy Loading Is the Direct Cause of the Problem

Consider an order model:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}

@Entity
public class Customer {
    @Id
    private Long id;
    private String name;

    protected Customer() {}

    public String getName() { return name; }
}

@Entity
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    private String sku;
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

When executing:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);
```

Hibernate may load the basic columns of `PurchaseOrder` without reading the entire `Customer` or the `lines` collection. The to-one association may be a proxy; the one-to-many collection may remain uninitialized.

When calling:

```java
String customerName =
    order.getCustomer().getName();

int lineCount =
    order.getLines().size();
```

Hibernate may need secondary `SELECT` statements to retrieve `Customer` or `OrderLines`.

**A getter does not always emit SQL.** If the association was already fetched, is present in the persistence context, or is cached via an appropriate mechanism, Hibernate can return the data without querying the database. However, when the association is `LAZY` and still uninitialized, Hibernate needs a `Session`/persistence context capable of loading data.

### 1.1. Entity State and Data Readability

| State | Can read already-loaded basic fields? | Can auto-lazy-load uninitialized ones? |
|---|---|---|
| Managed in an active Session | Yes | Normally yes, per mapping and context |
| Detached after Session closes | Yes | Normally no |
| Detached yet association already initialized | Yes | No lazy load needed for the already-loaded part |
| New transient entity | Java values present | No default lazy database loading mechanism |

A detached entity is not an "unusable" object. It still holds materialized data. `LazyInitializationException` usually arises when code accesses an **uninitialized association** after the entity is no longer attached to a suitable `Session`.

### 1.2. LAZY and EAGER Do Not Define the HTTP Response

`FetchType.LAZY` directs when to load an association. `FetchType.EAGER` instructs the provider to load the association per JPA semantics, yet does not guarantee a single SQL `JOIN`; Hibernate may issue secondary `SELECT` statements and cause N+1.

Therefore, switching every association to `EAGER` just so the API can serialize is a poor fix: it forces unrelated use cases to fetch unneeded data.

## 2. OSIV Extends the Lifetime of Session/EntityManager Across the Request

A typical Spring MVC request:

```mermaid
sequenceDiagram
    participant R as HTTP Request
    participant O as OSIV / OEIV
    participant C as Controller
    participant S as Service
    participant D as Database
    participant V as View / JSON Serializer
    R->>O: Start request
    O->>O: Open and bind EntityManager
    O->>C: Dispatch controller
    C->>S: Call service
    Note over S: @Transactional begins
    S->>D: SELECT root entities
    D-->>S: Managed entities
    Note over S: Service transaction commits/ends
    S-->>C: Return entity
    C-->>V: Response body or template
    V->>D: Lazy SELECT if view touches relation
    D-->>V: Association state
    V-->>R: Response
    O->>O: Unbind and close EntityManager
```

When OEIV is enabled, an `EntityManager` can remain alive after the service transaction so the view/serializer can continue initializing lazy associations.

**OSIV does not automatically extend the business transaction from the service through serialization.** It extends the usability of the persistence context. Lazy `SELECT`s triggered after the service transaction normally **do not run inside that same transaction**, depending on Spring/Hibernate/JDBC transaction handling.

### 2.1. Four Distinct Lifecycles

| Lifecycle | Purpose | Key Point |
|---|---|---|
| HTTP request | Receive/send HTTP | Not guaranteed to stay on a single thread in all async flows |
| EntityManager / Session | Manage persistence context | OSIV can extend it through the view phase |
| `@Transactional` | Commit/rollback, transaction isolation | Usually ends at the service boundary |
| JDBC Connection | Execute SQL | Acquire/release modes depend on Hibernate/driver |

Do not equate **Session open = transaction still running = JDBC connection held continuously**. Hibernate has delayed connection acquisition and release modes depending on version/configuration. Nevertheless, OSIV can still trigger SQL outside service transactions, add latency, and pressure pools on DB access.

### 2.2. Things OSIV Does Not Do Automatically

OSIV does not:

- Start a transaction covering the entire view rendering duration.
- Guarantee all lazy loads see the same data snapshot.
- Eliminate N+1 queries.
- Restrict which relationships get serialized.
- Ensure all exceptions happen before the HTTP body begins writing.
- Create DTOs or enforce authorization on nested fields.
- Turn detached entities into managed entities on another thread.
- Replace service-level `@Transactional`.

Those responsibilities must be solved separately in application architecture.

## 3. OpenEntityManagerInView vs OpenSessionInView

Within the Spring ecosystem exist components:

- `OpenEntityManagerInViewFilter` and `OpenEntityManagerInViewInterceptor` using JPA `EntityManager`.
- `OpenSessionInViewFilter` and `OpenSessionInViewInterceptor` using native Hibernate `Session`.

With Spring Data JPA and `JpaTransactionManager`, the usual integration is **Open EntityManager in View**. Although developers often refer to it simply as "OSIV," you should know the exact component in use when debugging resource binding and transaction participation.

Do not simultaneously register multiple overlapping native/JPA OSIV filters/interceptors on the same request just to "be extra sure." If an application uses custom resource management, verify transaction managers and filter/interceptor ordering explicitly.

### 3.1. Spring Boot Property

```properties
spring.jpa.open-in-view=true
```

or:

```properties
spring.jpa.open-in-view=false
```

In many Spring Boot versions using Servlet MVC + JPA, OSIV may be enabled by default when matching auto-configuration applies. Some versions log a warning if OSIV is enabled without explicit configuration.

Do not assume all Boot versions/stacks share the same default. Check effective configuration, auto-configuration, and application type (Spring MVC/JPA vs. reactive stack).

### 3.2. YAML Equivalent

```yaml
spring:
  jpa:
    open-in-view: false
```

For REST services aiming for clear service-level query boundaries, disabling OSIV is often worth considering. However, prepare fetch plans/DTOs beforehand or concurrently so endpoints do not break with `LazyInitializationException`.

## 4. Example: Controller Directly Returning an Entity

Controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public PurchaseOrder getOne(@PathVariable Long id) {
        return service.findOrder(id);
    }
}
```

Service:

```java
@Service
public class OrderService {
    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder findOrder(Long id) {
        return repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
    }
}
```

### 4.1. When OSIV Is Enabled

- Web infrastructure opens an `EntityManager` for the request.
- The service invokes the repository inside a transaction.
- The service transaction ends and returns the entity.
- The `EntityManager` may still remain open thanks to OSIV.
- Jackson invokes getters to build JSON.
- If Jackson touches uninitialized `customer.name` or `lines`, Hibernate may run additional `SELECT`s.

Illustrative SQL:

```sql
SELECT id, order_code, customer_id
FROM purchase_orders WHERE id = ?;

-- During serialization, additional queries may run:
SELECT id, name
FROM customers WHERE id = ?;

SELECT id, order_id, sku, quantity
FROM order_lines WHERE order_id = ?;
```

SQL appearing after the service returns does not mean it belongs to the same transaction as the initial `SELECT`.

### 4.2. When OSIV Is Disabled

In standard Spring JPA configuration, the `EntityManager` serving the service transaction is closed/unusable after the service returns. The returned entity is detached.

If Jackson touches an uninitialized lazy association, it may hit:

```text
org.hibernate.LazyInitializationException:
could not initialize proxy [...] - no Session
```

The exact message depends on Hibernate version and association type. Endpoints reading only already-loaded basic fields still work. What matters is **data needed by the presentation layer that was not loaded**.

### 4.3. Do Not Look Only at 200 OK Status

With OSIV enabled, an API may not throw errors yet become severely slow. With OSIV disabled, it fails loudly right away. The second case exposes missing fetch plan boundaries, whereas the first masks that gap with extra SQL.

## 5. Service Transaction Boundaries and Read Consistency

A service:

```java
@Transactional(readOnly = true)
public PurchaseOrder getOrder(Long id) {
    return repository.findById(id).orElseThrow();
}
```

runs a read transaction. Once the transaction finishes, a lazy `SELECT` in the serializer is no longer inside that ended service transaction.

Suppose:

1. The service reads `Order` at time T1.
2. The transaction commits/ends.
3. Another transaction modifies the `OrderLines`.
4. Jackson touches `order.getLines()` at T2.
5. Hibernate issues a `SELECT` and may see the newer set of lines.

The response can mix **Order header at T1** with **Lines at T2**.

### 5.1. Persistence Context Is Not a Request-Wide Database Snapshot

The persistence context maintains an entity identity map and managed entity state, yet it does not turn all `SELECT`s after commit into the same snapshot as the prior transaction.

Database isolation such as `READ COMMITTED`, `REPEATABLE READ`, or `SNAPSHOT` also depends on DBMS and transaction settings. If business logic requires a consistent snapshot, load/verify data inside an appropriate transaction or use a dedicated read model/snapshot.

### 5.2. Read-Only Transactions Are Not Magic

`@Transactional(readOnly = true)` is a hint to transaction infrastructure/providers. It can reduce overhead in some Hibernate setups, yet **neither guarantees every DBMS rejects UPDATE** nor ensures business-level snapshot consistency.

Consistency decisions must account for isolation levels, database semantics, and actual queries executed.

### 5.3. Examples Requiring Consistency

Operations such as issuing invoices, confirming payments, computing balances, or returning reconciliation figures must have explicit transaction/read-model designs. Do not let serializers fire lazy `SELECT`s after the service has already made business decisions.

## 6. N+1 Queries: OSIV Permits Them Without Preventing Them

Suppose an API returns 100 orders:

```java
List<PurchaseOrder> orders =
    repository.findAll();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If 100 orders point to 100 unloaded customers, the ORM may execute:

```text
1 SELECT purchase_orders
100 SELECT customers WHERE id = ?
Total ~101 SELECTs
```

In an OSIV-enabled request, an equivalent loop may live inside the JSON serializer or Thymeleaf template. No exception occurs, yet many SQL round-trips happen.

### 6.1. Places That Accidentally Trigger Lazy SELECTs

- Jackson serializing association getters.
- Thymeleaf/FreeMarker reading nested relations.
- MapStruct or manual mappers reading `customer.name`.
- `toString()`, `equals()`, or `hashCode()` written to traverse associations.
- Logging entities/collections.
- HATEOAS assemblers.
- A permission check accessing an association.
- Controller code calling `collection.size()` without realizing it initializes the collection.

Reviewing repository code alone may miss these queries if you only inspect SQL inside the service.

### 6.2. N+1 Can Still Happen with OSIV Disabled

If a service loops over 100 orders and touches 100 lazy relations **inside the transaction**, N+1 still occurs. Disabling OSIV only clarifies boundaries; it does not optimize query counts. Fetch plans remain the service/repository's responsibility.

## 7. Alternative: Service Returns Complete DTOs

Recommended model for REST APIs:

```mermaid
flowchart LR
    A["HTTP Controller"] --> B["Query Service @Transactional"]
    B --> C["Repository: fetch plan / projection"]
    C --> D["Database"]
    D --> C
    C --> B
    B --> E["Complete DTO"]
    E --> F["JSON Serializer: no SQL"]
    F --> G["HTTP response"]
```

DTO definitions:

```java
public record OrderLineDto(
    Long id,
    String sku,
    int quantity
) {}

public record OrderDetailsDto(
    Long id,
    String orderCode,
    String customerName,
    List<OrderLineDto> lines
) {}
```

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id = :id
        """)
    Optional<PurchaseOrder> findForDetails(
        @Param("id") Long id
    );
}
```

Service:

```java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderDetailsDto getDetails(Long id) {
        PurchaseOrder order = repository.findForDetails(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        List<OrderLineDto> lines = order.getLines()
            .stream()
            .map(line -> new OrderLineDto(
                line.getId(),
                line.getSku(),
                line.getQuantity()
            ))
            .toList();

        return new OrderDetailsDto(
            order.getId(),
            order.getOrderCode(),
            order.getCustomer().getName(),
            List.copyOf(lines)
        );
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderQueryService queryService;

    public OrderController(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public OrderDetailsDto details(@PathVariable Long id) {
        return queryService.getDetails(id);
    }
}
```

Every field needed by the JSON serializer is already in the DTO. Entities are only accessed while the service transaction is active.

### 7.1. Why Are DTOs Better Than Just Initializing Entities?

DTOs explicitly define the response contract. Fields that must not be returned to clients are omitted from the DTO. Jackson cannot traverse deeper associations on its own, nor does it depend on how Hibernate proxies/collections serialize.

### 7.2. Do Not Use JOIN FETCH Unconditionally

The example above fits **one order** with a reasonably sized `lines` collection. If an order has 100,000 lines, loading all of them wastes memory and bandwidth. Replace with a paginated lines endpoint or a dedicated DTO query.

With multiple collection fetch joins, SQL can multiply rows as a Cartesian product and trigger `MultipleBagFetchException`. OSIV does not solve those issues.

## 8. Direct DTO Projection Queries for Lists

A list page normally needs only a few columns:

```java
package com.example.orders;

public record OrderSummary(
    Long id,
    String orderCode,
    Instant createdAt,
    String customerName
) {}
```

Spring Data JPA repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select new com.example.orders.OrderSummary(
                o.id, o.orderCode, o.createdAt, c.name
            )
            from PurchaseOrder o
            join o.customer c
            where o.status = :status
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.status = :status
            """
    )
    Page<OrderSummary> findSummaryPage(
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

Service:

```java
@Transactional(readOnly = true)
public Page<OrderSummary> confirmedOrders(
        Pageable pageable) {
    return repository.findSummaryPage(
        OrderStatus.CONFIRMED,
        pageable
    );
}
```

With DTO projections:

- The query selects only required fields.
- No full managed entity graph is built just to render a list.
- No lazy associations exist on the DTO.
- Works with OSIV disabled.
- Both SQL and count query can be reviewed independently.

### 8.1. Pageable and Sorting

If HTTP inputs allow specifying sort fields, use an allowlist and stable ordering. When multiple orders share `createdAt`, include an ID tie-breaker. If joining a collection merely for filtering, check duplication and count semantics.

### 8.2. DTOs Are Not Entities

`OrderSummary` is a value object. It has no dirty checking, cascades, or lazy loading. For updates, the service loads managed entities inside an appropriate write transaction. Do not use DTOs casually as detached entities for `merge()`.

## 9. EntityGraph: Selecting Which Data a Query Loads

Spring Data JPA supports `EntityGraph`:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    @Query("""
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """)
    List<PurchaseOrder> findWithCustomer(
        @Param("status") OrderStatus status
    );
}
```

`@EntityGraph` specifies which associations must be fetched for this method's fetch plan, not a command to "always use one SQL JOIN." Hibernate picks the SQL strategy per query/mapping. It lets services declare fetch needs without turning associations `EAGER` for all use cases.

### 9.1. EntityGraph and OSIV Are Two Different Decisions

- `EntityGraph` chooses **what to fetch**.
- OSIV chooses **how long the persistence context stays usable in the web request**.

An `EntityGraph` does not extend a transaction; OSIV does not define which graph the UI actually needs.

### 9.2. Deep EntityGraphs Can Overfetch

A graph including `customer`, `lines`, `payments`, `shipments`, and nested `lines.product.category` can generate very wide SQL or many secondary `SELECT`s. Always design based on actual cardinality and payload size.

## 10. JOIN FETCH: Good Candidate for To-One, Careful with Collections

To-one:

```java
select o
from PurchaseOrder o
join fetch o.customer
where o.status = :status
order by o.createdAt desc, o.id desc
```

When `customer` is mandatory and the list API always needs it, `JOIN FETCH` avoids N+1. To-one relations generally do not multiply root rows like one-to-many, making them friendlier to pagination when the query is valid.

One collection of a single order:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

SQL still produces one joined row per line. Hibernate 6 can deduplicate root entities in the returned Java `List` for collection fetch joins, yet **does not reduce the SQL row count** by doing so. Fetch collections only when counts are reasonable.

### 10.1. Multiple Collections and Cartesian Explosion

```java
select o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

An order with 30 lines and 8 payments can produce roughly 240 SQL rows. With multiple bag associations, Hibernate may throw `MultipleBagFetchException`.

Changing a `List` to a `Set` merely to dodge the error can alter domain semantics. Splitting queries or batch/subselect fetching collections is usually a cleaner approach.

## 11. Batch Fetching Inside Services

Hibernate offers batch fetching for lazy associations:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 20)
private List<OrderLine> lines = new ArrayList<>();
```

Global setting:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=20
```

When a service initializes collections for a group of owners, Hibernate can load multiple collections of the same role in one or a few `SELECT ... IN (...)` queries instead of one `SELECT` per owner.

### 11.1. Batching Must Still Stay Within the Right Fetch Boundary

If a service needs lines for 20 orders to build DTOs, initialize/map inside the transaction. Batching only cuts round-trips during that process; it does not let DTOs lazy-load after the service returns.

### 11.2. Do Not Confuse with DML Batching

`@BatchSize` and `hibernate.default_batch_fetch_size` govern `SELECT` fetching. `hibernate.jdbc.batch_size` governs JDBC batching of `INSERT`/`UPDATE`/`DELETE`. These two setting groups solve different problems.

## 12. Collection Pagination: OSIV Does Not Make LIMIT Right

Suppose the query is:

```java
select o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

and `setMaxResults(20)` is applied. Because one order can have multiple lines, the SQL result contains multiple rows for the same order. Limiting to 20 SQL rows does not equal 20 distinct root orders with all their lines.

Hibernate may paginate in memory or emit warnings/exceptions depending on version and settings when a collection fetch join is present.

### 12.1. Paginate IDs First, Then Fetch the Graph

Step 1 — fetch the page's root IDs:

```java
List<Long> ids = em.createQuery(
        """
        select o.id
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Step 2 — fetch data for those exact IDs:

```java
List<PurchaseOrder> orders = ids.isEmpty()
    ? List.of()
    : em.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

Then map to DTOs inside the transaction, restoring the order from `ids` because SQL `IN` does not guarantee ordering. For multiple large collections, use batch/subselect or separate queries.

Two queries can observe data changing between statements depending on transaction isolation. When consistent snapshots are required, design appropriate transactions/isolation.

## 13. SQL Running in Views Can Hurt Response Consistency

A scenario:

```text
T1: service loads Order header (status = CONFIRMED)
T2: service transaction ends
T3: another transaction adds an OrderLine
T4: serializer accesses order.lines -> SELECT
T5: response contains T1 header and T4 lines
```

Because OSIV does not keep a service transaction snapshot open through rendering, the response can combine data from different points in time.

Not every API needs a strict point-in-time snapshot; however, for payments, auditing, reconciliation, or critical business decisions, **consistency must be designed into the transaction/read model**, never left to view-time lazy loading.

### 13.1. Read-Only Transactions and Isolation

`@Transactional(readOnly = true)` does not automatically ensure all reads share the same snapshot when the DBMS runs `READ COMMITTED` across multiple statements. When snapshot/repeatable reads are needed, choose DBMS-appropriate transaction isolation and query shapes.

OSIV extends the `EntityManager`; it is not an isolation strategy.

## 14. OSIV and JDBC Connection Lifetime

Some descriptions claim OSIV always holds one JDBC connection from the start of the request until the end of the response. That is an **overgeneralization**.

Hibernate has connection acquisition/release modes; connections can be acquired lazily and released per transaction or statement depending on configuration and provider. Still, OSIV has real impacts:

- The persistence context can outlive the service transaction.
- Lazy SQL can run after slow HTTP/network operations.
- Certain paths can hold connection/transaction resources longer.
- DB round-trips during serialization increase request duration.
- High HTTP concurrency can pressure pools/DBs.

Do not debate solely based on "OSIV always holds connections"; measure:

- Pool active/pending/idle connections.
- SQL statements and latency per HTTP request.
- Transaction duration.
- JDBC connection acquisition/release spans.
- p95/p99 response latency.
- DB session/lock metrics.

### 14.1. Interleaved Remote I/O

```java
@GetMapping("/{id}")
public OrderView details(@PathVariable Long id) {
    PurchaseOrder order = orderService.load(id);

    externalClient.fetchMetadata(id); // Network call.

    return mapper.toView(order); // May trigger lazy SELECT.
}
```

With OSIV enabled, the mapper can issue SQL after a remote call. This makes data read timing and latency hard to control. Defining clear transaction/service boundaries and returning response-ready DTOs is generally better.

## 15. Returning Entities Directly Carries Risks Beyond Lazy Loading

Suppose the entity later gains:

```java
private String internalFraudNote;

@ManyToOne(fetch = FetchType.LAZY)
private StaffMember approvedBy;
```

When returning entities directly, the JSON contract can shift depending on Jackson visibility/annotations. Internal fields or nested relationships can be serialized unintentionally.

### 15.1. Cycles in Bidirectional Relations

```text
Order -> Customer -> orders -> Customer -> ...
```

A JSON serializer traversing both sides can cause infinite recursion or bloated payloads. Jackson annotations can manage cycles, yet explicit DTOs usually guarantee response contracts more cleanly.

### 15.2. Security and Tenant Boundaries

Do not let the serializer decide whether to access every fetchable association. The service must verify authorization/tenant ownership and put only permitted data into the DTO.

OSIV itself does not bypass authorization; **risk arises when response schemas are uncontrolled and entity graphs contain data outside the user's permission scope**.

### 15.3. Jackson Hibernate Module

Some Jackson modules for Hibernate can skip uninitialized proxies or serialize identifiers without force-loading, depending on version/configuration. This can reduce serialization errors, yet does not replace:

- Fetch plans.
- Query count budgets.
- Read consistency.
- DTO API contracts.
- Authorization.

Do not enable a serialization module and consider N+1 and lazy loading solved everywhere.

## 16. Why Should @Transactional Live in the Service?

Transactions normally belong to the business **unit of work**:

- Command service: load/validate/mutate/persist inside a transaction.
- Query service: load data/map DTOs inside a read-only transaction.
- Controller: HTTP request/response orchestration.
- Renderer: converts DTOs into JSON/HTML.

Example:

```java
@Transactional(readOnly = true)
public OrderDetailsDto getDetails(Long id) {
    PurchaseOrder order =
        repository.findForDetails(id).orElseThrow();

    return mapToDetails(order);
}
```

### 16.1. @Transactional on a Controller May Not Cover Serialization

In standard Spring MVC, JSON serialization runs after the controller method returns. Putting `@Transactional` on a controller method does not mean the transaction wraps every step of writing the response body.

Placing data access in services makes code easier to review, test, and reuse.

### 16.2. Spring Proxy Self-Invocation

Example:

```java
@Service
public class OrderService {
    public OrderDetailsDto details(Long id) {
        return loadAndMap(id);
    }

    @Transactional(readOnly = true)
    public OrderDetailsDto loadAndMap(Long id) {
        // Query + DTO mapping
    }
}
```

In proxy-based Spring transaction management, a same-bean method directly calling another `@Transactional` method can bypass proxy advice, preventing the transaction from opening as expected.

Place the transaction on a method called through a Spring proxy or design appropriate bean boundaries. Do not rely on OSIV to mask an unactivated transaction.

### 16.3. @Async and Thread Boundaries

An open transaction on the request thread does not automatically carry over to `CompletableFuture`/thread pools. Async tasks should call a service with its own transaction if DB access is needed and return DTOs, rather than passing lazy proxies from the request expecting OSIV to follow onto another thread.

Spring MVC supports certain async request dispatch mechanisms, yet behavior depends on framework/version; do not treat OSIV as a shared transactional context across all threads.

## 17. Hibernate.initialize(): Use When Needed, Do Not Abuse

Inside a service transaction:

```java
@Transactional(readOnly = true)
public OrderDetailsDto getDetails(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    Hibernate.initialize(order.getCustomer());
    Hibernate.initialize(order.getLines());

    return toDto(order);
}
```

`Hibernate.initialize` is a Hibernate-specific API to initialize a proxy/collection within a valid `Session`. It can be useful when you need to proactively load data without immediately writing a `JOIN FETCH`.

**It does not automatically optimize SQL**:

- Initializing `lines` for 100 orders in a loop causes N+1.
- Initializing a collection does not initialize nested relations of each line.
- Very large collections can consume excessive memory.
- Fetch plans in repositories are usually clearer and faster.

You can check initialization status:

```java
boolean loaded =
    Hibernate.isInitialized(order.getLines());
```

or via JPA:

```java
boolean loaded =
    Persistence.getPersistenceUtil()
        .isLoaded(order, "lines");
```

Still, the service should know which data it needs rather than letting the controller inspect `isLoaded` and decide whether to hit the database.

## 18. enable_lazy_load_no_trans Is Not a General Solution

Hibernate includes a setting in certain releases:

```properties
hibernate.enable_lazy_load_no_trans=true
```

Its purpose is enabling certain kinds of lazy initialization outside normal transaction/session contexts, potentially via temporary sessions or provider-specific mechanisms.

This is not recommended by default: it can trigger SQL outside intended units of work, making performance, N+1, and consistency hard to control. Do not turn it on merely to "silence exceptions" when the real problem is the service returning incomplete data.

Likewise, adding `FetchType.EAGER` everywhere or calling `collection.size()` in controllers is not proper fetch plan optimization.

## 19. Server-Rendered Views: When OSIV Might Be Chosen

Historically, OSIV paired with template views reading lazy associations:

```html
<!-- Thymeleaf illustration with the selected model attribute -->
<span th:text="*{customer.name}"></span>
```

For a small server-rendered MVC app with simple data where views are reviewed alongside database workloads, OSIV can be an intentional convenience choice.

Factors to monitor:

- Which views touch which associations?
- Is total SQL per page measurable?
- How large can collections grow?
- Are snapshot consistency guarantees needed?
- Are sensitive fields exposed on nested relations?
- Does the server have sufficient connection pool headroom?
- When upgrading Hibernate/Spring, do view lazy behaviors shift?

### 19.1. View Models Remain the Sustainable Direction

Controllers can pass a view model prepared by the service:

```java
@GetMapping("/orders/{id}")
public String details(
        @PathVariable Long id,
        Model model) {

    model.addAttribute(
        "order",
        queryService.getDetails(id)
    );

    return "orders/details";
}
```

Templates need not know about Hibernate. When OSIV is disabled, the page still has all required data.

## 20. Background Jobs and Streaming Responses

OSIV is tied to web requests; it is not a transaction boundary for:

- `@Scheduled` jobs.
- Kafka/RabbitMQ consumers.
- Spring Batch steps.
- Background worker threads.
- Out-of-request email rendering.
- Long-running export tasks.

Those flows require explicit transaction/service boundaries.

### 20.1. Large Exports Should Not Retain Full Entity Graphs

When exporting millions of rows:

- Query DTO/scalar projections.
- Paginate/keyset or stream per driver/DBMS capabilities.
- Keep transactions and JDBC resources controlled.
- Flush/clear or choose stateless/read-only strategies where fitting.
- Never serialize lazy entities from a closed `Session`.
- Never keep a request's OSIV open just to export massive datasets.

### 20.2. Spring MVC Async

OSIV interceptors/filters integrate with certain Spring MVC async dispatch mechanisms. Do not state "OSIV is always closed once async starts" for every version, yet do not assume a request-bound `EntityManager` is usable across arbitrary thread pools either.

Design async tasks around independent service transactions and DTOs instead of relying on request lifecycle.

## 21. Errors During the JSON Serialization Phase

A query failure inside the service usually happens before the controller returns and before any response body is written. Exception handlers still have an opportunity to produce an appropriate error status/payload.

If lazy SQL triggers during serialization, an exception can arise **after the controller method has returned**. Depending on buffering/web server behavior, part of the response body may already be flushed, complicating error handling.

Common failures:

- `LazyInitializationException` when no `Session` exists.
- Database timeout/connection failure during a lazy `SELECT`.
- Infinite recursion from bidirectional associations.
- Serialization errors on Hibernate proxies.
- Payload size exceeding limits while traversing large collections.

Preparing complete DTOs inside the service ensures data access errors occur before HTTP body serialization and clarifies failure boundaries.

## 22. First-Level Cache, L2 Cache, and Query Cache Differ from OSIV

These mechanisms answer different questions:

| Mechanism | Question Answered |
|---|---|
| First-level cache | Does this `Session` already hold a managed entity instance for this identity? |
| Second-level entity/collection cache | Is entity/collection state available in the shared cache? |
| Query cache | Are the results for this query + parameters/options cached and still valid? |
| OSIV/OEIV | Does the `EntityManager`/`Session` stay usable during request view/rendering? |
| Fetch plan | Which associations must the query load eagerly? |
| Transaction | Where are unit of work, commit, rollback, and isolation bounded? |

L2/query caches can reduce `SELECT`s, yet do not automatically turn detached proxies into initialized graphs. OSIV allows lazy queries to proceed, yet does not mean those SQL queries are free thanks to caching.

Design the right fetch plan before tuning caches.

## 23. Testing with OSIV Disabled

An integration test can enforce the property:

```java
@SpringBootTest(
    properties = "spring.jpa.open-in-view=false"
)
@AutoConfigureMockMvc
class OrderControllerIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailsDoesNotNeedOsiv() throws Exception {
        mockMvc.perform(
                get("/api/orders/42")
                    .accept(MediaType.APPLICATION_JSON)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(
                jsonPath("$.customerName").isNotEmpty()
            );
    }
}
```

This is a skeleton; fixtures must create `Order#42`, `Customer`, and `Lines`.

### 23.1. Do Not Let a Test Transaction Mask Real Boundaries

If a test method carries `@Transactional` and every call runs in the same persistence context, lazy getters can succeed even with OSIV off, causing the test not to reflect production request boundaries.

To test HTTP behavior:

- Seed fixtures and commit in a separate transaction.
- Invoke the endpoint like a real request.
- Avoid keeping an outer test `EntityManager`/transaction accidentally accessible to the controller.
- Verify responses after serialization.
- Record SQL counts and exceptions.

### 23.2. Test with Large Enough Data to Expose N+1

One order with one line hides problems. Seed:

- 50–100 orders.
- Multiple customer IDs.
- Collections with 0, 1, and many elements.
- One particularly large collection.
- Optional relations.
- Entities containing fields forbidden from API responses.

Verify response correctness, no leaked fields, and reasonable SQL statement counts.

## 24. Measuring SQL with Hibernate Statistics

Enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
logging.level.org.hibernate.SQL=DEBUG
```

If bind values are needed in Hibernate 6:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind tracing can expose personal data/secrets; enable only under controlled conditions in appropriate environments.

In tests:

```java
SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics =
    factory.getStatistics();

long before = statistics.getPrepareStatementCount();

// Execute request or service invocation.

long after = statistics.getPrepareStatementCount();
long statements = after - before;
```

`Statistics` is `SessionFactory`-scoped, so parallel tests/background activities can add noise. Measure in isolation or use a JDBC proxy/request tracing for accurate per-request numbers.

### 24.1. Measure Both Latency and Data Volume

SQL statement counts are important yet insufficient alone:

- One huge `JOIN FETCH` can return hundreds of thousands of rows.
- A DTO projection can return far less data.
- Serializing an entity graph can generate huge JSON.
- Connection pools can suffer wait times even when SQL counts are low.

Track SQL counts, rows, DB latency, HTTP p95/p99, response sizes, and connection pool metrics together.

## 25. Migration Roadmap for Systems Dependent on OSIV

A legacy application may rely on OSIV across hundreds of endpoints. Turning it off immediately can break many pages where views traverse lazy associations.

Migrate in phases:

1. **Observe:** record effective OSIV properties, SQL counts per endpoint, and places returning entities directly.
2. **Prioritize:** target high-traffic endpoints or those with N+1/bloated payloads.
3. **Design DTOs:** define response fields for each use case.
4. **Update repositories:** projections for lists, `EntityGraph`/`JOIN FETCH` for details, batching where collections need it.
5. **Map inside service transactions:** stop views/serializers from issuing SQL.
6. **Test with OSIV disabled:** verify contracts, query counts, and authorization.
7. **Staging/load tests:** verify zero new `LazyInitializationException`s and compare latency.
8. **Roll out:** switch `spring.jpa.open-in-view=false` in targeted scopes and monitor errors.
9. **Maintain:** review fetch plans for every response change and avoid casually returning entities.

This is an architectural shift toward **data access ownership**, not merely flipping a property.

## 26. Decision Table for Enabling/Disabling

| Context | Usually Appropriate Choice | Reason |
|---|---|---|
| Public REST API | Disable OSIV, return DTOs | Clear response contract and SQL boundary |
| High-load API, many associations | Disable, use proactive fetch plans | Reduces unpredictable N+1/latency |
| Small HTML MVC app, tightly controlled views | May enable intentionally | Convenient lazy access in templates |
| Legacy app reliant on OSIV | Migrate incrementally to DTOs | Avoids massive breaking changes |
| Read domain requiring snapshots | Explicit transactions/read models | OSIV does not maintain transaction snapshots |
| Paginated list pages | DTO projections or page IDs | Avoids collection fetch pagination |
| Dashboards needing only counts/totals | Aggregate queries | Avoids hydrating full entity collections |
| Async/scheduled jobs | Independent service transactions | Do not rely on request OSIV |
| APIs with sensitive data | Strict DTOs/authorization | Avoids unintended entity graph exposure |
| Slow view rendering / remote I/O | Fetch in service and measure pool | Avoids lazy SQL at unpredictable times |

Enabling OSIV is not inherently wrong; disabling OSIV is not automatically better in every setup. What matters is that **permission to load data is explicitly decided and verified with metrics**.

## 27. Common Mistakes

### 27.1. "OSIV = one transaction from start to end of the request"

False. OSIV keeps the `Session`/`EntityManager` usable; the service transaction usually finishes earlier.

### 27.2. "OSIV always holds a JDBC connection for the whole request"

Inaccurate across all Hibernate connection handling modes. Still, lazy SQL in views can cause DB load and resource pressure.

### 27.3. "Disabling OSIV means LAZY cannot be used"

False. `LAZY` works inside service transactions. Fetch/map required data before returning the response.

### 27.4. "LazyInitializationException must be fixed with EAGER"

False. `EAGER` can create secondary `SELECT`s and N+1; use per-use-case fetch plans.

### 27.5. "@Transactional on the controller covers JSON"

Not necessarily, as serialization can run after the controller method returns.

### 27.6. "Returning entities directly always saves DTO effort"

Lower upfront cost, yet leads to API drift, hidden SQL, recursion, and complex security gaps.

### 27.7. "Jackson @JsonIgnore solves fetch plans"

`@JsonIgnore` can restrict serialization, yet neither optimizes queries nor defines a clean service data contract.

### 27.8. "Hibernate.initialize(collection) loads the entire nested graph"

False. It only initializes the target proxy/collection; nested lazy associations may stay unloaded.

### 27.9. "OSIV fixes N+1"

False. It typically lets N+1 succeed quietly instead of throwing errors in the presentation layer.

### 27.10. "Disabling OSIV automatically cures N+1"

False. N+1 inside service transactions must still be fixed.

### 27.11. "L2/query cache replaces Session for detached lazy proxies"

False. Caches supply data, not the persistence context required to initialize proxies under ORM lifecycles.

### 27.12. "Views are allowed to read any entity relationship"

Wrong for security and performance design. Services must control authorization, data shapes, and fetch plans.

### 27.13. "One EntityManager guarantees all data shares the same snapshot"

False. Transaction isolation and query execution timing determine snapshot/visibility. Lazy `SELECT`s after commit can see different data.

## 28. A Final Side-by-Side Example

Requirement: `GET /api/orders/recent` returns the 20 most recent orders, each row containing order code and customer name.

**OSIV-dependent approach:**

```java
@Transactional(readOnly = true)
public List<PurchaseOrder> recent() {
    return repository.findTop20ByOrderByCreatedAtDesc();
}
```

If the controller returns entities, Jackson can load `customer` and `lines` outside the service transaction. The response depends on entity mappings, risks N+1, and fails when OSIV is disabled.

**Proactive approach:**

```java
public record RecentOrderRow(
    Long id,
    String orderCode,
    String customerName
) {}

@Query("""
    select new com.example.orders.RecentOrderRow(
        o.id, o.orderCode, c.name
    )
    from PurchaseOrder o
    join o.customer c
    order by o.createdAt desc, o.id desc
    """)
List<RecentOrderRow> findRecentRows(Pageable pageable);
```

Service:

```java
@Transactional(readOnly = true)
public List<RecentOrderRow> recent() {
    return repository.findRecentRows(
        PageRequest.of(0, 20)
    );
}
```

The controller returns `List<RecentOrderRow>`. The serializer has no lazy associations to trigger. Works with OSIV off; query and response fields are easy to review.

If `lineCount` is needed later, add an appropriate aggregate/projection rather than loading full `OrderLine` entities just to count them.

## 29. Workflow for Choosing Where Data Loading Is Permitted

```mermaid
flowchart TD
    A["Endpoint / View needs data"] --> B{"Only scalars and a few fields?"}
    B -- "Yes" --> C["DTO projection from repository"]
    B -- "No" --> D{"Need entity associations?"}
    D -- "Yes" --> E["Service @Transactional + fetch plan"]
    D -- "No" --> F["Appropriate query/read model"]
    C --> G["Response-ready DTO"]
    E --> G
    F --> G
    G --> H["Controller/serializer issues no SQL"]
    H --> I["OSIV can be disabled"]
    A --> J{"Legacy MVC view wants lazy access?"}
    J -- "Yes, accepted" --> K["Intentional OSIV"]
    K --> L["Monitor SQL/consistency/resources/security"]
```

Answer these sequentially:

1. Which fields does the response need?
2. Which associations must be fetched eagerly?
3. Are there large collections needing separate pagination?
4. What level of isolation/consistency does the read transaction require?
5. Should the query return entities or DTOs/scalars?
6. Has the service layer mapped all required data?
7. Could the serializer issue unintended SQL?
8. Has N+1 been measured on a sufficiently large fixture?
9. Is OSIV actually enabled or disabled under effective configuration?
10. If OSIV is enabled, which costs and risks are intentionally accepted?

## 30. Conclusion

**Open Session in View allows lazy loading to continue during rendering by extending the Session/EntityManager lifetime; it does not extend the service transaction and does not guarantee all data belongs to the same database snapshot.**

With Spring Data JPA and Hibernate:

- `spring.jpa.open-in-view=true` lets views/serializers access lazy relations, yet SQL can occur outside the service.
- `spring.jpa.open-in-view=false` sharpens data-loading boundaries, requiring services to prepare complete response data.
- Fetch plans like `JOIN FETCH`, `@EntityGraph`, batch fetching, and DTO projections solve **what data to load and how**.
- `@Transactional` solves **where transactions begin and end**; OSIV is not a substitute.
- Returning DTOs decouples HTTP contracts from entity mappings, reducing N+1/recursion risks and data leaks.
- Connection lifetimes, latency, and consistency must be evaluated against your Hibernate/Spring versions and real DB configuration; avoid unmeasured absolute claims.

The most important design decision is:

> **Which layer is permitted to issue SQL, and how complete must data be by the time the controller begins producing the response?**

A maintainable API generally leaves querying to services/repositories while controllers/serializers handle already-shaped data. If an application keeps OSIV enabled for view templates or legacy pages, treat it as a bounded policy with monitoring and regular fetch plan reviews.

### References

- [Spring Framework Reference — JPA Integration](https://docs.spring.io/spring-framework/reference/data-access/orm/jpa.html) — JPA/OEIV integration.
- [OpenEntityManagerInViewFilter Javadocs](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/support/OpenEntityManagerInViewFilter.html) — request-scoped `EntityManager` and lazy loading.
- [OpenEntityManagerInViewInterceptor Javadocs](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/support/OpenEntityManagerInViewInterceptor.html) — interceptor lifecycle.
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, proxies, propagation, and isolation.
- [Spring Boot Reference — Data SQL/JPA](https://docs.spring.io/spring-boot/reference/data/sql.html) — `spring.jpa.open-in-view` and auto-configuration.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository projections and `@EntityGraph`.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/) — persistence context, fetching, batch loading, SQL diagnostics.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, `LAZY`/`EAGER`, `EntityGraph`, and transaction semantics.

Cross-check exact versions of **Spring Framework, Spring Boot, Hibernate ORM, transaction manager, JDBC driver, and web stack**. Settings with identical names do not necessarily share identical defaults/behaviors across releases, so verify with integration tests at the HTTP boundary and real SQL tracing.
