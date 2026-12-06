# Mapping DTOs Inside the Right Boundary to Control Queries with Spring and Hibernate

## 1. The Problem: A DTO Mapper Can Accidentally Decide SQL Query Counts

A Spring Boot application using Spring Data JPA typically has three familiar layers:

```text
HTTP Controller  ->  Application Service  ->  Repository / EntityManager
     |                       |                         |
  JSON response          Transaction               Hibernate Session
```

Suppose an endpoint returns a list of orders. A developer might write:

```java
@GetMapping("/orders")
public List<OrderDto> listOrders() {
    return orderService.findAllOrders().stream()
            .map(order -> new OrderDto(
                order.getId(),
                order.getCustomer().getName()
            ))
            .toList();
}
```

Looking only at Java, this appears to be a plain object-to-DTO transformation. Yet if `order.customer` is a `LAZY` association, `getCustomer().getName()` can:

- Trigger an extra `SELECT` per order.
- Throw `LazyInitializationException` once the persistence context closes.
- Appear to work during testing thanks to Open Session in View (OSIV) while executing many queries outside application transactions.
- Vary in query counts or results when object graphs, caches, pagination, or repository fetch strategies change.

The root issue lies in **the boundary where data is loaded and where DTOs are constructed**. DTO mapping is not just code organization: it can dictate which associations get touched, when SQL runs, inside which transaction, and whether N+1 happens.

**Core principle:** for data loaded via ORM, perform operations that access entities or lazy associations **inside an intentionally designed query or transaction boundary**, and return complete DTOs before leaving that boundary. For fixed read models, let Hibernate construct DTOs directly from the query so no entity graph even needs hydration.

This lesson focuses on Spring + Hibernate/Jakarta Persistence and does not require any specific DTO mapping framework.

### 1.1. Questions to Answer Before Writing a Mapper

1. Does the endpoint return **entities**, **flat DTOs**, or DTOs with **nested collections**?
2. Which fields are scalars on the root entity, and which sit on associations?
3. Does the mapper run **inside** or **outside** Spring `@Transactional`?
4. How many queries must Hibernate execute to build the response for 1, 10, 100, or 1,000 records?
5. Are `Pageable` and collection `JOIN`s combined?
6. Is `spring.jpa.open-in-view` enabled or disabled?
7. After the service returns, does anything still access Hibernate proxies or persistent collections?
8. Is protected data (tenant, ownership, permissions) already filtered inside the query?

The goal is not forcing every mapper into one giant service, but placing **query management boundaries** where they can be measured and optimized deliberately.

## 2. Three Easily Confused "Boundaries"

### 2.1. HTTP Boundary

The controller receives requests and returns responses. JSON serializers can run after the controller returns a value and invoke getters on that object.

If a controller returns an entity directly:

```java
@GetMapping("/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return orderService.loadOrder(id);
}
```

Jackson may traverse `order.getCustomer()`, `order.getLines()`, or deeper associations. Queries get triggered during serialization, beyond where repositories/services clearly control them.

### 2.2. Spring Transaction Boundary

`@Transactional` is normally applied via a Spring proxy. Calling a proxied public method lets Spring open/join a transaction beforehand and complete it when the method returns or throws appropriately.

```java
@Service
public class OrderQueryService {

    @Transactional(readOnly = true)
    public OrderDetailDto getOrder(Long id) {
        // Operations needing database access should finish inside this method.
    }
}
```

Inside the transaction, Spring binds `EntityManager` to the transaction so Hibernate can load lazy associations. However, `@Transactional` does not automatically prevent N+1: it creates a context where queries can run, without defining the fetch plan.

### 2.3. Persistence Context / Hibernate Session Boundary

A `Session` holds managed entities and their proxies/lazy collections. It is normally tied to a transaction, yet **Session lifetime and transaction lifetime do not always coincide completely**.

For instance, OSIV can keep the `EntityManager` open across the whole web request even after the service transaction ended. A lazy getter can still run SQL inside the controller or during JSON serialization.

Therefore:

- **An open Session** does not mean **a business transaction is still active**.
- **No `LazyInitializationException`** does not mean queries are efficient.
- **Being inside a transaction** does not mean Hibernate fetches the right associations automatically.
- **Already mapped to a DTO** does not guarantee zero proxies if the DTO holds entity references.

## 3. Two Opposite Failures When Mapping DTOs at the Wrong Boundary

### 3.1. LazyInitializationException

A repository loads a list of root entities:

```java
List<PurchaseOrder> findByStatus(OrderStatus status);
```

Service:

```java
@Transactional(readOnly = true)
public List<PurchaseOrder> findOrders(OrderStatus status) {
    return orderRepository.findByStatus(status);
}
```

Controller receives the entity list and maps DTOs:

```java
List<OrderSummaryDto> rows = orderService.findOrders(status)
        .stream()
        .map(o -> new OrderSummaryDto(
            o.getId(),
            o.getCustomer().getName()
        ))
        .toList();
```

If `customer` was not fetched and the `Session` has closed, calling `getName()` leaves Hibernate with no context to initialize the proxy, throwing `org.hibernate.LazyInitializationException`.

Never "fix" this by changing every relationship to `FetchType.EAGER`. That forces unrelated use cases to load extra data or generate unwanted queries.

### 3.2. N+1 When OSIV Is Enabled

If OSIV keeps the `Session` open through the controller/serializer, the code above runs without errors, yet produces:

```text
1 SELECT for Order list
+ N SELECTs loading Customer for each Order not in persistence context/cache
= 1 + N queries, in the worst case
```

In some datasets, shared `Customer`s or cache hits lower the query count below N; relying on data skew or caching is not a dependable fetch strategy for performance.

N+1 problems often stay hidden in development with just a few records, then explode in production.

### 3.3. OSIV Only Delays Errors; It Does Not Fix Design

OSIV lets lazy access work in the web layer under some configs, with trade-offs:

- Queries can run after the application service transaction finishes.
- Controllers/serializers implicitly decide when the database is queried.
- N+1 becomes easy to miss.
- Persistence context/connection handling duration can suffer.
- Data may be read across different transactions/snapshots depending on scenario.
- Returning entities over HTTP risks exposing unintended fields or causing cycles on bidirectional relations.

For applications wanting tight query control in services/repositories, **disabling OSIV** is often worth considering—though turning it off is an architectural decision requiring updating every endpoint that still relies on out-of-service lazy access.

## 4. Configuring Spring Boot to Expose Query Boundaries

In `application.yml`:

```yaml
spring:
  jpa:
    open-in-view: false
    properties:
      hibernate:
        generate_statistics: true
        query:
          fail_on_pagination_over_collection_fetch: true
```

Or `application.properties`:

```properties
spring.jpa.open-in-view=false
spring.jpa.properties.hibernate.generate_statistics=true
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

Meaning:

- `spring.jpa.open-in-view=false`: stops keeping `EntityManager` open per web request just so serializers can touch lazy associations after the service.
- `hibernate.generate_statistics=true`: enables Hibernate statistics useful for measuring queries in test/dev.
- `hibernate.query.fail_on_pagination_over_collection_fetch=true`: in supporting versions, fails fast when attempting pagination on queries with collection fetches that risk in-memory pagination.

Do not leave statistics enabled permanently in every production environment due to overhead; apply per measurement and operational configuration.

### 4.1. Logging SQL in Test/Dev

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Hibernate 6 uses logging categories like `org.hibernate.orm.jdbc.bind` for bind parameters. Enable bind logging only in secure environments because it can log PII, tokens, customer details, or transaction payloads.

**Do not estimate round-trips solely by counting SQL lines** when caching/batching is active. For read queries, combine statement statistics and datasource/JDBC instrumentation when needed.

## 5. Illustrative Model: Order — Customer — OrderLine — Product

We use an order model in a Spring Boot 3 app with Jakarta Persistence and Hibernate.

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : referenced
    CUSTOMER {
        bigint id PK
        varchar name
    }
    PURCHASE_ORDER {
        bigint id PK
        varchar order_number
        timestamp created_at
        bigint customer_id FK
    }
    ORDER_LINE {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        decimal unit_price
    }
    PRODUCT {
        bigint id PK
        varchar sku
        varchar name
    }
```

Example entities (unrelated accessors and constructors omitted):

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public String getName() { return name; }
}
```

```java
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

```java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

In this model:

- `PurchaseOrder.customer` is to-one `LAZY`.
- `PurchaseOrder.lines` is to-many `LAZY` (default for `@OneToMany`).
- `OrderLine.product` is to-one `LAZY`.
- `order.getCustomer().getName()` or `line.getProduct().getName()` can trigger SQL.
- Reading collection `order.getLines()` can trigger separate SQL if uninitialized.

These mappings are illustrative; production code needs proper constructors, validation, versioning, cascade policies, `equals`/`hashCode`, and tenant/authorization restrictions.

## 6. Designing DTOs Around the Actually Needed Shape

List pages normally need flat data:

```java
package com.example.orders.api;

import java.time.Instant;

public record OrderListRowDto(
        Long id,
        String orderNumber,
        Instant createdAt,
        String customerName,
        Long lineCount
) {}
```

Detail pages need nested collections:

```java
package com.example.orders.api;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderLineDto(
        Long id,
        String sku,
        String productName,
        int quantity,
        BigDecimal unitPrice
) {}

public record OrderDetailDto(
        Long id,
        String orderNumber,
        Instant createdAt,
        String customerName,
        List<OrderLineDto> lines
) {}
```

These DTOs contain only primitive/value-like fields, `String`, `BigDecimal`, `Instant`, and lists of other DTOs; **they hold no Entity, Hibernate proxy, PersistentCollection, or EntityManager**.

Immutable Java records suit read models well, though a `List` itself could be mutable if the caller passes a mutable list. You can use `List.copyOf` or defensive builder copies if deeper immutability contracts are needed; `Stream.toList()` in modern Java returns an unmodifiable list.

### 6.1. Do Not Design DTOs Mirroring Every Entity Relationship

If `OrderDetailDto` embeds the whole `Customer` entity, the whole `Product` entity, and recursive `OrderLine.order`, the response mirrors the ORM graph. Serializers touch lazy fields, response sizes bloat, and cycles threaten.

Design DTOs from **the read use case**: which fields does the client genuinely need? Which sensitive fields must be excluded? Which computed values belong in the database or service?

### 6.2. DTOs Are Output Contracts, Not Managed Entities

`OrderDetailDto` is not dirty-checked by Hibernate and has no persistence lifecycle. Modifying a DTO never automatically `UPDATE`s the database. When data changes are needed, the service loads/mutates managed entities inside a write transaction, enforces validation/authorization, and constructs a response DTO afterward.

## 7. Anti-Pattern: Returning Entities from Service and Mapping in Controller

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Service:

```java
@Service
public class OrderService {
    private final PurchaseOrderRepository orders;

    public OrderService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder findOrder(Long id) {
        return orders.findById(id).orElseThrow();
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderDetailDto detail(@PathVariable Long id) {
        PurchaseOrder order = service.findOrder(id);

        return new OrderDetailDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCreatedAt(),
            order.getCustomer().getName(),
            order.getLines().stream()
                .map(l -> new OrderLineDto(
                    l.getId(),
                    l.getProduct().getSku(),
                    l.getProduct().getName(),
                    l.getQuantity(),
                    l.getUnitPrice()
                ))
                .toList()
        );
    }
}
```

**Problem:** `service.findOrder` already returned; its transaction has closed. The mapper touches `customer`, `lines`, and `product` past the boundary. With OSIV off, this throws `LazyInitializationException`. With OSIV on, it executes unexpected `SELECT`s.

Even if `@Transactional` is added to the controller and happens to work, letting an application service or dedicated read service own fetching and DTO construction is better than stretching transactions to HTTP/serialization layers.

## 8. Option A: Map DTOs Directly Inside the Transactional Read Service

Detail payloads with collections usually fit this approach:

1. Query order header along with `Customer` (to-one).
2. Query all `OrderLine`s along with `Product` (to-one) in one query.
3. Construct DTOs from the loaded objects inside `@Transactional(readOnly = true)`.
4. Return the complete DTO to the controller; the serializer needs no `Session`.

This is **fetch intentionally, then map within boundary**.

### 8.1. Repository Querying Header with Customer

```java
package com.example.orders.persistence;

import com.example.orders.domain.PurchaseOrder;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        join fetch o.customer
        where o.id = :id
        """)
    Optional<PurchaseOrder> findHeaderWithCustomer(
        @Param("id") Long id
    );
}
```

`join fetch o.customer` loads `Customer` together with `Order` in this query. Since `customer` is non-nullable to-one in the example, `INNER JOIN` fits. If the association is nullable yet the order should still be returned, consider `left join fetch`.

### 8.2. Repository Querying Lines with Product

```java
package com.example.orders.persistence;

import com.example.orders.domain.OrderLine;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderLineRepository
        extends JpaRepository<OrderLine, Long> {

    @Query("""
        select l
        from OrderLine l
        join fetch l.product
        where l.order.id = :orderId
        order by l.id
        """)
    List<OrderLine> findByOrderIdWithProduct(
        @Param("orderId") Long orderId
    );
}
```

This query loads `OrderLine`s with their `Product`s in a single query via a to-one `JOIN`. `l.order.id` in the predicate can be translated by Hibernate via the FK column without initializing `Order` for every line.

### 8.3. Service Builds DTO Before Transaction Ends

```java
package com.example.orders.application;

import com.example.orders.api.OrderDetailDto;
import com.example.orders.api.OrderLineDto;
import com.example.orders.domain.PurchaseOrder;
import com.example.orders.persistence.OrderLineRepository;
import com.example.orders.persistence.PurchaseOrderRepository;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final PurchaseOrderRepository orders;
    private final OrderLineRepository lines;

    public OrderQueryService(
            PurchaseOrderRepository orders,
            OrderLineRepository lines) {
        this.orders = orders;
        this.lines = lines;
    }

    @Transactional(readOnly = true)
    public OrderDetailDto getDetail(Long orderId) {
        PurchaseOrder order = orders.findHeaderWithCustomer(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        List<OrderLineDto> lineDtos =
                lines.findByOrderIdWithProduct(orderId).stream()
                    .map(line -> new OrderLineDto(
                        line.getId(),
                        line.getProduct().getSku(),
                        line.getProduct().getName(),
                        line.getQuantity(),
                        line.getUnitPrice()
                    ))
                    .toList();

        return new OrderDetailDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCreatedAt(),
            order.getCustomer().getName(),
            lineDtos
        );
    }
}
```

`OrderNotFoundException` is an application runtime exception (or replaced with your project's 404 mechanism). Repository/entity/DTO classes match the illustrative classes from earlier sections.

**Key points:**

- All getter accesses that could hit lazy associations occur **inside one transactional method**.
- The fetch plan is defined in repositories rather than leaving the mapper to trigger SQL by chance.
- Returned DTOs hold scalar values by the time the service returns.
- With the illustrative mapping, fetching an order header with customer and a list of lines with products can typically finish in **two primary SELECTs**, not scaling linearly with line count.
- The number two is the target of this query path, not a promise every system executes only two SQL statements: filters, inheritance, secondary tables, callbacks, caching, dialects, and other mappings can add activity.

### 8.4. Controller Becomes Thin and Hibernate-Independent

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderQueryService queries;

    public OrderController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public OrderDetailDto detail(@PathVariable Long id) {
        return queries.getDetail(id);
    }
}
```

The controller knows nothing about `EntityManager`, never unwraps `Session`, and invokes no lazy getters. The JSON serializer processes only the finished DTO.

### 8.5. "Mapping Inside a Transaction" Does Not Make Any Entity Streaming Safe

If you omit `findByOrderIdWithProduct` and instead write:

```java
order.getLines().stream()
    .map(line -> line.getProduct().getName())
    .toList();
```

without fetching `Product`, the service runs inside the transaction yet still triggers N+1. Transactions enable data access; **fetch plans control query counts**.

Treat the DTO mapper as part of *query plan design*: whichever fields the mapper reads, the repository must know how to supply.

## 9. Option B: Construct DTOs Directly in HQL/JPQL

For flat list pages, loading entities only to map them is unnecessary. Hibernate/JPA offers constructor expressions:

```hql
select new com.example.orders.api.OrderListRowDto(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.name,
    count(l.id)
)
from PurchaseOrder o
join o.customer c
left join o.lines l
group by o.id, o.orderNumber, o.createdAt, c.name
order by o.createdAt desc, o.id desc
```

The query selects only needed data and builds DTOs; no managed entity graph is returned for a mapper to traverse lazily.

### 9.1. Spring Data JPA Repository with Page<DTO>

```java
package com.example.orders.persistence;

import com.example.orders.api.OrderListRowDto;
import com.example.orders.domain.PurchaseOrder;
import java.time.Instant;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select new com.example.orders.api.OrderListRowDto(
                o.id,
                o.orderNumber,
                o.createdAt,
                c.name,
                count(l.id)
            )
            from PurchaseOrder o
            join o.customer c
            left join o.lines l
            where o.createdAt >= :fromTime
            group by o.id, o.orderNumber, o.createdAt, c.name
            order by o.createdAt desc, o.id desc
            """,
        countQuery = """
            select count(o.id)
            from PurchaseOrder o
            where o.createdAt >= :fromTime
            """
    )
    Page<OrderListRowDto> findSummaryPage(
        @Param("fromTime") Instant fromTime,
        Pageable pageable
    );
}
```

Here the data query forms one group per `Order` since `group by` includes the root identity; `count(l.id)` yields the line count (0 for orders with no lines via `left join`). The count query counts orders matching the time filter, matching the data query's logical row count assuming `Customer` is mandatory and no extra filters apply to lines.

If filters on child associations or `HAVING` clauses are added, **redesign the count query** to count qualifying groups/orders accurately. Never assume `select count(o.id)` fits every query.

### 9.2. Service Simply Coordinates and Returns Page DTO

```java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Page<OrderListRowDto> list(
            Instant fromTime,
            Pageable pageable) {
        return orders.findSummaryPage(fromTime, pageable);
    }
}
```

Here, **the DTO conversion boundary sits right inside the repository JPQL query**. The service remains the application transaction/use-case boundary, without having to map entities to DTOs.

### 9.3. If Total Count Is Unneeded, Consider Slice

`Page<T>` typically executes a count query to compute `totalElements`. If the UI only asks "is there a next page?", `Slice<T>` may fit better and avoid count overhead in some use cases.

```java
Slice<OrderListRowDto> findRecentRows(
        Instant fromTime, Pageable pageable);
```

Design `@Query` and sorting to match the repository method. Do not assume `Slice` guarantees a single SQL statement in every setup; measure actual SQL.

### 9.4. Constructor DTOs Do Not Automatically Build Nested Collections

`select new OrderDetailDto(o.id, o.lines)` does not turn a `PersistentCollection<OrderLine>` into `List<OrderLineDto>`. A DTO holding Hibernate entities/collections can still trigger lazy access later.

For nested DTOs, consider:

- Query header + query lines then group/map in the service.
- Two (or a few) constructor projections composed into a DTO.
- Database-specific aggregation/mapping techniques if justified.
- Controlled entity graph/fetch join mapped inside the transaction when data size fits.

## 10. Option C: Using @EntityGraph to Control Fetch Plans

Spring Data JPA supports `@EntityGraph` on repository methods:

```java
import org.springframework.data.jpa.repository.EntityGraph;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    Optional<PurchaseOrder> findWithCustomerById(Long id);
}
```

`EntityGraph` specifies associations to fetch for a use case without manually writing HQL `join fetch`. It is particularly handy for to-one associations and entity lookup queries with stable fetch shapes.

### 10.1. EntityGraph Does Not Change Transaction Boundaries

If the service still returns the entity and the controller maps later, a graph fetching only `Customer` does not ensure `lines` or `line.product` are loaded. Do not use `EntityGraph` as an excuse to return raw entities outside services.

### 10.2. Do Not Pair Large Collection Graphs with Pagination Blindly

A graph containing `lines` or `lines.product` can produce collection `JOIN`s or provider-specific SQL strategies. When combined with pagination, check whether Hibernate limits on the database or falls back to in-memory pagination.

For order list pages, prefer DTO projections without loading collections, or page root IDs first and load details for those IDs.

### 10.3. HQL Fetch Join and EntityGraph Are Two Different Mechanisms

- `join fetch`: declares fetching inside a specific query.
- `@EntityGraph`: declares an attribute graph to fetch for a repository operation.

Never switch all associations to `EAGER` just to make one detail screen work. Bind fetch plans to **read use cases**, avoiding turning one endpoint's needs into global mapping policy.

## 11. Comparing DTO Conversion Locations

| Conversion Location | Example | Advantage | Risk |
|---|---|---|---|
| Controller, outside transaction | `service.findEntities().stream().map(...)` | Short initial code | Lazy exceptions, OSIV N+1, SQL outside service |
| JSON serializer traversing entity | Return `PurchaseOrder` directly | Fewer DTO classes | Hidden fetches, cycles, data leaks, N+1 |
| Service in `@Transactional`, no fetch plan | `order.getLines().stream()` | No lazy error inside TX | Still N+1, too many SQL queries |
| Service in transaction + fetch plan | Query header + lines then map | Controlled queries / nested DTO | Requires shaping queries intentionally |
| Repository JPQL `select new` | `Page<OrderListRowDto>` | Fewer columns, no full entity hydration | Constructor/`COUNT`/`GROUP BY` must align |
| Criteria `cb.construct` or `Tuple` | Dynamic filters/read models | Flexible for dynamic queries | Type/alias complexity |
| Separate cached read model | Materialized/report view | Serves large reports | Separate consistency/update logic |
| HTTP mapper receiving detached entity | Pure mapper post-transaction | Testable without DB | Safe only if all data fetched and mapper touches zero lazy fields |

A mapper outside the service **is not always wrong** if it takes an already-complete read model or proxy-free structure as input. What matters is **where queries are decided**: never let presentation-layer mappers emit SQL.

## 12. Query Budget: Turning Intent into a Measurable Constraint

Rather than vaguely "avoiding N+1," each use case can have a qualitative query budget:

| Use Case | Result Shape | Recommended Query Strategy | SQL Target to Measure |
|---|---|---|---|
| Fetch order ID, number | Flat DTO | Constructor projection | One data `SELECT` |
| Paged order list + customer name + line count | Page DTO | Aggregate projection + count | Data query + optional count query |
| Order detail with N lines and `Product` | Nested DTO | Header to-one fetch + lines to-one fetch | `SELECT` count does not grow linearly with N |
| List of 100 orders with lines | Parent page + nested lines | Page IDs/headers, query lines `IN` IDs, group | Fixed number of queries per page |
| Return aggregate report | Aggregate DTO | `GROUP BY` projection | Grouped aggregate query |
| Update order status | Managed entity | Find + update + needed mapper | Measure write path/flush |

A "query budget" is a target verified with SQL/Statistics on your real version and dialect, not an automatic constraint enforced by Hibernate.

### 12.1. N+1 Can Span Multiple Levels

Example:

```text
Order list (1 query)
  -> Order.customer for N orders (up to N queries)
  -> Order.lines for N orders (up to N queries)
  -> Line.product for M lines (up to M queries)
```

Total queries can grow with both orders and lines. Wrapping the mapper in `@Transactional` makes all those queries run without errors, yet does not make them go away.

### 12.2. Do Not Rely on Caches to Hide N+1

An L2 cache can cut `SELECT` counts on warm runs, yet query counts spike on new data, cache eviction, or fresh instances. Measure query plans under cold-cache conditions and realistic record counts.

If a feature is only fast with a warm cache, document that performance dependency instead of treating it as a stable fetch plan.

## 13. Nested DTOs for an Entire Page: Use a Two-Phase Strategy

Suppose an API needs 20 orders per page, each having multiple lines. A common mistake:

```java
@Query("""
    select o from PurchaseOrder o
    left join fetch o.lines
    order by o.createdAt desc
    """)
Page<PurchaseOrder> findPageWithLines(Pageable pageable);
```

An `Order` with 30 lines produces 30 rows in the SQL join result. A database limit of 20 rows can split an `Order` in half or return only a few `Order`s, causing Hibernate to paginate in memory or warn/fail. Adding `distinct` does not resolve DB result-set cardinality during collection fetches.

### 13.1. Phase 1: Paginate Root IDs

```java
@Query("""
    select o.id
    from PurchaseOrder o
    where o.createdAt >= :fromTime
    order by o.createdAt desc, o.id desc
    """)
Page<Long> findPageIds(
    @Param("fromTime") Instant fromTime,
    Pageable pageable
);
```

Paging runs over root orders without row multiplication from lines.

### 13.2. Phase 2: Fetch Headers and Lines for That Set of IDs

Example repository:

```java
@Query("""
    select o from PurchaseOrder o
    join fetch o.customer
    where o.id in :orderIds
    """)
List<PurchaseOrder> findHeadersWithCustomer(
    @Param("orderIds") List<Long> orderIds
);
```

```java
@Query("""
    select l from OrderLine l
    join fetch l.product
    where l.order.id in :orderIds
    order by l.order.id, l.id
    """)
List<OrderLine> findLinesWithProductForOrders(
    @Param("orderIds") List<Long> orderIds
);
```

Inside the service:

```java
@Transactional(readOnly = true)
public Page<OrderDetailDto> listDetails(
        Instant fromTime, Pageable pageable) {

    Page<Long> pageIds =
            orders.findPageIds(fromTime, pageable);

    List<Long> ids = pageIds.getContent();
    if (ids.isEmpty()) {
        return pageIds.map(id -> {
            throw new IllegalStateException("No rows");
        });
    }

    Map<Long, PurchaseOrder> headerById =
            orders.findHeadersWithCustomer(ids).stream()
                .collect(Collectors.toMap(
                    PurchaseOrder::getId,
                    Function.identity()
                ));

    Map<Long, List<OrderLineDto>> linesByOrderId =
            orderLines.findLinesWithProductForOrders(ids).stream()
                .collect(Collectors.groupingBy(
                    line -> line.getOrder().getId(),
                    LinkedHashMap::new,
                    Collectors.mapping(
                        line -> new OrderLineDto(
                            line.getId(),
                            line.getProduct().getSku(),
                            line.getProduct().getName(),
                            line.getQuantity(),
                            line.getUnitPrice()
                        ),
                        Collectors.toList()
                    )
                ));

    List<OrderDetailDto> dtos = ids.stream()
        .map(id -> {
            PurchaseOrder order = headerById.get(id);
            if (order == null) {
                throw new IllegalStateException(
                    "Order missing while assembling page: " + id
                );
            }

            return new OrderDetailDto(
                id,
                order.getOrderNumber(),
                order.getCreatedAt(),
                order.getCustomer().getName(),
                linesByOrderId.getOrDefault(id, List.of())
            );
        })
        .toList();

    return new PageImpl<>(
        dtos,
        pageable,
        pageIds.getTotalElements()
    );
}
```

This illustrates a read service (repositories/entities/DTOs were declared earlier; import `Map`, `List`, `LinkedHashMap`, `Collectors`, `Function`, `PageImpl`, etc. when implementing). More cleanly for empty pages, real implementations should return:

```java
if (ids.isEmpty()) {
    return new PageImpl<>(
        List.of(), pageable, pageIds.getTotalElements()
    );
}
```

Returning an empty page directly is clearer than the unreached throwing mapper above. The core rule stays the same: **only run phase 2 queries when the ID list is non-empty**.

### 13.3. Why Restore Order from ids?

`where o.id in :orderIds` does not guarantee SQL returns rows in the bound list order. Phase 1 already determined page ordering; iterating `ids.stream()` during assembly preserves exact page order.

### 13.4. Why Does Mapping by FK Differ from Traversing a Lazy Collection?

`line.getOrder().getId()` can typically read the owning association's identity without loading the entire `Order`, though exact behavior depends on Hibernate mapping/proxies/enhancement. To eliminate proxy access in the mapper completely, the line query can return scalar `orderId` via a DTO projection instead of the `OrderLine` entity.

### 13.5. When the ID Set Is Empty

Never bind an empty list to `IN :ids` and rely on provider/dialect handling. Short-circuit early and return an empty page.

### 13.6. Consistency When Phase 1 and Phase 2 Are Separate SELECTs

If an order is deleted or modified between queries, page IDs and headers/lines can diverge. A read-only transaction does not automatically guarantee strict snapshot isolation across all databases. When a use case requires a consistent snapshot, examine transaction isolation, read replicas, and locking strategies.

## 14. When Is Collection Fetch Join Still Reasonable?

Not every collection fetch join is wrong. For example, loading details for **a single order by ID** with a reasonable number of lines:

```hql
select distinct o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

can fit well if results are small and the collection is needed immediately. However:

- SQL repeats `Order` columns for every `Line`.
- Combining multiple bag collections can trigger `MultipleBagFetchException` or Cartesian explosion.
- Adding nested `line.product` fetches widens rows further.
- Do not apply the same query to a paginated root list with `setMaxResults` without checking SQL pagination.
- For an order with tens of thousands of lines, paginate lines separately instead of loading all of them.

Hibernate 6 deduplicates certain entity results for fetch joins, yet **does not eliminate the SQL join row cost**.

### 14.1. Large Entity Graphs Do Not Replace Read-Model Design

A graph loading `customer`, `lines`, and `lines.product` for every `Order` can turn into "load everything," pressuring memory and network. Prefer selecting data per screen.

## 15. Hibernate Batch Fetching as Another Option

When many `LAZY` proxies remain unfetched, Hibernate can batch loads with `@BatchSize` or `hibernate.default_batch_fetch_size`.

Example:

```java
@Entity
@BatchSize(size = 32)
public class Product {
    // ...
}
```

or:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Instead of one `SELECT` per `Product` proxy, Hibernate loads a batch of keys in an `IN` query per dialect/provider capability. This mitigates N+1 when traversing multiple to-one proxies or collections under suitable mappings.

**Batch fetching is not JDBC INSERT batching.** This is a read optimization. It neither guarantees one query per screen nor removes the requirement to map DTOs inside a controlled boundary.

### 15.1. When Should Batch Fetching Be Used?

- Many `LAZY` associations must be loaded in groups.
- Writing dedicated projections or fetch joins for every use case is impractical.
- Enough entities/collections are read to benefit.
- Query counts and memory are measured after enabling it.

Do not set a massive global batch size without measuring, as bind parameter counts and SQL size increase—especially on databases with `IN`-clause limits.

## 16. Constructor Projections vs Entity Fetching + Mapping: Choosing by Shape

| Aspect | HQL `select new` DTO | Fetch Entity Then Map in Service |
|---|---|---|
| Flat scalars/fields | Ideal | Often loads excess state |
| Aggregates `count`/`sum` | Fits well | Risks N+1 if counting collections |
| Nested DTO collections | Does not auto-build collections | Can compose after proper fetching |
| Entities in persistence context | Unneeded for pure DTOs | Holds managed entities |
| Selected columns | Exact projection columns | Typically loads full mapped entity state |
| Constructor coupling | Yes, order/types must match | Mapper depends on getters |
| `LazyInitializationException` post-service | No for pure scalar DTOs | No if DTO completed before return |
| N+1 | Avoidable with right SQL | Requires explicit fetch plan/batch/projection |
| Entity updates | Unsuitable as write model | Fits managed state |
| Dynamic filters | Combinable with Criteria | Combinable with `EntityGraph`/specifications |

For **REST lists/searches**, consider repository-level projections first. For **detail/nested responses**, use a transactional read service orchestrating controlled queries and mapping to DTOs.

## 17. Mapping DTOs with MapStruct or Hand-Written Mappers

A pure mapper can live in the application/API module:

```java
public final class OrderDtoMapper {

    private OrderDtoMapper() {}

    public static OrderLineDto toLineDto(OrderLine line) {
        return new OrderLineDto(
            line.getId(),
            line.getProduct().getSku(),
            line.getProduct().getName(),
            line.getQuantity(),
            line.getUnitPrice()
        );
    }
}
```

With MapStruct:

```java
@Mapper(componentModel = "spring")
public interface OrderMapper {
    @Mapping(target = "customerName", source = "customer.name")
    OrderHeaderDto toHeaderDto(PurchaseOrder order);
}
```

MapStruct generates Java code calling getters. **It neither defines fetch plans nor prevents N+1/`LazyInitializationException`.** If a getter accesses `customer.name` and the association is unfetched, the generated mapper triggers SQL just like a hand-written one.

### 17.1. Clear Boundary of Responsibilities

- Repository/read DAO: decides SQL, fetch graph, or projection.
- Transactional service: coordinates use case, authorization, result composition, transaction boundary.
- Mapper: converts already-loaded values into DTOs, minimizing side effects.
- Controller: validates requests, invokes service, returns HTTP response.
- Serializer: converts DTOs to JSON, **never needing a Session**.

You do not have to split every step into a separate class. What matters is preventing mappers or serializers from emitting SQL uncontrolled by the query designer.

### 17.2. Mappers Can Contain Calculations Deliberately

Example:

```java
BigDecimal lineTotal =
        line.getUnitPrice()
            .multiply(BigDecimal.valueOf(line.getQuantity()));
```

This scalar computation does not touch the database and is safe when inputs are already present. Computing "order total" by lazy-loading all lines for every order on a list screen becomes a query problem. For list summaries, SQL `sum(...)` or a dedicated read model is far more efficient.

## 18. @Transactional(readOnly = true): Helpful, Not Magic

Spring annotation:

```java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(Long id) {
    // ...
}
```

can start a transaction and pass read-only hints to Hibernate/JDBC; depending on Spring/Hibernate version, it can adjust flush behavior or optimize dirty checking. However, it:

- Does not guarantee the database rejects all `UPDATE`s.
- Does not guarantee a consistent snapshot across multiple `SELECT`s under every isolation level.
- Does not automatically fetch `LAZY` associations.
- Does not eliminate N+1.
- Does not allow accessing lazy proxies after the transaction/persistence context closes.

When a service is a **read use case**, `readOnly = true` communicates intent. Getting the right query count still depends on fetch plans and mapping.

### 18.1. Place Annotation on the Entry Point Invoked via Spring Proxy

```java
@Service
public class QueryService {

    public OrderDetailDto externalCall(Long id) {
        return this.internalRead(id);
    }

    @Transactional(readOnly = true)
    public OrderDetailDto internalRead(Long id) {
        // ...
    }
}
```

If `externalCall` is invoked from another bean and then calls `this.internalRead`, normal self-invocation **bypasses the Spring proxy**, so the annotation on `internalRead` may not apply in proxy mode.

Prefer placing transactions on public service entry points invoked through Spring bean proxies, or extract transactional components where justified.

### 18.2. Private @Transactional Methods Are Also Not Proxy Entry Points

`@Transactional` on a private method in normal Spring proxy setups does not create a transaction when called directly. Never rely on annotations placed where interception does not occur.

### 18.3. Avoid Long Network I/O Inside Read Transactions Unless Necessary

If loading from the database and then calling an external API:

```text
DB transaction opened
    -> SELECT orders
    -> HTTP call to another service (2 seconds)
    -> map DTO
DB transaction closed
```

The transaction stays open during the HTTP wait, holding resources longer. If DTO data is complete right after the `SELECT`, construct the DTO and close the transaction before calling external APIs when business consistency permits.

When coordinating multiple data sources, design dedicated orchestration and consistency contracts rather than stretching a DB transaction for mapper convenience.

## 19. @Async and Thread Boundaries

Persistence contexts should not be shared arbitrarily across threads. A common mistake:

```java
@Transactional(readOnly = true)
public void scheduleExport(Long orderId) {
    PurchaseOrder order = orders.findById(orderId).orElseThrow();

    CompletableFuture.runAsync(() -> {
        // May run on another thread after Session closes.
        String customer = order.getCustomer().getName();
    });
}
```

Lazy proxies on another thread lack valid session/transaction guarantees; passing managed entities across thread boundaries is unsafe.

### 19.1. Pass IDs or DTO Snapshots

Option 1: build the complete DTO inside the transaction and pass the immutable DTO to the job.

```java
OrderDetailDto dto = queryService.getDetail(orderId);
exportExecutor.submit(() -> export(dto));
```

Option 2: pass only `orderId`, and let the job open a fresh transaction when reloading current state:

```java
@Async
@Transactional(readOnly = true)
public void exportOrder(Long orderId) {
    OrderDetailDto dto = queryService.getDetail(orderId);
    export(dto);
}
```

The second example requires ensuring calls go through Spring proxies, clear transaction boundaries, and bounded export durations. Usually it is best to **read the DTO in a short transactional method, end the transaction, and then perform export I/O** so database transactions are not held during file/network writes.

### 19.2. Snapshot vs Reload?

- **DTO snapshot**: reflects state at the time the request/event was created; fits historical audits/exports when fields are complete.
- **Pass ID only**: worker reads the latest state when executing; fits "process current state" tasks.
- **Managed entity/proxy**: unsuitable payload across queues/threads/HTTP.

Choose based on business semantics, not just to dodge `LazyInitializationException`.

## 20. DTO Mapping After a Write Transaction

Read endpoints are not the only place this matters. After creating an `Order` or updating status, a service may want to return a response:

```java
@Transactional
public OrderDetailDto createOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(...);
    // Set associations, validate, persist...
    entityManager.persist(order);

    // Ensure DTO data is ready:
    // entity fields, generated IDs, computed columns, associations.
    return mapper.toDetailDto(order);
}
```

Points to watch:

- Generated IDs may be known before `INSERT` with sequences or only after `INSERT` with identity, depending on the Hibernate generator.
- Values populated by DB triggers/defaults/generated columns may not be reflected in the Java object until appropriate `flush`/`refresh`.
- Mapping an insufficiently loaded `LAZY` collection inside the transaction can still issue many SQL statements.
- After writing, mapping a DTO from a managed entity reflects uncommitted in-memory state; if commit fails, normal proxy transaction flows prevent returning success, yet non-DB side effects before commit must still be avoided.
- Validation and authorization belong before writes; never rely on DTO mappers to enforce domain state.

### 20.1. Avoid Redundant Queries Just to Build a Response

If the create command already holds all data needed for the response, build the DTO from known in-transaction state without reloading the whole graph. If DB-computed values are needed, use targeted `flush`/`refresh`. Never call `refresh` on every entity out of habit.

### 20.2. Transaction Events and AFTER_COMMIT

`@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` runs after commit; listeners should not assume they can lazy-load arbitrary associations from an entity/proxy carried in the event. Event payloads should carry IDs or pre-built DTO snapshots, and if a listener needs DB reads, it should open a clear new transaction.

## 21. Streaming and Lazy Result Boundaries

Spring Data JPA can return `Stream<T>` from repositories; some providers back streams with cursors/streaming. If a service returns a `Stream` straight to a controller, the transaction/`EntityManager` may close before the stream is consumed.

Risky example:

```java
@Transactional(readOnly = true)
public Stream<OrderListRowDto> streamRows() {
    return repository.streamOrders();
}
```

If the caller consumes the `Stream` after the service returns, JDBC/persistence resources may no longer be valid. Instead, **consume the stream within the transaction boundary** and close it properly:

```java
@Transactional(readOnly = true)
public void exportRows(Consumer<OrderListRowDto> sink) {
    try (Stream<OrderProjection> stream = repository.streamOrders()) {
        stream.map(this::toDto)
              .forEach(sink);
    }
}
```

Still, the `sink` callback should not perform slow external I/O or arbitrary DB calls inside the transaction. For large exports, consider paginated/chunked queries and processing results outside transactions in batches.

### 21.1. Page.map Can Execute Inside or Outside a Transaction

`Page<T>.map(converter)` executes immediately when called. If `Page<PurchaseOrder>` is returned from the service and the controller calls `page.map(mapper)`, the mapper runs outside the transaction.

Invoke `page.map(...)` inside the transactional method if the mapper needs entity getters, or better yet, query `Page<DTO>` directly from the repository for fixed read models.

## 22. Interface Projections in Spring Data JPA

Besides constructor DTOs, Spring Data JPA supports interface projections:

```java
public interface OrderRowView {
    Long getId();
    String getOrderNumber();
    String getCustomerName();
}
```

Example query:

```java
@Query("""
    select o.id as id,
           o.orderNumber as orderNumber,
           c.name as customerName
    from PurchaseOrder o
    join o.customer c
    where o.id = :id
    """)
Optional<OrderRowView> findView(@Param("id") Long id);
```

Spring Data can create a proxy implementing the projection interface to read aliases/scalar values. This is convenient for flat responses.

However:

- Interface-based projections have Spring Data version-specific rules for aliases/property resolution; write explicit queries and integration tests.
- Nested interface projections across associations do not mean the query selects only a few columns or avoids multi-table joins.
- Open projections using SpEL can access multiple attributes and are harder to optimize than closed projections.
- Returning a projection proxy from a service requires ensuring it holds only materialized scalars; if it relies on nested lazy entities, the boundary problem remains.

For long-lived APIs and complex contracts, Java record/class constructor DTOs are usually easier to reason about.

## 23. Controlling Pagination, ORDER BY, and Datasets

### 23.1. Deterministic ORDER BY

When multiple orders share `createdAt`, sorting by timestamp alone produces nondeterministic order across pages. Include a unique tie-breaker:

```hql
order by o.createdAt desc, o.id desc
```

This prevents duplicates/omissions across pages within a snapshot; newly inserted rows between requests can still shift offset pagination.

### 23.2. Count Queries Must Match Data Semantics

When a data query uses `LEFT JOIN`, filters, `GROUP BY`, or `HAVING`, the count query must not invent simplified predicates omitting conditions. Count **the valid root/group rows** represented by the page.

### 23.3. Avoid Huge OFFSETs on Heavy Workloads

For large datasets and deep pagination, keyset/seek pagination is often faster than offset pagination using a consistent sort key such as `(createdAt, id)`. DTOs should supply cursor fields or securely designed cursor tokens. This is an API design decision, not solely a Hibernate decision.

### 23.4. One API Page Need Not Be One SQL SELECT

`Page<DTO>` normally runs a data query plus a count query; a detail page can run header + lines queries. The goal is **controlled query counts fitting the shape**, not cramming every use case into one massive `JOIN`.

## 24. Security and Multi-Tenant Filtering Belong Inside Queries

An endpoint `GET /orders/{id}` cannot just take an ID, load, map a DTO, and hope a serializer hides sensitive fields. The application service must enforce read authorization.

You can embed tenant/ownership checks directly in repository queries:

```java
@Query("""
    select o from PurchaseOrder o
    join fetch o.customer
    where o.id = :id
      and o.tenantId = :tenantId
    """)
Optional<PurchaseOrder> findHeaderForTenant(
    @Param("id") Long id,
    @Param("tenantId") Long tenantId
);
```

This assumes `PurchaseOrder` actually maps a `tenantId` property; otherwise map it or apply an appropriate authorization policy. Never add query filters referencing nonexistent properties.

Line queries must share the same scope/ownership:

```hql
select l
from OrderLine l
join fetch l.product
where l.order.id = :orderId
  and l.order.tenantId = :tenantId
```

Avoid the flaw where headers filter by tenant yet the lines query is a public API callable directly with another tenant's `orderId`.

### 24.1. DTOs Reduce Field Exposure, Not Replace Authorization

DTOs strip cost prices, internal notes, tokens, or unneeded PII. Yet DTO mapping is not an access-control barrier; `WHERE` clauses and service rules remain responsible for verifying the caller can read that row.

### 24.2. Never Use OSIV to Bypass Missing Authorization

If a serializer accesses associations containing data from varied permission scopes, SQL may fire without the use case's authorization filters. Deliberately designed projections/fetch queries clarify exactly what data may be retrieved.

## 25. Database Isolation and Consistency of Multi-Query DTOs

An `OrderDetailDto` assembled from:

1. `SELECT` order header/customer.
2. `SELECT` order lines/product.

If another transaction updates the order/lines between those two `SELECT`s, the two parts of the DTO can reflect **different points in time**, depending on isolation level and replication. `@Transactional(readOnly=true)` groups calls in one Spring transaction, yet does not guarantee a unified snapshot across all databases.

For example, under `READ COMMITTED`, each statement sees a fresher snapshot, so the header may be "older" while lines have changed. When business rules demand a tighter snapshot (financial reports, audits), consider:

- Isolation levels such as `REPEATABLE READ`/`SNAPSHOT` per database.
- Reading from primary vs. replica.
- Optimistic version checks or version tokens.
- Locking and throughput trade-offs.
- An appropriate SQL projection or materialized read model if logic permits.

Do not stretch transactions casually assuming consistency follows automatically. Correctness depends on isolation and the data model.

## 26. Special Lazy Accesses: Proxy IDs, toString, and JSON

### 26.1. Reading IDs May Skip Loading Entities; Other Properties Load Them

In many Hibernate proxy cases, calling `line.getProduct().getId()` retrieves the identifier without a full `Product` `SELECT`. Calling `getName()`, however, requires `Product` state and triggers a `SELECT`. Exact behavior depends on proxy/enhancement and mappings.

Never build a query budget on an unmeasured proxy "trick." When an ID is needed in a read projection, select the FK/path directly in HQL.

### 26.2. toString/Logging Can Trigger Queries

A Lombok `@ToString` on an entity with lazy relationships can emit SQL when logging the entity or cause recursion:

```java
log.debug("order={}", order);
```

If `toString()` traverses `lines`/`customer`, that log line can fire multiple queries. Avoid auto-including associations in `toString`/`equals`/`hashCode`.

### 26.3. Jackson Annotations Are Not a Fetch Strategy

Annotations like `@JsonIgnore`, `@JsonManagedReference`, or Hibernate Jackson modules influence serialization, yet do not replace DTO contracts or query plans. At best they skip certain fields rather than fixing lifecycle and performance issues.

## 27. Integration Tests to Prove Mappers Do Not Cause N+1

Unit tests mocking repositories do not reproduce SQL or lazy loading behavior. Write at least a few **integration tests** against real Hibernate and a suitable test database.

### 27.1. Scenario Setup

- Seed several `Order`s with `Customer` and 1, 10, 100 `OrderLine`s.
- Disable OSIV in the test profile.
- Call through the service's Spring bean proxy.
- Separate setup/seed transactions from query measurement.
- Clear the persistence context so prefetched setup data is not reused.
- Enable Hibernate `Statistics` or use a datasource proxy.
- Assert the returned DTO is complete.

### 27.2. Example Measuring Prepared Statements

```java
@SpringBootTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class OrderQueryServiceIT {

    @Autowired
    private OrderQueryService queryService;

    @Autowired
    private EntityManagerFactory emf;

    @Test
    void detailLoadsLineProductsWithoutNPlusOne() {
        Long orderId = seedOrderWithLinesInCommittedTransaction(50);

        SessionFactory sf = emf.unwrap(SessionFactory.class);
        Statistics stats = sf.getStatistics();
        stats.setStatisticsEnabled(true);
        stats.clear();

        OrderDetailDto dto = queryService.getDetail(orderId);

        assertThat(dto.lines()).hasSize(50);

        long prepared = stats.getPrepareStatementCount();
        assertThat(prepared).isLessThanOrEqualTo(3);
    }
}
```

`seedOrderWithLinesInCommittedTransaction` is an assumed fixture helper that must commit seed data separately from measurement. `getPrepareStatementCount()` measures `SessionFactory` prepared statements, not total network round-trips; the threshold `3` illustrates two main queries plus minor stack overhead.

**Isolate tests:** `SessionFactory`-level statistics can be skewed by concurrent requests/tests, and caching can lower statement counts. Do not treat this counter as an absolute SLA under parallel test execution.

### 27.3. Test Through HTTP/Controller to Catch Out-of-Transaction Lazy Access

Invoke `MockMvc` or a real REST integration test with `spring.jpa.open-in-view=false`, without accidentally annotating the test method with `@Transactional` which would keep a `Session` open across the whole request.

Verify the endpoint returns complete JSON DTOs. If a controller still maps entities post-service, this test catches `LazyInitializationException` that service-only unit tests miss.

### 27.4. Test Increasing Cardinality

Run two datasets:

- 1 order with 1 line.
- 1 order with 100 lines.

If `SELECT` counts scale nearly linearly with line count, N+1 is likely present. If `SELECT` counts stay around two primary queries, the fetch plan matches the designed shape.

Query counts also depend on product reuse and L2 caches, so cold caches and fixtures with unique `Product`s highlight problems clearly.

### 27.5. Test Pagination with Collections

Enable `fail_on_pagination_over_collection_fetch` so tests catch `Pageable` queries combined with to-many fetch joins. Verify pages return the right number of parents without truncated collections or duplicates.

### 27.6. Test That No Hibernate Proxies Are Returned

A serialization test takes `OrderDetailDto` from the service and serializes it **after the method's transaction has closed**. If the DTO holds only strings/numbers/records, serialization needs zero DB queries. Measure statement counts before and after serialization to detect leaked lazy accesses.

## 28. Production Observability and Query Count Investigation

When latency rises, distinguish these problem categories:

1. **Many SELECTs:** mapper touches lazy associations; counts grow with row counts.
2. **One huge SELECT:** fetch joining multiple collections creates a Cartesian product or overly wide rows.
3. **One slow SELECT:** missing indexes, unoptimized filters/sorts, poor database plans.
4. **Expensive count query:** Spring Data `Page` needing totals with complex `GROUP BY`/filters.
5. **Overly long read transaction:** external I/O, heavy mapping, slow streaming.
6. **Cache-dependent performance:** cold caches much slower than warm runs.
7. **Replica lag/isolation:** multi-query DTOs observing inconsistent snapshots.
8. **Blocking thread/connection pressure:** ORM JDBC is blocking; size thread and connection pools together.

Combine:

- Hibernate `Statistics`.
- SQL logging in safe environments.
- Datasource proxies or JDBC tracing.
- Spring observability/metrics/tracing.
- Database slow query logs and execution plans.
- Response sizes, time-to-first-byte, row counts, and queue/connection pool metrics.

Do not optimize solely by SQL count; one giant join query can be worse than a few small queries. Aim for throughput, latency, memory, and correctness measured on real workloads.

## 29. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| `LazyInitializationException` in controller | Mapper invokes lazy getter post-service transaction | Return complete DTO from read service/projection |
| Endpoint works with OSIV on yet is slow | SQL runs in mapper/serialization | Plan disabling OSIV, design fetch plans |
| Still N+1 despite `@Transactional` | Missing fetch plan | Join to-one, separate to-many query, projection/batch fetch |
| `@EntityGraph` pulls excessive data | Graph fetches too many associations | Narrow graph to the use case |
| `Pageable` + collection fetch warning/error | Join multiplies parent rows | Page parent IDs first, load children separately |
| DTO holds entity so serializer hits DB | DTO is not a pure scalar snapshot | Replace entity references with scalar fields/DTOs |
| Page content right yet wrong total | Count query lacks matching filter/group semantics | Write explicit count query |
| MapStruct fails to avoid lazy exception | Generated mapper still calls lazy getters | Fetch required data, map inside boundary |
| Interface projection still emits unwanted `JOIN` | Nested/open projection | Inspect SQL, use constructor projection when needed |
| Private/self-invoked `@Transactional` doesn't work | Bypasses Spring proxy | Place transaction on proxied public entry point |
| `@Async` receives entity and hits lazy error | Entity passed across threads | Pass DTO snapshot/ID, open new transaction |
| `Page.map` in controller triggers lazy load | Converter runs post-service transaction | Map in service or query `Page<DTO>` directly |
| Query counts look clean in test yet N+1 in prod | Test keeps Session/cache/transaction too broad | Test cold cache, OSIV off, realistic seeds |
| DTO mixes inconsistent header and lines | Multiple `SELECT`s under unsuitable isolation | Define snapshot requirements and isolation |
| Tenant data leak | Query filters only by ID, missing ownership | Filter/authorize in repository/service |
| Memory spike fetching tens of thousands of children | Over-broad graph fetch | Paginate children, batch/chunk/read model |
| `readOnly` transaction yet code writes | `readOnly` is a hint, not an absolute permission lock | Separate read/write paths and check DB policies |
| Huge/slow JSON response | DTO mirrors full entity graph | Tailor DTO to screen/use case |
| Sudden query spike after cache eviction | Fetch plan relied on cache hits | Measure cold cache, fix query strategy |

## 30. Workflow for Designing a Read Endpoint with Spring + Hibernate

### Step 1: Define the Response Shape

For example: "An order detail has `id`, `number`, `customerName`, and all lines with `sku`, `quantity`, and `unitPrice`." Do not fetch the entire entity graph by default.

### Step 2: Identify Fields Coming from Associations

Flag `order.customer.name`, `order.lines`, and `line.product.sku` as fields capable of triggering lazy loads.

### Step 3: Define the Application Transaction Boundary

Public read service called via Spring proxy:

```java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(Long id) { ... }
```

### Step 4: Choose the Query Strategy

- Flat scalar DTO: JPQL constructor projection/Criteria.
- Detail with small nested collections: query header + children, or controlled fetch join.
- Parent page with children: page root IDs first, then bulk load children.
- Summary reports: aggregate projections.
- Entity needing updates: managed entity inside write service.

### Step 5: Map to DTO Before Returning

Never return Hibernate proxies or persistent collections to controllers/serializers. Mappers should need zero database calls once the fetch plan supplies complete inputs.

### Step 6: Disable OSIV in Test Environments

Verify endpoints work cleanly when the persistence context does not extend into JSON serialization.

### Step 7: Test Query Counts and Pagination

Compare query counts across 1/10/100 child rows. Test count queries, deterministic page ordering, null associations, access permissions, and post-transaction serialization.

### Step 8: Observe Production

Monitor SQL, response size, p95 latency, DB CPU/locks, query counts, and connection pools. Tune fetch plans based on evidence rather than assuming "the mapper is simple."

## 31. Practice Exercises

**Exercise 1 — Lazy exception.** Build a repository loading `Order` without fetching `Customer`, have the service return the entity, and let the controller call `getCustomer().getName()`. Disable OSIV and observe the error.

**Exercise 2 — OSIV N+1.** Enable OSIV in a test environment, load 100 `Order`s, and map customer names in the controller. Measure `SELECT` count, then disable OSIV and move mapping into the service.

**Exercise 3 — To-one fetch.** Write a `join fetch o.customer` query and map the order header to a DTO inside `@Transactional(readOnly=true)`. Measure query count.

**Exercise 4 — 50-line detail.** Use two queries (header + lines/product) to build a detail DTO. Verify query counts do not scale linearly with line count.

**Exercise 5 — Constructor projection.** Create an `OrderListRowDto` record and a JPQL `select new` fetching order number, customer name, and line count.

**Exercise 6 — Page and count.** Add `Pageable` to the list DTO and write an accurate count query. Seed orders sharing identical timestamps and ensure `ORDER BY` has an `id` tie-breaker.

**Exercise 7 — Collection fetch paging.** Write a `left join fetch o.lines` query returning `Page<Order>`; enable `fail_on_pagination_over_collection_fetch` and observe the failure. Replace with page IDs + bulk lines.

**Exercise 8 — EntityGraph.** Use `@EntityGraph(attributePaths={"customer"})` and compare SQL with an HQL to-one fetch join.

**Exercise 9 — Batch fetching.** Enable `hibernate.default_batch_fetch_size` and compare `SELECT` counts for 100 lazy `Product` proxies against the previous setup.

**Exercise 10 — MapStruct.** Write a mapper for `customer.name` and demonstrate that annotation mapping does not prevent N+1 when the fetch plan is missing.

**Exercise 11 — Async.** Pass a detached `Order` to an async worker and observe errors/race conditions. Fix by passing only the ID or a DTO snapshot.

**Exercise 12 — Interface projection.** Use a Spring Data interface with explicit aliases; compare with constructor DTOs on type safety and SQL.

**Exercise 13 — Query count integration.** Write a Spring Boot test with OSIV off, Statistics on, committed seed data, asserting both DTO contents and prepared statements below a reasonable threshold.

**Exercise 14 — Authorization.** Add `tenantId`/`ownerId` to order detail and lines queries. Write a test proving another tenant's order cannot be retrieved.

**Exercise 15 — Consistency.** Have another transaction insert a line between two `SELECT`s of a detail service; analyze results under `READ COMMITTED` vs. a stronger isolation level.

## 32. Self-Check Questions

**1. Why can mapping DTOs in a controller emit SQL?**

Because mappers read getters of lazy associations while the entity remains attached to an open `Session` (e.g., OSIV), or throw `LazyInitializationException` if the `Session` has closed.

**2. Does @Transactional automatically fix N+1?**

No. Transactions allow lazy access to run, while fetch plans/query design govern `SELECT` counts.

**3. Does disabling OSIV stop Hibernate from working?**

No. Hibernate continues working within transaction/repository boundaries. Disabling OSIV exposes places where code previously relied on a `Session` in the web layer.

**4. When should constructor DTO projections be used?**

When results have a flat or fixed aggregate shape and hydrating an entity graph is unnecessary.

**5. Why aren't nested DTO lists easy with a single `select new`?**

Constructor expressions construct one DTO per SQL row; they do not automatically aggregate multiple rows into a nested child collection.

**6. Why are collection fetch joins paired with Pageable dangerous?**

`JOIN`s multiply one parent across multiple SQL rows, causing database row `LIMIT`s not to align with the parent page count.

**7. Does MapStruct automatically determine fetch plans?**

No. Generated mappers invoke getters; Hibernate lazy behavior remains identical to hand-written mappers.

**8. Where should Page.map be called if the input is an entity?**

Inside a transactional service if the mapper needs lazy fields; better yet, query `Page<DTO>` directly when possible.

**9. Why isn't `@Transactional(readOnly=true)` enough to guarantee a snapshot?**

Because consistency across multiple `SELECT`s also depends on isolation level, DB behavior, and replica routing.

**10. Should entities be passed to `@Async`?**

No. Pass an ID to load in a fresh transaction or pass a materialized DTO snapshot.

**11. Does a query budget mandate exactly one SQL statement?**

No. A few well-structured queries are often better than one overly wide join or linear N+1.

**12. Why don't DTOs replace authorization?**

DTOs only define returned fields; data visibility permissions must be enforced in queries/services.

## 33. Key Takeaways

- **Mapping DTOs at the right boundary** means completing all needed data access inside a transactional query/service boundary and returning only materialized read models to the controller.
- `LazyInitializationException` signals access to a lazy association after the `Session` is gone; OSIV masks that error while letting queries run in the web layer.
- `@Transactional(readOnly=true)` marks a read unit; **it does not solve N+1** and does not guarantee database snapshots across all isolation levels.
- For flat DTOs, **constructor projections** or typed repository projections are usually clear and efficient.
- For nested DTOs, **load with an explicit fetch plan and map inside the service**; avoid per-row lazy accesses and test query counts.
- `join fetch` or `@EntityGraph` work well for to-one associations; for **to-many + pagination**, prefer paging root IDs first and bulk-loading children.
- Both hand-written mappers and MapStruct call getters; neither builds fetch plans. `Page.map` executes wherever called, not inside a transaction by default.
- Disabling `spring.jpa.open-in-view` in tests is a great way to catch boundary leaks; verify with integration tests, SQL logs, and Hibernate `Statistics`.
- Never pass managed entities/proxies to controller serialization, async workers, message queues, or other threads expecting complete data.
- Pure DTOs reduce Hibernate coupling, prevent queries during JSON serialization, and establish explicit API contracts.
- Query count control must go hand in hand with correctness: authorization, pagination, nullability, transaction isolation, and realistic data volumes.

### References

- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Data JPA Reference — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Spring Data JPA Reference — JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Spring Data JPA Reference — EntityGraph](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-graph.html)
- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM 6.6 User Guide — Querying](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#hql)
- [Hibernate ORM 6.6 — HQL Query Language](https://docs.jboss.org/hibernate/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
