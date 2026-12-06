# Enabling Open Session in View Without Controlling Queries Outside the Business Transaction

A REST endpoint can appear to work properly with Open Session in View (OSIV) configured, returning complete JSON without throwing `LazyInitializationException`. However, while Jackson serializes the response, Hibernate may emit dozens of additional SELECT statements to load `LAZY` associations. Those SQL queries execute **after the service transaction has already ended**, so they do not show up within the transaction boundary that developers typically assume covers all database operations.

This architectural bug is easy to overlook because the application still returns HTTP 200. The service calls only a single repository method, SQL logs inside the service look light, yet the request grows slower as the number of orders, customers, or child collections grows. In other cases, JSON serialization may read data at a later point in time, producing a response that mixes state from different transactions.

This lesson focuses on the failure mode of **enabling OSIV without controlling queries outside the business transaction**. It explains why lazy loading continues working after a service transaction, at which stage SQL is emitted, how to trace query sources, the impacts on performance, consistency, and security, and how to bring data loading back under service/repository control.

---

## 1. Symptom: The Service Runs One Query, Yet the Request Emits Many SQL Statements

Suppose an API returns order details:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public PurchaseOrder getOrder(@PathVariable Long id) {
        return orderService.findById(id);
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
    public PurchaseOrder findById(Long id) {
        return repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
    }
}
```

Entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

If OSIV is enabled, a request may proceed as follows:

1. The web infrastructure opens/binds an `EntityManager` for the request.
2. The controller invokes the service.
3. The Spring transaction interceptor starts a transaction for `findById()`.
4. The repository reads `PurchaseOrder`.
5. The service transaction commits/ends.
6. The controller returns the entity.
7. Spring MVC uses `HttpMessageConverter`/Jackson to serialize the entity to JSON.
8. Jackson reads `customer` and `lines`; Hibernate loads the associations if they are uninitialized.
9. The request ends, and only then is OSIV's `EntityManager` closed.

An initial service query might only generate:

```sql
SELECT id, order_code, customer_id
FROM purchase_orders
WHERE id = ?;
```

However, when Jackson reads the getters, it can emit additional queries:

```sql
SELECT id, display_name
FROM customers
WHERE id = ?;

SELECT id, order_id, sku, quantity
FROM order_lines
WHERE order_id = ?;
```

**The SQL is triggered by reading the entity during response serialization**, not by a new repository call visible inside the service.

### 1.1. Why Does the Endpoint Still Return 200?

OSIV keeps the persistence context available during the view/render phase. Uninitialized lazy associations can still be loaded by Hibernate when code accesses them.

If those queries succeed, Jackson receives the values and the response completes normally. Because no exception is thrown, querying outside the transaction is easily mistaken for normal behavior.

### 1.2. When Does the Problem Become Visible?

An endpoint may run for months before trouble surfaces when:

- A list grows from 10 to 100 orders.
- A new `LAZY` association is added to the entity.
- Jackson configuration starts serializing another getter.
- A DTO mapper is replaced by entity serialization.
- The DB connection pool starts experiencing high load.
- Another transaction updates data between the service query and the lazy load.
- OSIV is disabled in an environment without prior testing.

HTTP 200 does not prove that data access boundaries are well designed.

## 2. OSIV Keeps the Session/EntityManager Open, Not the Business Transaction

Three concepts must be distinguished:

| Component | Responsibility | How does OSIV affect it? |
|---|---|---|
| Hibernate Session / JPA EntityManager | Persistence context, identity map, lazy proxies/collections | Can remain alive until the end of the web request |
| Spring/JPA transaction | Commit/rollback, isolation, and unit of work | The service transaction usually ends when the transactional method completes |
| JDBC Connection | Executes SQL on the database | Acquired/released according to Hibernate/provider/pool configuration |

OSIV **extends the lifetime of the persistence context**. It does not automatically extend the service transaction through JSON serialization.

### 2.1. Typical Lifecycle

```mermaid
sequenceDiagram
    participant R as HTTP Request
    participant O as OSIV Filter/Interceptor
    participant C as Controller
    participant S as Service Proxy
    participant T as Transaction Manager
    participant H as Hibernate
    participant D as Database
    participant J as Jackson

    R->>O: Request starts
    O->>H: Open and bind EntityManager
    O->>C: Dispatch controller
    C->>S: findById(id)
    S->>T: Start transaction
    S->>H: Repository query
    H->>D: SELECT Order
    D-->>H: Order row
    H-->>S: Managed Order
    S->>T: Commit/end transaction
    S-->>C: Return entity
    C-->>J: Response body
    J->>H: Read lazy association
    H->>D: SELECT Customer / Lines
    D-->>H: Association rows
    H-->>J: Proxy/collection initialized
    J-->>R: JSON response
    O->>H: Unbind and close EntityManager
```

The critical point is that the service proxy has already completed its transaction before Spring MVC serializes the response body in the standard execution flow.

### 2.2. An Open Session Does Not Mean an Open Transaction

After the service transaction ends, the `Session`/`EntityManager` may remain open due to OSIV. Hibernate can still perform lazy loading from that persistence context.

However, SQL emitted at this stage does not inherently run inside the earlier service transaction. Depending on Hibernate version, connection handling mode, transaction manager, JDBC driver, and database, a `SELECT` outside a transaction may use a connection acquired for the statement and execute under autocommit or another mechanism.

Do not conclude that:

```text
EntityManager is open
    = Transaction is open
    = JDBC connection is always held
```

These three states have independent lifecycles.

### 2.3. Is a JDBC Connection Held for the Entire Request?

You cannot state that OSIV always holds a single physical JDBC connection from start to finish of the request. Hibernate has delayed connection acquisition and connection release modes; a connection can be acquired lazily and released after a transaction/statement depending on configuration.

However, that **does not make out-of-transaction queries free**. Lazy SELECTs still consume DB resources, network, CPU, and connection pool capacity when they execute. Some execution paths can also hold connections longer than desired.

To know how long connections are held, measure HikariCP acquisition/usage metrics and JDBC spans on your actual configuration.

## 3. Why Can JSON Serialization Trigger SQL?

Jackson serializes objects by reading properties/getters according to its configuration. If a getter returns an uninitialized Hibernate proxy or persistent collection, traversing deeply into the association can trigger database access.

Example:

```java
PurchaseOrder order = service.findById(id);

// Jackson may execute logic equivalent to:
order.getId();
order.getOrderCode();
order.getCustomer().getDisplayName();
order.getLines().stream()
    .map(OrderLine::getSku)
    .toList();
```

The first two getters may only read already-loaded state. The latter two can trigger SQL if the associations are still lazy.

### 3.1. A Getter Does Not Always Mean a SELECT

SQL is only emitted if the association needs loading, is uninitialized, and the `Session` can still perform the load. If the association was already fetched, is already in the persistence context, or is appropriately cached, Hibernate can return the data without querying.

The problem is that **the serializer can traverse into the object graph without the service proactively choosing a fetch plan**.

### 3.2. To-One Relationships

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

One order has one customer. When serializing 100 orders and accessing each customer, Hibernate may emit up to roughly 100 separate SELECTs if each customer is distinct and not yet loaded/cached.

If multiple orders point to the same customer, the first-level cache may reduce loads within the same persistence context. However, do not rely on coincidental duplication to assume N+1 is solved.

### 3.3. Collection Relationships

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

When the serializer iterates over each collection, there may be one SELECT per order. Even if each order has many lines, the SQL count might not look huge, yet the row count and payload size remain large.

### 3.4. Bidirectional Relationships

If `Order` points to `Lines` and each `Line` points back to `Order`, the serializer can follow a cycle:

```text
Order -> Lines -> Order -> Lines -> ...
```

The result can be recursion, exceptions, oversized payloads, or unintentionally loading a deep graph. Jackson annotations can break cycles, but they are no substitute for an explicit response model.

## 4. N+1 Hidden Behind the Response Serializer

A list endpoint example:

```java
@GetMapping
public List<PurchaseOrder> recent() {
    return orderService.findRecent();
}
```

Service:

```java
@Transactional(readOnly = true)
public List<PurchaseOrder> findRecent() {
    return repository.findTop100ByOrderByCreatedAtDesc();
}
```

If Jackson accesses `customer.displayName` for each order, the SQL pattern can be:

```text
1 SELECT purchase_orders
100 SELECT customers WHERE id = ?
-------------------------------
101 SELECT statements
```

If Jackson also accesses `lines`:

```text
1 SELECT purchase_orders
100 SELECT customers WHERE id = ?
100 SELECT order_lines WHERE order_id = ?
----------------------------------------
201 SELECT statements
```

These numbers illustrate the case where associations are unloaded and not batched/cached. Actual SQL depends on mapping, data distribution, Hibernate fetching, and cache state.

### 4.1. Why Isn't Looking Only at Service Logs Enough?

A developer might observe:

```text
OrderService.findRecent()
  -> PurchaseOrderRepository.findTop100...
  -> return
```

and think there is only one query. However, the response body is serialized after the service returns. If traces only measure repository or service methods, subsequent SQL falls outside the span being inspected.

### 4.2. Why Might Slow-Query Logs Miss It?

Suppose each customer SELECT takes 2 ms. Together, 100 statements add substantial latency, yet no single statement exceeds a 100 ms threshold.

Therefore, you must measure **SQL executions per request** and total JDBC time, not just individual slow statements.

### 4.3. OSIV Does Not Create N+1 on Its Own, But Can Mask It

N+1 stems from the fetch plan and how associations are accessed. OSIV allows lazy loading to continue working at the view layer so the bug does not surface as `LazyInitializationException`. That makes SQL emitted outside the service harder to notice.

When OSIV is disabled, exceptions expose missing fetch plans. However, disabling OSIV by itself does not optimize N+1 if a loop of lazy accesses still runs inside a service transaction.

## 5. Out-of-Transaction Queries Can Cause Data Inconsistency

A service transaction reads `Order` at time T1, finishes, and then Jackson reads `Lines` at T2.

Suppose another transaction modifies `lines` between the two points:

```text
T1: Service reads Order header
    status = CONFIRMED
    total  = 100

T2: Service transaction ends

T3: Another transaction adds a new OrderLine
    total is updated to 130

T4: Jackson accesses order.lines
    Hibernate issues a new SELECT

T5: Response contains header read at T1
    while lines may reflect data at T4
```

The response can combine state read at different points in time.

### 5.1. Persistence Context Is Not a Database Snapshot for the Whole Request

The persistence context maintains an identity map and already-loaded state. It does not turn every lazy SELECT after the prior transaction ends into the same database snapshot.

If the database runs under `READ COMMITTED`, each transaction/statement may see committed data per the corresponding isolation semantics. A lazy query outside the transaction can see newer changes than the earlier service query.

### 5.2. Example of Total Amount and Details Mismatching

Order header:

```text
totalAmount = 100.00
```

Lazily loaded lines:

```text
Line A = 60.00
Line B = 40.00
Line C = 30.00
Sum     = 130.00
```

A response could display a total of 100 while lines sum to 130 if data changes between reads and fields are not reloaded consistently.

### 5.3. When Does Consistency Matter?

Be especially careful with:

- Invoices and financial reports.
- Account balances.
- Payment confirmations.
- Inventory and stock allocation.
- Audits/reconciliation.
- Pricing, taxes, and totals.
- Business decisions based on multiple associations.

If a consistent snapshot is required, the service must load/read data inside the appropriate transaction/isolation level or use a dedicated read model/snapshot. OSIV is not an isolation strategy.

## 6. Out-of-Transaction Queries Can Cause Unpredictable Latency

An endpoint may have a timeline like:

```text
Service transaction:
  SELECT Order             15 ms
  commit                    5 ms

Response serialization:
  SELECT Customer #1        4 ms
  SELECT Lines #1           7 ms
  SELECT Customer #2        3 ms
  SELECT Lines #2           8 ms
  ...
  SELECT Lines #100        11 ms
```

If the list has 100 items, latency grows with the number of associations touched by the serializer.

### 6.1. Latency Grows with Payload

When an API adds a nested field such as `customer.address.country.name`, the serializer may initialize additional proxies. A minor response change can trigger many new SQL statements with no repository code changes.

### 6.2. Network Round-Trips

Many individual SELECTs create many round-trips between the application and the DB. Even if each query is fast, total wait time climbs.

### 6.3. Connection Pool Pressure

If many concurrent requests serialize entity graphs and lazy load, they add DB workload. Connection acquisition/usage can rise, pool pending counts can grow, and other requests must wait.

Each request does not necessarily hold a connection continuously throughout serialization; nevertheless, lazy queries still need connections when executing and increase resource contention.

### 6.4. CPU and Heap

Hibernate must hydrate entities/collections, manage the identity map, and hold the object graph, while Jackson must traverse/serialize the graph. Large payloads increase allocation, GC, and network response time even when SQL count is low.

## 7. Out-of-Transaction Queries Can Cause Errors to Surface Late

If lazy SQL fails inside a service transaction, the exception usually happens before the controller returns a body. Application exception handling can translate it into a clean error response.

If lazy SQL occurs during response serialization, errors can occur after the controller method has already returned. Depending on buffering and the web server, part of the response body may already have been written, making clean error responses harder to produce.

Possible errors include:

- Database connection timeout.
- Query timeout or lock wait.
- `LazyInitializationException` if the `Session` was closed on another path.
- Serialization recursion.
- Hibernate proxy serialization errors.
- JDBC exceptions when loading associations.
- Mid-stream truncated responses.

Do not use "serializing an entity in the controller" as a way to defer database work until after the business method.

## 8. Out-of-Transaction Queries Blur Service Responsibilities

A service method should explicitly express the data required for a use case and perform that loading within an appropriate unit of work.

If a controller returns entities directly, the presentation layer inadvertently decides:

- Which associations must be loaded.
- How many collections are traversed.
- Which SQL statements are emitted.
- When queries execute.
- Which sensitive data is serialized.
- How deep the response graph goes.

Those decisions shift with Jackson annotations, getter additions, mixins, view configuration, and DTO mappers.

### 8.1. Repositories No Longer Fully Describe Query Workload

A repository might only have `findById`, yet the endpoint's actual SQL is also driven by Jackson. Reviewing repository methods alone is no longer enough to predict performance.

### 8.2. Controllers Become Indirect Data-Access Paths

The controller does not call repositories directly, yet returning entities can trigger Hibernate. This is indirect data access that is hard to spot if a team only reviews explicit repository calls.

### 8.3. Service Method Tests Do Not Simulate HTTP Serialization

A unit test calling `orderService.findById()` may pass because it does not serialize the entity. Only an HTTP integration test goes through `HttpMessageConverter` and exposes lazy loads.

Tests must run at the actual response boundary.

## 9. Security and Response Contract Risks

OSIV does not cause an authorization bypass by itself. The risk arises when an entity graph is serialized without an explicit response contract or authorization control.

For example, if the entity later adds:

```java
private String internalFraudNote;

@ManyToOne(fetch = FetchType.LAZY)
private StaffMember approvedBy;
```

If Jackson serializes entities via getters, the response may include unintended fields or nested objects.

### 9.1. Authorization Must Happen Before Data Enters the Response

The service must check:

- Is the user allowed to view this `Order`?
- Are they allowed to view `Customer` contact details?
- Are they allowed to view `StaffMember`/internal notes?
- Is the tenant ownership of each association valid?
- Does a nested association fall within the caller's access scope?

Do not delegate choosing allowed data to the serializer.

### 9.2. Lazy Loading Does Not Re-Run Business Authorization

Hibernate knows mappings and the persistence context; it does not automatically run application authorization policies for every getter. If an entity association is mapped, accessing it can load it without going through a dedicated service method.

### 9.3. Tenant Boundaries

In a multi-tenant application, do not assume OSIV enforces all tenant/business authorization rules automatically. Tenant filtering/connection routing mechanisms must be properly configured, and native SQL/custom queries may have their own limitations.

### 9.4. Silent API Contract Changes

When adding an association or getter, the JSON response can change in shape, size, and data exposure. Response DTOs decouple the HTTP contract from persistence mappings and enable field-by-field review.

## 10. Enabling OSIV in Spring Boot: What Actually Happens?

In Spring MVC + JPA, Spring commonly uses the Open EntityManager in View (OEIV) infrastructure. Developers generally refer to it collectively as OSIV.

A common property:

```properties
spring.jpa.open-in-view=true
```

or disabled:

```properties
spring.jpa.open-in-view=false
```

In some Spring Boot versions/configurations using Servlet MVC and JPA, OEIV may be auto-configured by default when applicable. Defaults and warning behavior vary by version and application stack; **do not assume every project shares the same default**. Inspect effective configuration and startup logs.

### 10.1. Filters and Interceptors

Spring provides components such as:

- `OpenEntityManagerInViewFilter`.
- `OpenEntityManagerInViewInterceptor`.

They open/bind an `EntityManager` for the request and close/unbind it at the end of the corresponding lifecycle. JPA OEIV and Hibernate native `OpenSessionInView` may use different resource types.

With Spring Data JPA + `JpaTransactionManager`, OEIV is the typical integration. Do not register multiple overlapping filters/interceptors on the same request without understanding resource binding and ordering.

### 10.2. OSIV Is Not Transaction-Per-Request

Do not infer that `spring.jpa.open-in-view=true` turns the entire request into a single transaction. Service `@Transactional` methods still have their own transaction boundaries per the transaction manager/proxy.

### 10.3. Disabling OSIV Does Not Automatically Create a Fetch Plan

When switching to `spring.jpa.open-in-view=false`, the `EntityManager` is no longer kept open until view rendering via that mechanism. Uninitialized lazy associations accessed after the service transaction can cause `LazyInitializationException`.

That is why fetch plans/DTOs must be prepared for endpoints before or alongside the configuration change.

## 11. Why Doesn't `@Transactional` on a Controller Reliably Cover Serialization?

A common misconception is adding:

```java
@Transactional(readOnly = true)
@GetMapping("/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return orderService.findById(id);
}
```

and assuming the transaction covers JSON serialization as well.

In standard Spring MVC, the transaction interceptor wraps the method invocation. The controller method returns the entity, and the transaction advice finishes when the method returns. Afterward, the framework processes the response body using `HttpMessageConverter`/Jackson.

Therefore, a transaction on a controller method **does not inherently span serialization after the method returns**.

If data is needed for a response, the service should load and map it to a DTO inside its transaction. Do not try to use a controller transaction to mask lazy loading outside the boundary.

### 11.1. Self-Invocation Also Needs Attention

Spring proxy-based transaction management may not intercept a `@Transactional` method when another method in the same bean calls it directly. Ensure transaction boundaries actually pass through the proxy and verify with integration tests.

### 11.2. Async Requests Do Not Inherit Transactions Automatically

`@Async`, thread pools, and reactive execution have different lifecycles. A request-bound or `ThreadLocal` `EntityManager` does not automatically become shared across threads. Background work needs its own service transactions and tenant/security context propagation.

## 12. How to Detect SQL Emitted During Serialization

To prove queries originate from response serialization, correlate the stages of a request.

### 12.1. Enable Controlled SQL Logging

Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

If bind values are needed:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind logging can expose PII/secrets; do not enable it broadly in production without redaction, sampling, and appropriate log access controls.

### 12.2. Place Log Markers Around the Service

Diagnostic example in dev/test:

```java
log.info("Before service query");

PurchaseOrder order = orderService.findById(id);

log.info("After service returned entity");
return order;
```

If SQL SELECTs continue appearing after the `After service returned entity` marker, that is a clue pointing to lazy loading during the response/render phase.

Simple markers are not accurate tracing under concurrency. Use request correlation IDs and timestamps/structured logs.

### 12.3. Observe JDBC Spans

JDBC instrumentation can create spans around execute calls. When inspecting a trace:

```text
HTTP GET /api/orders/42
  OrderController.getOrder
    OrderService.findById
      JDBC SELECT purchase_orders
  HTTP response serialization
    JDBC SELECT customers
    JDBC SELECT order_lines
```

If the final JDBC spans appear after the service span yet still belong to the HTTP request, the serializer/view likely triggered lazy SQL.

Span names and how the framework builds parent-child relationships depend on instrumentation. Some instrumentations place JDBC spans under the request span without creating a separate span for serialization.

### 12.4. Hibernate Statistics

You can enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

And observe:

```java
SessionFactory sessionFactory = entityManagerFactory
    .unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();

long prepared = statistics.getPrepareStatementCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
```

Statistics are `SessionFactory`-scoped and can be polluted by concurrent requests. Do not take a global delta before/after a single HTTP request as exact data for that request in production.

### 12.5. JDBC Datasource Proxy

A datasource proxy/P6Spy or JDBC tracing can measure execute calls, SQL fingerprints, and timings. To prove SQL arose during serialization, correlate it with HTTP trace/request IDs.

### 12.6. Measure the Entire Request, Not Just the Service

If a timer only wraps repository/service methods, it will miss SQL executed after the method returns. Use HTTP server spans, request-level JDBC spans, or instrumentation at the response-writing phase to see the full workload.

## 13. Example of Checking Jackson N+1

Fixture:

- 50 orders.
- 50 distinct customers.
- Each order has 5 lines.
- Associations are uninitialized when the service returns entities.

Endpoint:

```java
@GetMapping("/recent")
public List<PurchaseOrder> recent() {
    return orderService.recent();
}
```

SQL may have the shape:

```text
SELECT ... FROM purchase_orders ORDER BY created_at DESC LIMIT 50;
SELECT ... FROM customers WHERE id = ?;         -- repeated
SELECT ... FROM order_lines WHERE order_id = ?; -- repeated
```

Counting with JDBC instrumentation will reveal the number of executed SELECTs. Hibernate Statistics can provide additional entity/collection fetch signals.

### 13.1. Do Not Test with Only One Entity

With one order, one customer, and one line, the endpoint may look fast. N+1 only surfaces when the fixture is large enough and association cardinalities are representative.

### 13.2. Compare Cold and Warm State

First-level cache can reduce SELECTs when entities are duplicated within the same `Session`. L2/query caches can also alter SQL counts. Tests should establish clear cache states rather than relying on a single already-warm run.

## 14. Preferred Fix: Return Complete DTOs from the Service

Instead of returning entities:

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

Repository with an explicit fetch plan:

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
            order.getCustomer().getDisplayName(),
            List.copyOf(lines)
        );
    }
}
```

Controller:

```java
@GetMapping("/{id}")
public OrderDetailsDto getOrder(@PathVariable Long id) {
    return orderQueryService.getDetails(id);
}
```

Required associations are loaded and mapped while the transaction is active. The JSON serializer receives only a DTO record containing already-materialized data.

### 14.1. DTOs Prevent the Serializer from Walking the Entity Graph

DTOs have no Hibernate lazy proxies/collections. Jackson only serializes declared fields rather than traversing arbitrary associations in the domain model.

### 14.2. DTOs Are the Response Contract

The service decides which fields are returned. When an entity adds an internal field or new association, the response does not change implicitly.

### 14.3. Do Not Fetch Entire Collections Unconditionally

The detail endpoint example above fits when an order has a reasonably bounded number of lines. If an order can have hundreds of thousands of lines, paginate lines or use a separate query. DTOs do not mean loading a giant object graph into memory.

## 15. Fetch Strategies Replacing Out-of-Service Lazy Loading

### 15.1. DTO Projection

If only a few columns are needed, query a projection directly:

```java
public record OrderSummary(
    Long id,
    String orderCode,
    String customerName,
    Instant createdAt
) {}
```

Repository:

```java
@Query("""
    select new com.example.orders.OrderSummary(
        o.id,
        o.orderCode,
        c.displayName,
        o.createdAt
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
List<OrderSummary> findSummaries(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

Projection loads only needed fields and does not pass a managed entity graph to the serializer.

### 15.2. EntityGraph

```java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<PurchaseOrder> findWithDetailsById(Long id);
```

An `EntityGraph` expresses associations to be fetched for the use case. It does not guarantee a single SQL JOIN; the provider may pick another query strategy. Measure actual SQL.

### 15.3. JOIN FETCH for To-One

```java
select o
from PurchaseOrder o
join fetch o.customer
where o.id = :id
```

A to-one association generally pairs better than a collection join when the query needs that association alongside root pagination.

### 15.4. Batch Fetching

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 20)
private List<OrderLine> lines;
```

or:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=20
```

Batch fetching can reduce N+1 by loading multiple proxies/collections in a handful of SELECTs with `IN (...)`. It still should be triggered intentionally within a transaction/service; do not use it as an excuse for the serializer to load the whole graph arbitrarily.

### 15.5. Aggregate Queries

If the UI only needs the count of lines:

```java
public record OrderLineCount(Long orderId, long lineCount) {}

@Query("""
    select new com.example.orders.OrderLineCount(
        o.id,
        count(line)
    )
    from PurchaseOrder o
    left join o.lines line
    where o.id in :ids
    group by o.id
    """)
List<OrderLineCount> countLines(@Param("ids") Collection<Long> ids);
```

Do not load all `OrderLine` entities just to call `size()` or count them. Use an aggregate when business logic only needs an aggregate.

## 16. Be Careful with Collection Fetch Joins and Pagination

A common N+1 fix mistake is adding a collection fetch join to a list endpoint:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

If the query has 50 orders and each order has 100 lines, SQL can return around 5,000 joined rows. Hibernate may deduplicate root entities in Java, but the database/driver still has to process those joined rows.

### 16.1. Root Pagination Is Affected

SQL `LIMIT` applies to joined rows, which does not automatically equate to 50 distinct orders with all their lines. Hibernate may have to paginate in memory, emit a warning, or fail depending on version/configuration.

### 16.2. Page IDs First, Then Fetch Details

One strategy:

1. Query page IDs of root entities in a stable order.
2. Fetch associations for those exact IDs.
3. Map DTOs inside the service transaction.
4. Restore order per the ID list because `IN (...)` does not guarantee ordering.

Or use DTO projection for the list screen and a separate endpoint for details/lines.

### 16.3. Do Not Fetch Multiple Large Collections in One JOIN

Multiple collection joins can create Cartesian multiplication or `MultipleBagFetchException`. Split queries/batches or projections are usually clearer.

## 17. Avoid "Fixes" That Only Mask Symptoms

### 17.1. Changing every association to EAGER

`FetchType.EAGER` does not guarantee a single SQL JOIN. Hibernate may use secondary SELECTs and cause N+1. EAGER also forces use cases that do not need the association to load extra data.

Choose fetch plans per query/use case instead of changing global mappings.

### 17.2. Calling Hibernate.initialize in the controller

```java
Hibernate.initialize(order.getLines());
return order;
```

If the `Session` is open, it may work, yet the controller is now directly deciding data access. Called in a loop, it can still cause N+1. If initialization is needed, do it inside the service transaction and map a DTO.

### 17.3. Calling collection.size() "just to get the count"

```java
int count = order.getLines().size();
```

For a lazy collection, this operation can initialize the collection and load all rows depending on mapping/provider/query. If only the count is needed, write an appropriate aggregate query.

### 17.4. Adding Jackson annotations as a performance solution

`@JsonIgnore`, `@JsonManagedReference`, `@JsonBackReference`, or Hibernate Jackson modules can control serialization/recursion and some proxy behaviors. They do not replace a fetch plan, SQL budget, or response DTO.

### 17.5. Enabling enable_lazy_load_no_trans

Hibernate has a `hibernate.enable_lazy_load_no_trans` setting in certain releases. It allows some lazy initialization outside a normal `Session`/transaction via provider-specific behavior. This is not a general solution: it can spawn temporary sessions/SQL outside a unit of work, making N+1 and consistency harder to control.

### 17.6. Placing @Transactional on getters/mappers

Transaction proxies do not automatically intercept every getter or mapper invocation. Transactions must be designed at application/service boundaries. Do not try to attach transactions to property accesses invoked by Jackson.

## 18. Disabling OSIV as a Step to Clarify Data Access Boundaries

For REST APIs, a commonly considered configuration is:

```properties
spring.jpa.open-in-view=false
```

When OSIV is disabled, the `EntityManager` is no longer kept open until view rendering via that mechanism. Uninitialized lazy associations accessed after the service transaction can cause `LazyInitializationException`.

That is why fetch plans/DTOs must be prepared for endpoints before or in the same change.

### 18.1. Do Not Disable in Production Without Inventorying Endpoints

A legacy application may have hundreds of endpoints/controllers returning entities. Disabling OSIV abruptly can cause many responses to fail.

A sensible roadmap:

1. Check effective OSIV configuration and versions.
2. Find endpoints returning entities/collections directly.
3. Observe SQL emitted after service spans.
4. Prioritize high-traffic/N+1/large-payload endpoints.
5. Introduce DTOs/projections/fetch plans.
6. Add integration tests with OSIV disabled.
7. Run staging/load tests.
8. Roll out within an appropriate scope and monitor errors/latency.

### 18.2. OSIV May Still Fit Certain MVC Views

A small server-rendered HTML application might choose OSIV intentionally. Even then, views must be controlled, SQL count/latency measured, and collection cardinalities bounded.

For REST APIs, response DTOs generally create a cleaner boundary because serialization is part of the public contract.

### 18.3. Disabling OSIV Does Not Fix All N+1s by Itself

If a service runs a loop of lazy accesses inside `@Transactional`, N+1 still happens before the transaction ends. You must fix the query/fetch plan, not just the property.

## 19. Testing at the Proper HTTP Response Boundary

A test invoking a service method is insufficient to catch lazy SQL caused by Jackson. You need to test through the MVC pipeline.

Skeleton:

```java
@SpringBootTest(
    properties = "spring.jpa.open-in-view=false"
)
@AutoConfigureMockMvc
class OrderControllerIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailsReturnsResponseWithoutOsiv() throws Exception {
        mockMvc.perform(
                get("/api/orders/42")
                    .accept(MediaType.APPLICATION_JSON)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(
                jsonPath("$.customerName").value("Alice")
            )
            .andExpect(
                jsonPath("$.lines.length()").value(2)
            );
    }
}
```

This is a skeleton; seed fixtures and DTO shapes must match your actual application.

### 19.1. Do Not Let an Outer Test Transaction Mask Bugs

If the test method has `@Transactional`, the test's `EntityManager`/transaction can keep associations accessible during the test request or keep the persistence context open longer than in production.

To test the request boundary:

- Seed fixtures in a separate transaction.
- Commit fixtures before the request.
- Call the endpoint via `MockMvc`/HTTP.
- Let the service transaction end normally through its proxy.
- Let Jackson serialize the response.
- Assert the complete body and status code.

### 19.2. Test with Representative Dataset Sizes

Create 50–100 orders, multiple customers, and collections with 0/1/many rows. A single entity will not expose N+1.

### 19.3. Check SQL Count in a Controlled Manner

In isolated integration tests, you can use Hibernate Statistics or a datasource proxy to measure SQL statements. Set budgets per endpoint and data fixture rather than applying a single global threshold across the entire app.

`SessionFactory`-scoped Statistics can be noisy when tests run in parallel. Serialize test execution or use JDBC instrumentation tied to test/request context.

### 19.4. Test Consistency When Data Changes

If an endpoint requires snapshot consistency, write a concurrency test:

1. Transaction A loads the root entity.
2. Transaction A ends according to the design under test.
3. Transaction B modifies an association.
4. The request continues reading/serializing.
5. Check whether the response can combine state from multiple points in time.
6. Adjust transaction/isolation/read model if needed.

## 20. Production Observability: Finding Out-of-Transaction SQL

A useful trace might show:

```text
HTTP GET /api/orders/recent      900 ms
  OrderController.recent         10 ms
    OrderService.recent          35 ms
      JDBC SELECT orders          20 ms
  Response serialization        800 ms
    JDBC SELECT customers         4 ms
    JDBC SELECT lines             7 ms
    JDBC SELECT customers         3 ms
    ...
```

Signs worth investigating:

- The service span ends yet JDBC spans keep appearing within the request.
- Repeated SQL SELECTs with the same fingerprint and different bind IDs.
- SQL count growing linearly with page size.
- Hikari acquisition/usage rising with response size.
- High HTTP p95 while service query time is low.
- High JSON serialization time alongside entity/collection fetches.

### 20.1. Metrics to Track

- JDBC executions per request/endpoint.
- Total JDBC execution/fetch time.
- SQL fingerprint frequency.
- Rows consumed if instrumentation supports it.
- Hibernate entity/collection fetch counters in tests/diagnostics.
- Hikari acquire/usage/pending/timeout.
- HTTP serialization/response time.
- Response size.
- p95/p99 latency.

Do not attach raw order IDs, request IDs, or full SQL text as metric labels due to high cardinality. Use traces/logs for per-request details.

### 20.2. Distinguish Pool Wait from SQL Time

A request can be slow waiting for a Hikari connection before SQL even starts. JDBC statement timing does not necessarily include pool wait time. Hikari acquisition metrics and JDBC spans must be examined together.

### 20.3. Bind Parameter Logs

Bind TRACE can help identify query patterns, but can log PII/secrets. Production diagnostics should prioritize normalized SQL, trace IDs, sampled logs, and controlled DB query statistics.

## 21. Connection Lifetime, Remote I/O, and OSIV

Another issue is slow web logic interleaved with data access:

```java
@GetMapping("/{id}")
public OrderDetails get(@PathVariable Long id) {
    PurchaseOrder order = orderService.findById(id);

    externalClient.fetchMetadata(id);

    return mapper.toDetails(order);
}
```

If the mapper accesses a lazy association after the remote call, OSIV can allow SQL to execute after the external call completes.

This produces unpredictable latency and consistency. Depending on connection handling, a connection may be acquired when the lazy query runs and usage duration can stretch across unrelated steps.

### 21.1. Do Not Keep Transactions Open Across Network Calls Unnecessarily

The service should determine needed data, load/map DTOs in the transaction, and then execute remote calls at the appropriate boundary. If business logic requires atomicity between the DB and a remote system, use an outbox/saga/idempotency or an appropriate transaction protocol rather than holding a DB transaction open waiting on the network.

### 21.2. Do Not Claim OSIV Always Holds a Connection for the Whole Request

Session lifecycle and JDBC connection lifecycle are distinct. Measure Hikari usage and JDBC connection spans. Even if a connection is released after the transaction and re-acquired for a lazy SELECT, there is still DB cost and pool contention at serialization time.

## 22. Async, Streaming, and Background Work

OSIV is tied to the web request lifecycle. Do not rely on it for:

- `@Async` thread pools.
- Scheduled jobs.
- Message consumers.
- Spring Batch.
- Long-running exports.
- Background email rendering.
- Reactive pipelines.

A lazy proxy passed to a worker thread does not carry a `Session`/transaction with it. Hibernate `Session` is also not thread-safe.

### 22.1. Pass IDs/DTOs, Not Lazy Entities

A request can dispatch:

```java
asyncService.generateReport(order.getId());
```

The worker opens its own transaction/service context, loads the needed data, and returns/writes the result appropriately. Do not pass a raw `PurchaseOrder` proxy hoping the worker can lazy-load successfully.

### 22.2. Streaming Responses

Streaming JSON/CSV can prolong response writing. If elements are still entities with lazy relations, SQL may execute during streaming, holding requests/resources longer and emitting many queries.

Use query projections/streaming read models with explicit transaction/resource lifecycles, close cursors/connections promptly, and bound fetch sizes per driver/DBMS.

## 23. Cases Where OSIV May Be Kept

OSIV is not inherently wrong for every application. A server-rendered MVC application might choose it so templates can read lazy associations.

If keeping OSIV, establish a clear policy:

- Which views/templates are allowed to access associations?
- Are SQL count/page and latency measured?
- Are collections bounded in cardinality?
- Do any queries run after remote I/O?
- Are consistency requirements met?
- Does the entity graph contain sensitive data?
- Does the connection pool have sufficient capacity?
- When mappings/views change, do tests detect added SQL?

### 23.1. View Models Are Still Easier to Control

The controller can return a model prepared by the service:

```java
@GetMapping("/orders/{id}")
public String details(
        @PathVariable Long id,
        Model model) {

    model.addAttribute(
        "order",
        orderQueryService.getDetails(id)
    );

    return "orders/details";
}
```

The template uses a DTO and does not need to know about Hibernate proxies.

### 23.2. If Keeping OSIV for Legacy Pages

You can keep OSIV within a controlled application/page scope during migration while enforcing query budgets/monitoring. Still, you must know exactly which SQL is allowed to run during the render phase and why.

## 24. Process for Migrating an Endpoint Dependent on OSIV

Suppose an endpoint returns an entity and triggers many lazy queries.

1. **Define the response contract.** List the exact fields the client needs, including nested associations.
2. **Measure the baseline.** Record SQL fingerprints/count, total JDBC time, rows, Hikari acquisition/usage, and HTTP p95/p99.
3. **Find triggers.** Use tracing/log markers to determine whether SQL happens in the service or after the service returns.
4. **Design the query.** Choose projection, `EntityGraph`, `JOIN FETCH` to-one, batch fetch, or separate queries for collections.
5. **Map DTO inside the service transaction.** Do not return managed entities to controllers if the serializer should not drive data access.
6. **Test with OSIV disabled.** Run through HTTP serialization with representative fixtures.
7. **Re-measure.** Compare SQL count, raw rows, JDBC time, connection usage, response size, and p95/p99.
8. **Roll out.** Disable OSIV within the appropriate scope and monitor lazy exceptions, SQL regressions, and pool metrics.
9. **Expand.** Continue with high-traffic endpoints or those with security/consistency risks.

```mermaid
flowchart TD
    A["Endpoint returns Entity"] --> B["Measure SQL across entire request"]
    B --> C{"SQL after service transaction?"}
    C -- "Yes" --> D["Identify getter/association causing lazy load"]
    C -- "No" --> E["Investigate SQL inside service"]
    D --> F["Choose DTO + fetch plan"]
    E --> F
    F --> G["Map DTO inside service transaction"]
    G --> H["HTTP integration test with OSIV=false"]
    H --> I["Re-measure SQL, rows, pool, and latency"]
    I --> J["Rollout and monitoring"]
```

## 25. Code Review Checklist to Prevent Recurrence

### Controller/API

- Does the controller return a JPA entity directly?
- Does the response body contain Hibernate proxies/persistent collections?
- Can Jackson traverse deep associations or cycles?
- Are there fields/nested data requiring separate authorization?
- Does the API have explicit pagination/limits for large collections?

### Service/repository

- Does the service have `@Transactional` at the right proxy boundary?
- Does the fetch plan accurately express the data needed by the response?
- Is the DTO mapped before the transaction ends?
- Are there loops of lazy accesses causing N+1 inside the service?
- Are query projections suitable for list endpoints?
- Can bulk/aggregate queries replace loading full collections?

### Configuration/runtime

- What is the effective `spring.jpa.open-in-view` setting?
- What defaults/auto-configuration does the Spring Boot version apply?
- Are there duplicate OEIV filters/interceptors?
- What are JDBC connection acquire/release modes and pool metrics?
- Are there SQL/JDBC spans after the service span?
- Do async/streaming paths have their own context/resource lifecycles?

### Tests/operations

- Do HTTP integration tests run with OSIV disabled?
- Do tests seed/commit fixtures before the request?
- Is the dataset large enough to expose N+1?
- Are SQL count and row budgets reasonable?
- Are collection pagination and response size tested?
- Are tenant/security boundaries tested?
- Are Hikari pending/acquire/usage and HTTP p95/p99 monitored?

## 26. Common Misconceptions

### 26.1. "OSIV keeps the transaction open until the end of the request"

False. It keeps the `EntityManager`/`Session` available across the request lifecycle; the service transaction usually finishes before serialization.

### 26.2. "An open Session means a JDBC connection is always held"

False. Hibernate has connection acquisition/release strategies. Measure actual connection usage.

### 26.3. "OSIV enabled means Jackson serializing an entity emits no SQL"

On the contrary, OSIV allows Jackson to trigger lazy SQL when reading uninitialized associations.

### 26.4. "One repository call equals one SQL statement"

False. Lazy loads, secondary selects, cascades, and flushes can emit additional SQL.

### 26.5. "HTTP 200 proves the fetch plan is good"

False. An endpoint can succeed while producing N+1, overfetching, and high latency.

### 26.6. "Nothing in the slow query log means the request costs no DB time"

False. Many small SQL statements can add up to substantial time; connection wait is another cost.

### 26.7. "Putting @Transactional on the controller covers Jackson"

Not automatically. Serialization in standard Spring MVC runs after the controller method/proxy invocation returns.

### 26.8. "Disabling OSIV fixes N+1 by itself"

False. N+1 inside the service transaction still occurs. The fetch plan must be fixed.

### 26.9. "Switching every relation to EAGER stops all errors"

No. EAGER can produce secondary SELECTs/N+1 and overfetching.

### 26.10. "Hibernate.initialize in the controller is a long-term solution"

No. It keeps handing data access to the presentation layer and can still cause N+1.

### 26.11. "Jackson @JsonIgnore solves consistency"

No. It can omit a field from serialization, but does not define a snapshot, transaction, or fetch plan.

### 26.12. "A DTO means the query uses only one SQL statement"

No. A DTO can be built from multiple queries; what matters is that they run inside a designed and measured transaction/service boundary.

### 26.13. "OSIV checks authorization for nested associations automatically"

No. Authorization belongs to the application; ORM mapping does not replace policies.

### 26.14. "ThreadLocal/request context propagates automatically across @Async"

False. Worker threads need separate context propagation/setup; Hibernate `Session` is not thread-safe.

### 26.15. "Passing service tests means endpoint serialization will surely pass"

False. HTTP integration tests are needed to exercise the message converter/serializer.

## 27. Conclusion

Enabling Open Session in View without controlling queries outside the business transaction allows the persistence layer to keep emitting SQL while a template or JSON serializer reads lazy associations. The endpoint may still return 200, yet SQL count, latency, connection usage, data consistency, and response security become unpredictable.

Principles to uphold:

1. **Distinguish `EntityManager`/`Session` from transactions and JDBC connections.** OSIV extends the persistence context, not automatically the service transaction.
2. **Do not return entity graphs to serializers as an implicit fetch plan.** Jackson can trigger lazy SQL after the service returns.
3. **Measure the whole request.** SQL count, JDBC spans, response serialization, Hikari acquire/usage, and HTTP latency must be correlated.
4. **Map DTOs inside the service transaction.** Repositories/fetch plans load the exact associations or scalar fields the response needs.
5. **Do not patch with blanket EAGER or `Hibernate.initialize()` in controllers.** They can mask symptoms, create N+1, and overfetch.
6. **Check consistency.** Lazy SELECTs after a service transaction may read data from a different point in time.
7. **Control authorization and tenant scope.** Entity graphs do not automatically enforce business authorization on nested fields.
8. **Disable OSIV deliberately.** Test HTTP serialization with OSIV disabled and sufficiently large data before rolling out.
9. **If keeping OSIV for MVC views, set bounds and monitoring.** Know which views are permitted to query and what costs are acceptable.

A useful review question is:

> **When the service transaction ends, does the response already contain all necessary data, or does the serializer still have the ability to make Hibernate query the database?**

If the latter is true, review the fetch plan, DTO boundary, and SQL trace before considering the endpoint complete.

### References

- [Spring Framework Reference — Open EntityManager in View](https://docs.spring.io/spring-framework/reference/data-access/orm/jpa.html) — JPA integration and request-bound `EntityManager`.
- [OpenEntityManagerInViewFilter Javadocs](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/support/OpenEntityManagerInViewFilter.html) — filter lifecycle and lazy loading in views.
- [OpenEntityManagerInViewInterceptor Javadocs](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/support/OpenEntityManagerInViewInterceptor.html) — interceptor lifecycle.
- [Spring Boot Reference — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html) — `spring.jpa.open-in-view` and JPA auto-configuration.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, proxy boundaries, and isolation.
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#fetching) — LAZY/EAGER, fetch joins, and batch fetching.
- [Hibernate ORM User Guide — Statistics](https://docs.hibernate.org/orm/6.6/userguide/html_single/#statistics) — query/entity/collection statistics.
- [Hibernate ORM Javadocs — LazyInitializationException](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/LazyInitializationException.html) — error accessing unloaded state without an appropriate `Session`.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — projections, `EntityGraph`, and repository queries.
- [Jackson Databind Documentation](https://github.com/FasterXML/jackson-databind) — bean serialization and property access.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/) — timers, metrics, and observability.
- [HikariCP Documentation](https://github.com/brettwooldridge/HikariCP) — connection acquisition/usage and pool metrics.

Defaults, filter/interceptor behavior, Hibernate connection handling, and SQL generation depend on **Spring Boot, Spring Framework, Hibernate ORM, Jackson, JDBC driver, and DBMS versions**. Verify effective configuration and measure on the actual stack; do not infer connection lifetime or transaction scope solely from `EntityManager` remaining open.
