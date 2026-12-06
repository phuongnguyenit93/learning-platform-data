# Returning DTOs Across Application Boundaries to Prevent Unexpected Lazy Loading

In Hibernate, a Java entity is not merely a plain data container. While managed by a `Session` or `EntityManager`, an entity can be tied to a **Persistence Context**, **proxies**, **persistent collections**, **dirty checking**, and on-demand attributes (*lazy loading*). Consequently, returning raw entities from a repository through a service, controller, JSON serializer, or asynchronous job can trigger SQL queries at unexpected moments.

Example:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder findOrder(@PathVariable Long id) {
    return orderService.findOrder(id);
}
```

If `PurchaseOrder.customer` or `PurchaseOrder.lines` is a lazy association, Jackson may invoke getters while building JSON. One of two outcomes can occur:

- If the Persistence Context has already closed, the serializer accesses an uninitialized lazy association and Hibernate throws `LazyInitializationException`.
- If the `Session` remains open thanks to Open Session in View (OSIV), the serializer can trigger bursts of extra SQL, even creating **N+1 queries** invisible to the service layer.

A safer strategy is to **return DTOs (Data Transfer Objects) across application boundaries**, keeping entities strictly for business operations inside an appropriate Persistence Context scope.

```text
Controller / API
      ↑
   DTO / record
      ↑
Service — maps or projects inside a transaction
      ↑
Repository — entity / scalar / projection
      ↑
Hibernate Session / Persistence Context
      ↑
Database
```

**Core principle:** decide all data to be returned **before leaving the transaction-owning layer**, load that data using an appropriate fetch plan or projection, convert to a DTO holding no proxies or managed entities, and only then pass the DTO across service, HTTP, message queue, cache, or background job boundaries.

Because this lesson belongs to the **Results and Pagination** section, beyond lazy loading we also cover building DTOs for list and detail pages, paginating without misusing collection fetches, counting total rows accurately, and measuring N+1 in multi-result queries.

---

## 1. Entities Are Not API Contracts

JPA entities model persistence data and lifecycles:

- Have identifiers and table mappings.
- Have `@ManyToOne`, `@OneToMany`, `@OneToOne`, and `@ManyToMany` associations.
- Can contain proxies and persistent collections.
- Can be tracked by Hibernate to automatically emit `UPDATE`s when fields change.
- Can carry cascades, orphan removal, entity callbacks, `@Version`, and filters.
- Can evolve whenever database mappings or relationships change.

DTOs serve a different purpose:

- Carry only the fields the use case permits and needs to return.
- Form the output contract of an API, service, job, or message.
- Can represent aggregated or formatted values.
- Have no managed entity lifecycle and do not depend on a `Session` to fetch more data.
- Can be designed as immutable Java `record`s.
- Can be versioned independently of the database schema.

| Criterion | Entity | DTO / record |
| --- | --- | --- |
| Primary role | Domain / persistence model | Data crossing application boundaries |
| Hibernate dirty checking | Yes when managed, depending on mapping/mode | No |
| Lazy association proxies | Can contain them | Should not contain them |
| Persistent collections | Can have them | Uses plain Java collections |
| Field edits auto-saved to DB? | Potentially, if managed and dirty | No |
| Structure coupled to DB mapping | Typically yes | Should follow use case / API |
| JSON serialization | Risks unintended queries | Easier to control |
| Pagination safety | Depends on fetch plan | Can select strictly needed data |

**A DTO is not a full clone of an entity.** Copying every field and embedding related entities inside a DTO simply preserves lazy-loading issues in another guise.

## 2. Why Can a Getter Fire SQL?

Example entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

When the application calls:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

Customer customer = order.getCustomer();
```

`getCustomer()` may return only an **uninitialized proxy**. Once the application reads state:

```java
String name = customer.getName();
```

Hibernate can emit:

```sql
select c.id, c.name
from customers c
where c.id = ?;
```

For collections:

```java
List<OrderLine> lines = order.getLines();
```

may return just a wrapper. Yet:

```java
for (OrderLine line : lines) {
    System.out.println(line.getSku());
}
```

typically triggers Hibernate to fetch the order's `order_lines` rows.

### Accessing Lazy State After the Session Closes

```java
PurchaseOrder detached;

try (EntityManager em = emf.createEntityManager()) {
    detached = em.find(PurchaseOrder.class, id);
}

// EntityManager is now closed.
int count = detached.getLines().size();
```

If the collection is uninitialized, Hibernate no longer has an open `Session` to query and throws `LazyInitializationException`.

This is not a bug in `size()`; it is the consequence of passing an object still dependent on lazy loading past the boundary where data can be loaded.

### Identifier Getters Do Not Prove an Entity Is Loaded

A `Customer` proxy already knows its identifier; calling `customer.getId()` may not initialize the proxy. Calling `getName()`, however, requires real state. Thus a mapper reading only IDs may work fine until someone later adds customer name.

## 3. Application Boundaries Must Be Clearly Defined

In layered architectures, common boundaries include:

- **Repository → service:** a repository may return entities when the service remains inside the transaction and will process or map them next.
- **Service → controller:** return DTOs or fully materialized business outputs rather than entities with uncertain lazy state.
- **Controller → HTTP response:** JSON serializers should only read in-memory fields, never decide database queries via getters.
- **Application → message queue/outbox:** payloads should be self-contained data, free of entities or proxies.
- **Synchronous request → background worker:** pass IDs/command DTOs so workers open fresh transactions if further querying is needed.
- **Application → distributed cache:** cache DTO/snapshot values, never serialize managed entity graphs.
- **Application → export/report:** each exported record should be materialized using a controlled read plan.

There is no rule saying **every internal method must return a DTO**. Inside an application service transaction, entities are natural for executing domain logic. The goal is to **keep `Session` dependencies from leaking past boundaries the caller does not control**.

### Boundaries Are Not Only HTTP

Even without a controller, passing an entity into a `CompletableFuture` or global variable for deferred execution is risky:

```java
PurchaseOrder order = repository.findById(id).orElseThrow();

executor.execute(() -> {
    // May run after the transaction has closed.
    sendEmail(order.getCustomer().getName());
});
```

Safer design:

```java
OrderMailData mail = orderService.loadMailData(id);

executor.execute(() -> {
    sendEmail(mail.customerName());
});
```

Or pass only the order ID to the worker so it queries the data inside a new transaction.

## 4. Data Model Used Throughout This Lesson

We use a simple order system.

```java
public enum OrderStatus {
    DRAFT, PAID, CANCELLED
}
```

### `Customer`

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    private String email;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}
```

### `PurchaseOrder`

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(nullable = false)
    private Instant placedAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getPlacedAt() { return placedAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

### `OrderLine`

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    private int quantity;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

These classes are minimal models for illustration. Real apps require constructors/domain methods, ID generation, constraints/migrations, and appropriate imports.

Assume `customer` is lazy to-one and `lines` is lazy to-many. These mappings set up the classic list-vs-detail trade-off: the listing view needs only the `Customer` name, while the detail view needs `OrderLine`s as well.

## 5. DTOs Should Be Designed per Use Case

A list API and a detail API **do not need to share the same DTO**.

### DTO for Listing

```java
package com.example.orders.api;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderListDto(
    Long id,
    String orderNumber,
    String customerName,
    BigDecimal totalAmount,
    OrderStatus status,
    Instant placedAt
) {}
```

This DTO contains neither the `Customer` entity nor `OrderLine`s. It carries just enough information for the listing table.

### DTO for Detail

```java
package com.example.orders.api;

import java.math.BigDecimal;
import java.util.List;

public record OrderLineDto(
    Long id,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailDto(
    Long id,
    String orderNumber,
    String customerName,
    String customerEmail,
    BigDecimal totalAmount,
    List<OrderLineDto> lines
) {
    public OrderDetailDto {
        lines = List.copyOf(lines);
    }
}
```

Here:

- `OrderDetailDto.lines` is a plain `List<OrderLineDto>`, not a Hibernate persistent collection.
- `OrderLineDto` holds scalars, not `OrderLine` entities.
- `List.copyOf` creates an unmodifiable snapshot list and rejects null elements.
- The record itself has no Persistence Context and cannot lazy-load more data.

### Why Not Declare a DTO Like This?

```java
public record BadOrderDto(
    Long id,
    Customer customer,
    List<OrderLine> lines
) {}
```

Even though the class name says "Dto", it still carries entities, proxies, and persistent collections. A JSON serializer or worker reading this DTO can still hit lazy state.

**Renaming a type to DTO is not enough; you must sever references to the persistence model.**

## 6. Approach 1: Mapping Entities to DTOs Inside a Transaction

A service can load the entity properly and construct the DTO before the method returns.

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderListDto getListItem(Long id) {
        PurchaseOrder order = repository.findById(id)
            .orElseThrow(() ->
                new EntityNotFoundException("Order not found")
            );

        return new OrderListDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getName(),
            order.getTotalAmount(),
            order.getStatus(),
            order.getPlacedAt()
        );
    }
}
```

Benefits:

- The mapper runs while the Persistence Context is open.
- The returned DTO holds no entity after leaving the service.
- Simple code, easy for single-entity lookups.

Still, there is a catch: **reading `order.getCustomer().getName()` can trigger a separate SQL query**. For a single order that may be fine; for 100 orders, the same mapper causes N+1 queries.

Thus **mapping inside a transaction eliminates out-of-boundary lazy errors, yet does not solve query efficiency on its own**.

## 7. N+1 Still Occurs Even When Mapping DTOs Inside a Transaction

Example:

```java
@Transactional(readOnly = true)
public List<OrderListDto> listPaidOrders() {
    List<PurchaseOrder> orders =
        repository.findByStatus(OrderStatus.PAID);

    return orders.stream()
        .map(order -> new OrderListDto(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getName(),
            order.getTotalAmount(),
            order.getStatus(),
            order.getPlacedAt()
        ))
        .toList();
}
```

If the root query returns 100 orders with 100 distinct customers:

```text
1 SELECT   -> 100 PurchaseOrders
100 SELECT -> 100 Customers (as mapper calls getName)
--------------------------------------------
Potentially 101 SELECTs total
```

Actual query count can be lower when customers repeat, L1/L2 caches hit, or Hibernate batch fetching is configured. Even so, the N+1 risk remains.

### Three Common Remedies

1. **Direct DTO projection:** `SELECT` only the needed columns without materializing `Order` entities.
2. **Fetch the to-one association:** use `JOIN FETCH` or `EntityGraph` to load `Customer` with `Order` before mapping.
3. **Batch fetching:** let Hibernate group proxy initializations into fewer queries when suitable for mapping and workload.

Choose based on returned fields, result size, and pagination needs.

## 8. Approach 2: JPQL Constructor Projection

When a screen only needs a handful of columns, querying straight into a DTO is concise and often efficient.

```java
@PersistenceContext
private EntityManager em;

@Transactional(readOnly = true)
public List<OrderListDto> listPaidOrders(int limit) {
    return em.createQuery(
        """
        select new com.example.orders.api.OrderListDto(
            o.id,
            o.orderNumber,
            c.name,
            o.totalAmount,
            o.status,
            o.placedAt
        )
        from PurchaseOrder o
        join o.customer c
        where o.status = :status
        order by o.placedAt desc, o.id desc
        """,
        OrderListDto.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(limit)
    .getResultList();
}
```

Key points:

- `select new ...` invokes the DTO/record constructor.
- `o.customer` is joined to read `c.name` as a scalar.
- The query does not return managed `PurchaseOrder` instances.
- DTOs are instantiated during query execution with values already populated.
- After the service returns, serializers read DTOs with no `Session` needed.

### Does This Query Still Trigger Lazy Loading?

HQL uses a `JOIN`, yet **never lazy-loads `Customer` entities** per order getter. The database returns the requested columns and Hibernate constructs DTOs from the result set. Because no managed entity graph is returned, no `Customer` proxy lives in the DTO.

### Ensure Constructor Types Match

For the record:

```java
OrderListDto(
    Long id,
    String orderNumber,
    String customerName,
    BigDecimal totalAmount,
    OrderStatus status,
    Instant placedAt
)
```

argument order and types must match the `SELECT` expressions. Changing `id` to `Integer` when the entity ID is `Long` causes Hibernate to fail when parsing or instantiating the DTO.

### Fully Qualified DTO Name

In standard JPQL, constructor expressions require the fully qualified class name. Hibernate may offer alternate projection forms depending on version, yet using the fully qualified name in `select new` keeps queries explicit and portable across providers.

## 9. Projection Is Not the Same as Fetch Join

The two queries below serve different purposes.

**Fetch entities with associations:**

```hql
select o
from PurchaseOrder o
join fetch o.customer
where o.status = :status
```

**Select columns to build DTOs:**

```hql
select new com.example.orders.api.OrderListDto(
    o.id, o.orderNumber, c.name,
    o.totalAmount, o.status, o.placedAt
)
from PurchaseOrder o
join o.customer c
where o.status = :status
```

In the first query, Hibernate materializes `Order` and `Customer` entities per the fetch plan; they can be managed. In the second, the ORM only needs scalar values to construct DTOs.

**Never add `join fetch` to a constructor projection just to "avoid N+1".** Fetch joins belong to an owning entity returned in the result set; when the owner is not selected for materialization, fetch joins are inappropriate and may be rejected by Hibernate.

A regular `JOIN` suffices to project `c.name` into the DTO.

## 10. Approach 3: Criteria API Constructor Projection

When filters are built dynamically, the Criteria API supports typed DTO construction.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderListDto> cq =
    cb.createQuery(OrderListDto.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(
    cb.construct(
        OrderListDto.class,
        order.get("id"),
        order.get("orderNumber"),
        customer.get("name"),
        order.get("totalAmount"),
        order.get("status"),
        order.get("placedAt")
    )
);

cq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);

cq.orderBy(
    cb.desc(order.get("placedAt")),
    cb.desc(order.get("id"))
);

List<OrderListDto> result =
    em.createQuery(cq)
      .setMaxResults(20)
      .getResultList();
```

Advantages:

- Convenient when `WHERE`/`ORDER BY` assemble dynamic conditions.
- Produces an explicitly typed DTO.
- Can pair with the Static Metamodel (`PurchaseOrder_`) to reduce string property names.
- Avoids creating managed entities solely to read scalars.

Downside: more verbose than JPQL for static queries. Never pick Criteria assuming it automatically runs faster; generated SQL and execution plans dictate performance.

## 11. Spring Data JPA Class-Based Projections

Spring Data JPA supports repository methods using JPQL constructor projections.

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select new com.example.orders.api.OrderListDto(
                o.id, o.orderNumber, c.name,
                o.totalAmount, o.status, o.placedAt
            )
            from PurchaseOrder o
            join o.customer c
            where o.status = :status
            order by o.placedAt desc, o.id desc
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.status = :status
            """
    )
    Page<OrderListDto> findListPageByStatus(
        @Param("status") OrderStatus status,
        Pageable pageable
    );
}
```

Calling it:

```java
Pageable pageable = PageRequest.of(0, 20);

Page<OrderListDto> page =
    repository.findListPageByStatus(
        OrderStatus.PAID,
        pageable
    );
```

Here:

- The data query returns `OrderListDto`.
- `countQuery` counts orders matching the same `status` filter.
- `Pageable` limits the result count.
- Ordering is deterministic thanks to `ORDER BY` in the query.
- The controller returns `Page` or a pagination response DTO per API contract.

For user-selected sorting, whitelist valid sort keys and design queries accordingly; never inject raw field names from requests.

### Keep the Count Query in the Same Scope

If the data query filters by `customer.tenantId`, date range, status, or visibility rules, the count query must enforce the exact same scope. Otherwise `totalElements` will be wrong and may leak another tenant's data volume.

## 12. Spring Data JPA Interface Projections

Spring Data also supports interface-based projections.

```java
public interface OrderHeaderView {
    Long getId();
    String getOrderNumber();
    BigDecimal getTotalAmount();
}
```

A repository can return:

```java
List<OrderHeaderView> findByStatus(OrderStatus status);
```

Spring Data generates a projection proxy exposing the selected properties per framework mechanics.

### Why Do Interface Projections Require Caution?

- The projection is a framework proxy, not necessarily an immutable value object like a record.
- Nested projections/associations can trigger extra joins or materialize more data than expected depending on query and mapping.
- Open projections using SpEL can prevent clean column-selection optimization.
- Never assume every interface projection always fetches only the exact declared columns in every scenario.

For DTOs defining stable API boundaries, record/class constructor projections are usually easier to control. Interface projections remain handy for simple queries, provided you inspect generated SQL when nesting associations.

### Never Smuggle Entities Inside Interface DTOs

For example, a projection exposing:

```java
Customer getCustomer();
```

allows a `Customer` entity/proxy to leak out to the result layer. If the API only needs the name, expose `customerName` or a scalar DTO instead of returning an entity.

## 13. Detail Pages: Nested DTOs Needing To-Many Data

Flat single-row projections fit list views nicely. A detail page, however, often needs:

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "customerName": "An Phát",
  "customerEmail": "contact@example.test",
  "totalAmount": 200.00,
  "lines": [
    {"id": 1, "sku": "A-01", "quantity": 2, "unitPrice": 50.00},
    {"id": 2, "sku": "B-02", "quantity": 1, "unitPrice": 100.00}
  ]
}
```

This is an object DTO holding a nested child list, not one flat SQL row. Two main options exist:

1. Load a single root entity with a fetch plan covering required relations, then map to DTO inside the transaction.
2. Query scalars for the header and scalars separately for lines, then assemble the DTO by ID.

Both can be completely sound. Do not force a whole nested graph into a single JPQL constructor expression if it makes the query awkward or multiplies rows unnecessarily.

## 14. Detail Page: Fetch Join Then Map Inside Transaction

For a single `Order`, `JOIN FETCH` works well:

```java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(Long orderId) {
    PurchaseOrder order = em.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .getSingleResult();

    List<OrderLineDto> lineDtos = order.getLines()
        .stream()
        .map(line -> new OrderLineDto(
            line.getId(),
            line.getSku(),
            line.getQuantity(),
            line.getUnitPrice()
        ))
        .toList();

    return new OrderDetailDto(
        order.getId(),
        order.getOrderNumber(),
        order.getCustomer().getName(),
        order.getCustomer().getEmail(),
        order.getTotalAmount(),
        lineDtos
    );
}
```

Key notes:

- `join fetch o.customer` loads the `Customer` needed by the DTO.
- `left join fetch o.lines` loads lines; `LEFT` avoids excluding orders without lines.
- The mapper runs inside the transaction once required data is loaded.
- Returned DTOs hold no entities or persistent collections.
- `distinct` states single-root intent; Hibernate 6 also deduplicates root entities on fetch joins, though the underlying SQL still produces multiple rows for the collection.

This fits **a single order**, not paginating a list of orders with many lines.

### Avoid Fetching Multiple Collections Arbitrarily

If `Order` has both `lines` and `payments`, fetch-joining multiple collections simultaneously creates a Cartesian product and inflates transferred rows. For multiple bag collections, Hibernate can also throw `MultipleBagFetchException`. Choose split loading, batch/subselect fetching, or per-association DTO queries.

## 15. Detail Page: Two Scalar Queries Then Assemble DTO

If you prefer not loading an entity graph at all, query the header and lines separately.

First, define a header DTO:

```java
public record OrderHeaderDto(
    Long id,
    String orderNumber,
    String customerName,
    String customerEmail,
    BigDecimal totalAmount
) {}
```

Header query:

```java
OrderHeaderDto header = em.createQuery(
    """
    select new com.example.orders.api.OrderHeaderDto(
        o.id, o.orderNumber, c.name, c.email, o.totalAmount
    )
    from PurchaseOrder o
    join o.customer c
    where o.id = :id
    """,
    OrderHeaderDto.class
)
.setParameter("id", orderId)
.getSingleResult();
```

Lines query:

```java
List<OrderLineDto> lines = em.createQuery(
    """
    select new com.example.orders.api.OrderLineDto(
        l.id, l.sku, l.quantity, l.unitPrice
    )
    from OrderLine l
    where l.order.id = :id
    order by l.id asc
    """,
    OrderLineDto.class
)
.setParameter("id", orderId)
.getResultList();
```

Assemble:

```java
return new OrderDetailDto(
    header.id(),
    header.orderNumber(),
    header.customerName(),
    header.customerEmail(),
    header.totalAmount(),
    lines
);
```

Advantages:

- Does not materialize managed `PurchaseOrder` or `OrderLine` instances.
- Zero Hibernate proxies or collections leave the service.
- Predictable SQL: typically one header query and one lines query.
- Lines can be paginated or bounded independently if huge.

Disadvantages:

- Two queries instead of one.
- If data mutates between the two queries, results may reflect two snapshots depending on transaction isolation.
- Ordering, filters, and access control must be applied consistently on both queries.

When strong consistency is needed, configure appropriate transaction isolation or snapshot mechanisms; `@Transactional(readOnly=true)` does not guarantee identical snapshots across every DBMS.

## 16. Do Not Create DTOs by Blindly Calling `BeanUtils.copyProperties`

A tempting shortcut:

```java
BeanUtils.copyProperties(entity, dto);
```

Problems that can arise:

- Reflection may invoke more getters than intended.
- Getters on lazy associations may initialize proxies.
- DTO and entity structures differ, leading to incomplete or wrong copies.
- Sensitive fields may be copied accidentally if names match.
- Nested associations are not converted cleanly into DTOs.
- Adding a new field to an entity can unexpectedly alter API output.

When using a mapping library such as MapStruct, specify mapped fields explicitly and inspect the generated code:

```java
@Mapper(componentModel = "spring")
public interface OrderMapper {

    @Mapping(
        target = "customerName",
        source = "customer.name"
    )
    OrderListDto toListDto(PurchaseOrder order);
}
```

MapStruct generates code calling `getCustomer().getName()`. It cuts boilerplate, yet **does not solve lazy loading or N+1 on its own**.

**MapStruct is a mapping tool, not a fetch plan.**

## 17. OSIV: Why Entity-Returning APIs Can "Appear to Work" Yet Still Be Dangerous

Open Session in View (OSIV) keeps the `EntityManager`/`Session` open across most of an HTTP request.

With OSIV enabled:

```text
HTTP request
  -> Controller
     -> Service transaction starts
     -> Repository returns entity
     -> Service transaction ends
  -> JSON serializer invokes getter
     -> Hibernate still has an open Session
     -> Lazy SELECT fires during serialization
  -> Response
```

This explains why some apps never hit `LazyInitializationException` even while returning entities. Yet SQL triggered during serialization can:

- Run outside the original service transaction.
- Cause N+1 queries unmeasured in repository/service layers.
- Depend heavily on JSON structure and Jackson annotations.
- Extend how long Persistence Contexts and connections are held.
- Fail mid-response rendering when DB/network issues strike.

In Spring Boot web apps using JPA, you can configure:

```properties
spring.jpa.open-in-view=false
```

This makes boundaries visible while building APIs, though **it does not automatically fix services still returning lazy entities**. You still must switch to DTOs and load required data before serialization.

We do not claim OSIV is wrong in every application type; certain server-rendered view architectures use it intentionally. Still, for APIs needing predictable latency and query counts, not relying on OSIV yields a cleaner architecture.

## 18. `@JsonIgnore` and Jackson Hibernate Modules Do Not Replace DTOs

Some apps try fixing lazy serialization with annotations:

```java
@JsonIgnore
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

This stops Jackson from serializing `lines`, yet:

- The API loses `lines` even for endpoints that genuinely need them.
- Persistence entities become tangled with JSON presentation rules.
- Other associations can still lazy-load.
- Field-level permissions and API versioning remain unaddressed.
- `toString`, mappers, validators, or other callers can still hit lazy state.

Jackson Hibernate integration modules help handle proxies/lazy associations per configuration, yet they do not turn an entity graph into an explicit API contract or eliminate N+1 generally.

**DTOs define data boundaries; serializer annotations merely tweak object formatting.**

## 19. `Hibernate.initialize(...)`: Usable, Not a Universal Solution

A service can call:

```java
Hibernate.initialize(order.getLines());
```

while the `Session` is open, then map to DTO.

However:

- It initializes only the specified collection.
- If each line has a lazy `Product`, calling `line.getProduct().getName()` still fires SQL.
- Calling `initialize` in a loop across many orders causes N+1.
- The API is Hibernate-specific.
- Unnecessary when fetch joins or projections already cover the data.

Example:

```java
for (PurchaseOrder order : orders) {
    Hibernate.initialize(order.getLines());
}
```

can fire one `SELECT` per order's lines. Batch fetching, subselect fetching, or ID-set queries are usually far more efficient.

Identify exactly what data the DTO needs and design a fetch plan instead of initializing every association "just to be safe".

## 20. `EntityGraph` Helps Mappers Load Required Associations

A repository can request the associations needed for DTO mapping:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    Optional<PurchaseOrder> findWithCustomerById(Long id);
}
```

A query with `EntityGraph` can load `Customer` alongside `Order` using a provider-chosen fetch plan. The mapper then reads `customer.name` typically without extra queries.

For a detail page:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findDetail(@Param("id") Long id);
```

Keep in mind:

- `EntityGraph` requests fetching associations; it does not guarantee a single SQL `JOIN`.
- Fetching a collection graph can multiply rows.
- Never combine collection-fetching graphs carelessly with `Pageable`.
- A graph does not cover unrequested associations if a mapper later touches them.
- `EntityGraph` helps when returning entities to map; constructor projections can skip entity graphs altogether.

## 21. Paginating Entities vs. Paginating DTOs

A list of 100,000 orders should never be loaded completely and sliced in Java:

```java
List<PurchaseOrder> all = repository.findAll();

return all.stream()
    .skip(offset)
    .limit(pageSize)
    .map(this::toDto)
    .toList();
```

This approach:

- Loads far too many entities.
- Wastes memory and Persistence Context space.
- Can fire bursts of lazy `SELECT`s inside the mapper.
- Paginates only after paying DB and JVM costs.
- Lacks stable ordering and snapshot control.

Paginate **in the database** using `Pageable` or `setFirstResult`/`setMaxResults`:

```java
Pageable pageRequest =
    PageRequest.of(0, 20);

Page<OrderListDto> page =
    repository.findListPageByStatus(
        OrderStatus.PAID,
        pageRequest
    );
```

Constructor projections return each paged row already shaped as a scalar DTO rather than an entity waiting for a serializer to trigger associations.

## 22. `Page<T>`, `Slice<T>`, and `List<T>`

In Spring Data, paginated return types serve distinct needs.

| Type | Key information | May need count query? | Best fit |
| --- | --- | --- | --- |
| `Page<Dto>` | Page content, `totalElements`, `totalPages` | Usually yes | UIs displaying total page counts |
| `Slice<Dto>` | Content and whether a next page exists | Usually skips total count | Infinite scroll / load more |
| `List<Dto>` with `Pageable` | Bounded list of results | No automatic total metadata | APIs needing only items |
| Keyset / window | Slices anchored by last key | Count not required | Large datasets, sequential progression |

`Page` may optimize away counts in certain scenarios/frameworks, so never assume every paged query runs exactly one SQL statement.

### Why Do Count Queries Need Care?

Page data:

```sql
select ...
from purchase_orders ...
where status = ?
order by placed_at desc, id desc
offset ? rows fetch next ? rows only;
```

Count query:

```sql
select count(*)
from purchase_orders
where status = ?;
```

The two queries return different shapes of information. Queries with complex `JOIN`s, `DISTINCT`, or grouping need a dedicated count query.

### Never Return `Page<PurchaseOrder>` Directly from a Controller Just for Convenience

`Page` only wraps `content`; if `content` holds lazy entities, JSON serialization can still fire SQL or fail post-transaction. Return `Page<OrderListDto>` or a pagination response DTO.

## 23. Anti-Pattern: Collection Fetch Join with Pagination

HQL example:

```hql
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.placedAt desc
```

Followed by:

```java
query.setFirstResult(0);
query.setMaxResults(20);
```

Problem: the to-many relationship turns each `Order` into multiple SQL rows.

Suppose:

- Order 1 has 10 lines.
- Order 2 has 1 line.
- Order 3 has 5 lines.

Limiting to 20 SQL rows does not equate to fetching 20 complete `Order`s. The provider may paginate in memory or emit warnings/exceptions depending on Hibernate version and configuration.

### Hibernate May Paginate in Memory

When collection fetch joins and pagination combine, Hibernate may apply limits in Java after loading far more data than expected. That imposes heavy overhead even when the API returns the expected number of orders.

Hibernate provides a fail-fast setting instead of silently paginating in memory:

```properties
spring.jpa.properties.hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This helps catch risky queries in dev and integration tests (check property name and behavior for your Hibernate version). Never use collection fetch join + `Pageable` as a default list-API pattern.

### To-One Fetch Joins Differ

`join fetch o.customer` is a to-one association. It does not multiply root rows like a to-many join, so it can work well for root entity pages when filtering and sorting are right. Still, direct DTO projections save entity materialization when only a few scalars are needed.

## 24. List Page Strategy: Select Only Displayed Columns

For list views, the cleanest choice is **not fetching `lines` at all**.

```hql
select new com.example.orders.api.OrderListDto(
    o.id,
    o.orderNumber,
    c.name,
    o.totalAmount,
    o.status,
    o.placedAt
)
from PurchaseOrder o
join o.customer c
where o.status = :status
order by o.placedAt desc, o.id desc
```

With 20 DTOs on a page, the application never initializes `lines`.

If the UI needs line counts, consider:

- An aggregate query `count(line.id)` with proper `GROUP BY`.
- Maintaining a consistent counter column if justified by business needs.
- A batch query over the page's order IDs to fetch line counts.
- Never looping `order.getLines().size()` over every order without checking lazy behavior.

### Aggregate Count and Pagination

Example HQL returning a card DTO with line count:

```hql
select new com.example.orders.api.OrderCardDto(
    o.id,
    o.orderNumber,
    c.name,
    count(l.id)
)
from PurchaseOrder o
join o.customer c
left join o.lines l
where o.status = :status
group by o.id, o.orderNumber, c.name
order by o.placedAt desc, o.id desc
```

You may need `o.placedAt` in `GROUP BY` for portability if `ORDER BY` uses a scalar outside the group key. With `GROUP BY`/pagination, the count query must count **the `Order` groups**, not total `OrderLine`s. Watch generated SQL because joins and grouping add cost.

When a list query grows too complex, two scalar queries (list IDs + aggregate counts) are often easier to control.

## 25. Two-Step Strategy When a Page Must Include Collections

If an API genuinely must return orders and their lines for **one page**, use **two-phase fetching**.

### Step 1 — Fetch Page Order IDs

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.placedAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

This paginates **Order IDs**, not SQL rows multiplied by collections.

### Step 2 — Fetch Orders and Associations for Those IDs

```java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> fetched = em.createQuery(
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

Do not put `setFirstResult`/`setMaxResults` on the second query since it fetches a collection.

### Step 3 — Restore the Paginated ID Order

`IN :ids` does not guarantee results arrive in the order of `ids`.

```java
Map<Long, PurchaseOrder> byId =
    fetched.stream().collect(
        Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity(),
            (left, right) -> left
        )
    );

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

### Step 4 — Map to DTOs **Inside the Transaction**

```java
List<OrderDetailDto> result = ordered.stream()
    .map(this::toDetailDto)
    .toList();
```

`toDetailDto` is an application mapper reading only the fetched associations. Never let the `ordered` entities escape into the controller.

### Limitations of Two-Phase Fetching

- Runs at least two queries, and the second SQL query can still return many rows if one order has many lines.
- When `ids` is empty, skip `IN ()` which is invalid SQL.
- Some databases cap parameter counts in `IN`; keep page sizes bounded.
- With multiple collections, limit fetch joins to avoid Cartesian products.
- Data can mutate between the ID query and fetch query; transaction isolation/snapshots govern consistency.
- Apply tenant/security scoping on both queries when needed rather than relying on IDs alone.
- If only scalar DTOs are needed, querying DTOs directly is simpler.

**Two-phase fetching is an intentional technique for pagination + collections, not a mandatory template for every API.**

## 26. Batch Fetching and Subselect Fetching

Another way to curb N+1 during entity mapping is having Hibernate batch-load lazy associations.

Hibernate supports `@BatchSize` or global default batch fetch size:

```java
@BatchSize(size = 32)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

When a mapper accesses `lines` across multiple orders in the same `Session`, Hibernate groups IDs and loads multiple collections in fewer `SELECT`s.

Subselect fetching on collections can also load collections for a queried group of parents via one subselect, depending on mapping and Hibernate version.

### Not a Guarantee of Fast Queries in Every Case

- Batch size does not mean one SQL query for all associations.
- Datasets may have multiple nested lazy levels.
- Paged queries and parent scoping affect subselect behavior.
- A gigantic collection still consumes heavy memory when initialized.
- Always measure query counts, latency, and row counts against real data.

If an API only needs a few scalars, DTO projection remains a strong starting point.

## 27. DTO Mapping Must Happen While Data Is Available

Clean division of responsibilities:

```mermaid
sequenceDiagram
    participant C as Controller
    participant S as Service
    participant R as Repository
    participant H as Hibernate
    participant DB as Database
    C->>S: getOrderDetail(id)
    Note over S: Start read transaction
    S->>R: findDetail(id)
    R->>H: Query with fetch plan
    H->>DB: Required SELECTs
    DB-->>H: Data
    H-->>S: Loaded entities
    S->>S: Map to OrderDetailDto
    Note over S: End transaction
    S-->>C: Self-contained OrderDetailDto
    C->>C: Serialize DTO, no Hibernate calls
```

Never push lazy association initialization into controllers. The right boundary is the service/application query use case or a well-defined query adapter.

### Never Pass an Entity into a DTO Constructor and Map Lazily Later

Wrong:

```java
public class DeferredOrderDto {
    private final PurchaseOrder order;

    public String getCustomerName() {
        return order.getCustomer().getName();
    }
}
```

Despite being named DTO, the getter reads the entity and can trigger lazy loading when a serializer calls it.

Right:

```java
public record OrderHeaderDto(
    Long id,
    String customerName
) {}
```

`customerName` is extracted and stored as a `String` before leaving the transaction.

## 28. Controllers Return DTOs, Never Dictate Queries

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderDetailDto detail(@PathVariable Long id) {
        return service.getDetail(id);
    }
}
```

The controller:

- Accepts requests and validates inputs.
- Calls the application service.
- Returns DTOs.
- Never calls `Hibernate.initialize`.
- Never opens a `Session` just for JSON rendering.
- Never accesses lazy entity properties after the service returns.

For lists:

```java
@GetMapping
public Page<OrderListDto> list(
        @RequestParam OrderStatus status,
        Pageable pageable) {

    return service.listPage(status, pageable);
}
```

The service must return `Page<OrderListDto>` using an appropriate query plan. Cap `pageSize` and whitelist sort fields at the API boundary.

## 29. DTOs Do Not Enforce Access Control Automatically

Projections shape data, yet never verify whether a user is allowed to view it.

Example:

```hql
select new com.example.orders.api.OrderListDto(
    o.id, o.orderNumber, c.name,
    o.totalAmount, o.status, o.placedAt
)
from PurchaseOrder o
join o.customer c
where o.tenantId = :tenantId
  and o.status = :status
```

`o.tenantId` is an illustrative property for shared-schema multi-tenancy; the simplified model above did not declare this field.

Key rules:

- Obtain `tenantId` from a trusted security context rather than trusting client-supplied IDs.
- Count queries, ID queries, and Phase 2 fetch queries must share the exact tenant scope.
- If an account may only see orders for specific customers, enforce business authorization predicates.
- Omit emails or sensitive fields from list DTOs when the UI does not need them.
- Detail DTOs may expose more fields than list DTOs, scoped by the requester's permissions.
- Scalar/aggregate queries must still enforce authorization.

**DTOs prevent accidental over-serialization of entity fields, yet authorization must still be enforced in queries and services.**

## 30. Keep Sensitive Data Out of API Contracts

Entities may contain:

- Password hashes or tokens.
- Payment details.
- Internal staff notes.
- Customer PII.
- Moderation flags or internal metadata.
- Staff-only fields.

Returning entities directly means adding a getter to an entity can silently widen JSON responses. With DTOs, exposed fields are chosen deliberately.

Example:

```java
public record PublicCustomerDto(
    Long id,
    String displayName
) {}
```

Exclude `email` from public DTOs if the endpoint does not need it. Avoid "copy all matching fields" mappers when security requires an allow-list.

## 31. When DTOs Hold Collections, Create True Snapshots

Suppose a mapper constructs:

```java
public record BadDetailDto(
    Long id,
    List<OrderLine> lines
) {}
```

It still holds `OrderLine` entities. Even `List.copyOf(order.getLines())` copies only collection element references, leaving each element as an entity/proxy.

Better:

```java
List<OrderLineDto> lineDtos =
    order.getLines()
         .stream()
         .map(line -> new OrderLineDto(
             line.getId(),
             line.getSku(),
             line.getQuantity(),
             line.getUnitPrice()
         ))
         .toList();
```

Each DTO element holds only scalars. If a field has a mutable type like `Date` or `byte[]`, defensively copy it or use an immutable type. A `record` only makes reference fields `final`; it does not make mutable objects held inside immutable.

### Is `List.copyOf` Sufficient?

`List.copyOf` creates a collection-level unmodifiable list without deep-copying mutable elements. Here elements are records holding `Long`, `String`, `int`, and `BigDecimal`, which are safe as value data.

## 32. Lazy Access Inside DTOs Can Reappear in Subtle Ways

Some codebases add computed getters to DTOs:

```java
public String getTotalFormatted() {
    return format(order.getTotalAmount());
}
```

If the DTO still retains the `order` entity, invoking the getter during serialization touches persistence state. A clean DTO stores precomputed values:

```java
public record OrderAmountDto(
    BigDecimal totalAmount,
    String formattedAmount
) {}
```

During mapping, format per locale/currency policy and store the formatted string if required by the API contract.

### Do Not Defer Mapping via Lazy Streams

Java `Stream`s are lazy until a terminal operation runs. If a service returns a `Stream<Dto>` backed by an entity/result stream:

```java
public Stream<OrderListDto> badStream() {
    return repository.streamOrders()
        .map(this::toDto);
}
```

and the caller iterates after the `Session` closes, mapping fails. Database-backed `Stream`/cursor pipelines also require strict resource closing.

For standard paged APIs, materialize `List<Dto>` or `Page<Dto>` inside the transaction. For large streaming exports, design a callback/consumer owning explicit transaction and cursor lifecycles; never pass raw entity streams freely across boundaries.

## 33. Async, Events, and Message Queues: Send Only Materialized Data

A flawed event:

```java
public record OrderCreatedEvent(
    PurchaseOrder order
) {}
```

If a listener executes post-commit or on another thread, `event.order().getCustomer().getName()` can try lazy-loading outside the `Session`.

Better options:

```java
public record OrderCreatedEvent(
    Long orderId,
    String orderNumber,
    Long customerId
) {}
```

or:

```java
public record OrderCreatedMessage(
    Long orderId,
    String orderNumber,
    String customerName
) {}
```

Depending on the use case:

- If workers need fresh state, send the ID so they query inside their own transaction.
- If workers need a snapshot as of event creation time, send the required scalar snapshot fields.
- If publishing post-commit is required, use outbox or transactional event semantics.
- Never put `Session`, `EntityManager`, Hibernate proxies, or managed entities onto a queue.

Message DTOs also need schema/versioning and idempotency policies when processed asynchronously.

## 34. Serialization Must Never Be a Hidden Query Layer

A fully materialized response DTO can be serialized without database access:

```java
OrderDetailDto detail =
    orderQueryService.getDetail(orderId);

String json = objectMapper.writeValueAsString(detail);
```

During `writeValueAsString`, the serializer reads only DTO scalars and lists.

A practical verification test is calling the service to retrieve the DTO, closing the transaction/Persistence Context, and then serializing the DTO. If serialization still fires SQL or throws `LazyInitializationException`, the DTO still contains an entity, proxy, or deferred getter.

### Beware Custom Serializers

A custom Jackson serializer might call a repository or run a query to compute a field. That violates "no querying during serialization". Move that lookup into the application query/mapping step prior to serialization, or document the special design explicitly if unavoidable.

## 35. Query Count: Proving DTOs Actually Eliminate N+1

Compare both approaches on a 20-`Order` page:

**Approach A — Entity + lazy mapper:**

```text
SELECT 20 PurchaseOrders: 1 query
SELECT Customer per Order: up to 20 queries
Total: up to 21 SELECTs
```

**Approach B — JPQL constructor projection:**

```text
SELECT Order + Customer name: usually 1 query
Total: usually 1 SELECT for page data
(+ potentially 1 COUNT if returning Page)
```

Actual query counts depend on caches, fetch strategies, providers, and count queries. Measure instead of guessing from diagrams.

### Hibernate SQL Logging

With Hibernate 6/Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind `TRACE` logging can expose sensitive values. Enable only in controlled environments, mask sensitive fields, and disable after diagnosis.

### Hibernate Statistics

When enabled:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

you can inspect `Statistics.getPrepareStatementCount()` or other `SessionFactory`-level counters. Remember these metrics are shared across concurrent requests; never reset global statistics in production to measure one concurrent request.

### JDBC Proxy / APM

A DataSource proxy or APM correlates SQL executions per request and spots N+1 patterns. Distinguish carefully between:

- JDBC execution counts.
- Prepared statement counts.
- Rows returned by the database.
- DB execution time.
- Entity/DTO materialization time.
- Response serialization time.

A DTO projection reduces ORM overhead yet can still be slow if SQL joins/sorts lack indexes.

## 36. Testing After the EntityManager Closes

A useful integration test:

```java
@Test
void dtoCanBeSerializedAfterTransactionEnds()
        throws Exception {

    OrderDetailDto dto =
        orderQueryService.getDetail(existingOrderId);

    // Service transaction has already ended prior to serialization.
    String json = objectMapper.writeValueAsString(dto);

    assertTrue(json.contains("orderNumber"));
}
```

The test invokes the real Spring service bean rather than an internal self-call on the same object that would bypass the `@Transactional` proxy.

### Use a Fresh EntityManager So L1 Cache Doesn't Mask Bugs

If a test seeds data and queries inside the same Persistence Context, associations are already initialized in memory, hiding lazy-loading and N+1 issues.

Better workflow:

1. Seed data and commit.
2. Close or clear the seeding Persistence Context.
3. Call the service via its Spring proxy in a new transaction.
4. Obtain the DTO.
5. Serialize the DTO outside the transaction.
6. Assert SQL counts under controlled cache conditions.

The point is not to force entities to fail post-transaction; it is proving the **DTO is session-independent** even on cold caches.

## 37. Testing Query Count Policies

Functional performance tests can verify:

- A 20-order page does not emit 1 + 20 SQL statements.
- List DTO projections do not touch `OrderLine` when the list view omits lines.
- Detail endpoints stay within bounded query counts.
- `Page` count queries include all required filters.
- Zero SQL runs during JSON serialization.
- Queries do not paginate collection fetch joins in memory.

Avoid brittle exact-SQL-string assertions when valid Hibernate upgrades or dialects might alter formatting. Assert query counts or SQL shapes only to protect deliberate architectural invariants from regression.

Seed enough distinct `Customer` and `Order` records in a fresh Persistence Context so caches do not hide N+1; control L2/query caches during tests when relevant.

## 38. Never "Fix" `LazyInitializationException` with Blanket EAGER Fetching

A common knee-jerk reaction:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;

@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

This may silence external lazy errors in some paths, yet brings severe downsides:

- Loads unneeded data on list views.
- Generates large `JOIN`s or extra queries.
- Still fails to prevent N+1 across all queries.
- Triggers Cartesian multiplication across multiple collections.
- Ties performance to default entity mappings instead of use cases.
- Complicates pagination.

Sustainable solutions are DTO/projections and explicit per-endpoint fetch plans.

### When Can EAGER Make Sense?

A tiny, always-needed association with clear domain justification might be fetched eagerly. Still measure and understand semantics; never switch to `EAGER` purely to patch over a controller boundary flaw.

## 39. Why Is `@Transactional(readOnly = true)` Not Enough?

This annotation:

```java
@Transactional(readOnly = true)
public PurchaseOrder getOrder(Long id) {
    return repository.findById(id).orElseThrow();
}
```

does not turn an entity into a DTO or automatically initialize associations.

Once the method returns:

- The entity becomes detached if the context closes.
- Uninitialized lazy collections remain uninitialized wrappers.
- Callers must never treat `readOnly=true` as a license to invoke arbitrary getters outside the transaction.
- If OSIV is enabled, callers may still trigger queries shifted into another layer.

`readOnly=true` is a transaction-level hint/optimization (depending on Spring/Hibernate integration), not a fetch graph or materialized result.

Better:

```java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(Long id) {
    PurchaseOrder order = repository.findDetail(id)
        .orElseThrow();

    return toDetailDto(order);
}
```

And ensure `findDetail` has a fetch plan loading every association the mapper reads.

## 40. Watch Out for `@Transactional` Self-Invocation

Under standard Spring proxy configuration:

```java
public OrderDetailDto outer(Long id) {
    return this.loadDto(id);
}

@Transactional(readOnly = true)
public OrderDetailDto loadDto(Long id) {
    // ...
}
```

`this.loadDto(...)` bypasses the proxy, so the transaction annotation is not applied as expected.

Consequence: the mapper can execute outside a transaction or under an unintended context.

Place transaction boundaries on service beans invoked through proper proxies or use explicit transaction management. Never assume putting `@Transactional` on a helper method guarantees lazy loading works along every call path.

## 41. List and Detail Mappings Need Explicit NULL Policies

Some associations are optional:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
private Customer customer;
```

When `customer` can be null, `join o.customer c` (inner join) drops orders without a `Customer`. If the list view must retain them, use `left join` and allow `customerName` to be null in the DTO:

```hql
select new com.example.orders.api.OrderListDto(
    o.id,
    o.orderNumber,
    c.name,
    o.totalAmount,
    o.status,
    o.placedAt
)
from PurchaseOrder o
left join o.customer c
```

If the API contract calls for a fallback label:

```hql
coalesce(c.name, 'Unknown')
```

is fine only when it reflects an intentional business policy. Never replace missing data with a fake value that users might mistake for real data.

### How Should Empty Collections Be Represented?

In `OrderDetailDto`, prefer returning:

```json
{"lines": []}
```

when an order has no lines, rather than a proxy or `null` when the API guarantees the list always exists. DTO constructors can normalize with `List.of()`/`List.copyOf()`. Distinguish "no lines exist" from "not authorized to view lines" if line-level permissions apply.

## 42. Pagination and Ordering Stability

A paged query lacking an explicit `ORDER BY` returns rows in database-chosen order.

Define a total order for pages:

```hql
order by o.placedAt desc, o.id desc
```

Multiple orders can share `placedAt`. Unique `id` acts as a tie-breaker, stabilizing order within a snapshot.

When data mutates between paged requests, offset pagination can still duplicate or drop rows as positions shift. For large datasets with sequential "load more" flows, consider keyset pagination over `(placedAt, id)`.

Example next-page logic when sorting descending:

```hql
where o.status = :status
  and (
       o.placedAt < :lastPlacedAt
       or (
           o.placedAt = :lastPlacedAt
           and o.id < :lastId
       )
  )
order by o.placedAt desc, o.id desc
```

In `WHERE`, this illustrates only the next-page predicate for descending order on that key pair. Handle nulls, sort directions, authorization, and filters carefully as requirements grow.

DTO lists remain an ideal fit for keyset pagination; no entity graph is needed.

## 43. Projections for Aggregate Reports

An endpoint summarizing order counts by status does not need entities:

```java
public record OrderStatusSummary(
    OrderStatus status,
    Long count,
    BigDecimal totalAmount
) {}
```

```java
List<OrderStatusSummary> rows = em.createQuery(
    """
    select new com.example.orders.api.OrderStatusSummary(
        o.status,
        count(o),
        sum(o.totalAmount)
    )
    from PurchaseOrder o
    group by o.status
    order by o.status
    """,
    OrderStatusSummary.class
).getResultList();
```

Benefits:

- The database computes aggregates.
- Zero `Order` entities materialized.
- Output consists of self-contained records.
- No lazy associations for serializers to touch.
- No need to hold transactions open just to format entity lists.

Note that `SUM` over an empty input returns null; with `GROUP BY`, missing groups do not automatically emit rows with count 0. Handle that in the API if the UI expects every enum status shown with count 0.

## 44. Projections Are Not Always Better for Complex Business Logic

Direct DTO projections excel when reading scalars and SQL-friendly calculations.

However, when building a DTO involves complex domain rules:

- Computing display status from multiple events.
- Checking per-row view permissions.
- Aggregating several collections with distinct cardinalities.
- Relying on domain methods enforcing invariants.
- Invoking additional services or domain policies.

It may be cleaner to:

1. Load entities and associations via an intentional fetch plan.
2. Execute domain logic **inside the transaction**.
3. Map results into DTOs.
4. Return DTOs across the boundary.

Do not cram every business rule into gigantic `CASE` expressions and joins solely to avoid entities. The goal is clear semantics and controlled SQL, not banning entities everywhere.

## 45. Never Merge Response DTOs Back into Entities for Writes

Response DTOs often omit fields, associations, and versions.

Wrong:

```java
PurchaseOrder entity =
    convertResponseDtoToEntity(requestDto);

em.merge(entity);
```

Converting a partial DTO into an entity and calling `merge` can overwrite omitted fields, wipe associations, or break optimistic locking.

For commands/updates:

1. Validate the request DTO independently.
2. Load the managed entity by ID inside a write transaction.
3. Verify access permissions.
4. Invoke domain methods updating permitted fields.
5. Let Hibernate dirty checking and `@Version` handle persistence per mapping.
6. Return a fresh response DTO if needed.

**Response DTOs are output data; command DTOs are input data.** Never treat them as full entity snapshots ready for blind merging.

## 46. Caching DTOs Differs from Caching Hibernate Entities

Materialized DTOs can be cached by keys such as `orderId` or paginated criteria, provided you:

- Include tenant, permissions, filters, sort, and page cursor in the cache key.
- Define TTL/eviction policies matching data freshness needs.
- Avoid caching sensitive fields beyond required scope.
- Maintain serialization format/version compatibility.
- Never cache a DTO containing proxies or entities.
- Define acceptable staleness tolerances.

Hibernate L2 caching stores ORM entity/collection state; application-tier DTO caching is a separate strategy. Never assume a cached read-only DTO stays automatically synchronized after DB edits.

## 47. Mapping Enums, Dates, and Money in DTOs

### Enums

Entities store `OrderStatus`; DTOs may expose the enum or an API code string per contract. If the API needs wire stability across refactors, map enums to explicit codes/strings rather than letting Java enum renames break clients.

### Timestamps

Entities store `Instant placedAt`; DTOs can expose `Instant` or ISO-8601 strings via the serializer. When formatting local times, distinguish **stored UTC timestamps** from **user display timezones** to avoid ambiguous conversions.

### Money

Keep `BigDecimal` for monetary fields needing decimal accuracy, paired with currency when multi-currency data exists. Never convert money to `double` in DTOs when exact precision is required.

### Identifiers

Never treat numeric `Long` IDs as authorization. APIs can expose IDs while still verifying user access rights on every detail or download request.

## 48. Architecture Choices and Trade-Offs

| Scenario | Often suitable approach | Notes |
| --- | --- | --- |
| List needing 4–8 fields | JPQL/Criteria constructor projection | Avoids materializing entity graphs |
| Paged list | `Page<Dto>` with matching count query | Counting adds SQL work |
| Infinite scroll | `Slice<Dto>` or keyset | Avoids total page count overhead |
| Single `Order` detail + lines | Fetch join/`EntityGraph` then map DTO | Never paginate a collection fetch join |
| Detail with multiple collections | Separate scalar or batch queries | Avoids Cartesian multiplication |
| Business logic tied to entities | Load entities in transaction then map | Needs a fetch plan and N+1 checks |
| Async messaging | Event snapshot DTO or ID | Never send entities/proxies |
| Large exports | DTO projection + streaming/chunking | Manage cursor and transaction bounds |
| API caching | Self-contained DTO with invalidation policy | Include tenant/security in cache key |
| Aggregate reports | Scalar DTO via `GROUP BY`/`SUM`/`COUNT` | Watch nulls and result types |
| Dynamic search filters | Criteria DTO projection | Whitelist sorts and enforce access control |

No single pattern wins everywhere. The common rule is **data crossing boundaries must be complete and independent of lazy state**.

## 49. Review Checklist for Hibernate-Backed APIs

Before shipping an endpoint:

1. Does the endpoint return entities or DTOs? If entities, are lazy boundaries intentionally managed?
2. Does the DTO contain JPA entities, Hibernate proxies, or persistent collections at any nesting depth?
3. Which getters does the mapper call? Does the fetch plan load them before the transaction ends?
4. Does mapping run inside a real transaction, unaffected by `@Transactional` self-invocation?
5. Is there any N+1 across a page of N root entities?
6. Does a list view really need full collections, or just scalars/counts?
7. If fetching collections, is pagination applied directly on `JOIN FETCH`?
8. Does the page count query share all tenant, status, and permission filters?
9. Does `ORDER BY` include a unique tie-breaker for stable pagination?
10. Are page size and offset/cursor validated and bounded?
11. Does the DTO expose any unnecessary sensitive fields?
12. Are nested lists mapped to scalar DTOs rather than copied entity references?
13. Does the DTO handle null/empty collections explicitly per API contract?
14. Do serializers, `toString`, or custom getters call repositories or lazy entities?
15. Do tests serialize DTOs post-transaction and measure SQL counts?
16. For async/messages, are payloads session-independent with idempotency policies?
17. For caches, do keys include tenant/authorization scope and sensible TTLs?
18. Have actual SQL logs/APM metrics been checked against representative data volumes?

These checks prevent unexpected lazy failures and keep paginated APIs predictable.

## 50. Common Mistakes

### Mistake 1: Controller Returns Entities Directly

```java
@GetMapping("/{id}")
public PurchaseOrder get(@PathVariable Long id) {
    return service.find(id);
}
```

Serializers can hit lazy getters or leak unintended fields.

**Fix:** have the service return a materialized `OrderDetailDto`.

### Mistake 2: DTO Holds an Entity

```java
record OrderDto(Long id, Customer customer) {}
```

Does not truly decouple from the persistence model.

**Fix:** store `customerId`, `customerName`, or a scalar `CustomerDto`.

### Mistake 3: Calling Lazy Getters per Root in a Mapper

Mapper runs N times, triggering N+1.

**Fix:** constructor projection, to-one fetch join, `EntityGraph`, or batch fetching per use case.

### Mistake 4: Mapper Runs After Transaction Ends

Uninitialized proxies/collections cannot load.

**Fix:** map DTOs inside the transaction or query projections directly.

### Mistake 5: Adding `@Transactional(readOnly=true)` and Still Returning Entities

Read-only neither fetches associations nor turns entities into DTOs.

**Fix:** define a fetch plan and map before the boundary.

### Mistake 6: Turning On OSIV to Hide `LazyInitializationException`

Shifts SQL into serialization and masks N+1.

**Fix:** avoid relying on `Session` in the web layer; return DTOs.

### Mistake 7: Switching All Associations to EAGER

Loads excess data and causes heavy SQL/Cartesian products.

**Fix:** keep `LAZY` mappings and define endpoint-specific fetch plans.

### Mistake 8: Using `BeanUtils.copyProperties` Without Field Limits

Can invoke lazy getters and leak sensitive fields.

**Fix:** explicit mappers or projections, inspecting generated mapper code.

### Mistake 9: `List.copyOf(order.getLines())` Thinking Entities Are Gone

The new list still contains `OrderLine` entities.

**Fix:** map each element into an `OrderLineDto`.

### Mistake 10: DTO Keeps a Private Entity Field Behind Computed Getters

Serializers calling getters still touch the entity.

**Fix:** store precomputed scalar values.

### Mistake 11: Returning a Stream with Lazy Mapping Out of a Service

Terminal operations may run after the `Session` closes.

**Fix:** materialize `List`/`Page` in the transaction or manage stream lifecycles explicitly.

### Mistake 12: Returning `Page<Entity>` Instead of `Page<Dto>`

`Page` wrappers do not block lazy serialization.

**Fix:** project to DTOs or map `Page` content inside the transaction.

### Mistake 13: Paginating a Collection Fetch Join with `setMaxResults`

Rows multiply by children; Hibernate may paginate in memory.

**Fix:** DTO list queries or two-phase ID-first fetching.

### Mistake 14: Phase 2 Fetch Query Fails to Restore Page ID Order

`IN (:ids)` does not preserve order.

**Fix:** reorder using Phase 1's ID list.

### Mistake 15: Count Query Lacks Data Query Filters

Wrong `totalElements` and potential cross-scope data leakage.

**Fix:** apply identical tenant, status, date, and permission predicates.

### Mistake 16: Missing Stable `ORDER BY`

Page results can duplicate or skip within a single snapshot due to non-deterministic order.

**Fix:** append a unique key such as ID to `ORDER BY`.

### Mistake 17: DTO Projection Selecting a To-Many Entity Collection Directly

Not a simple scalar constructor projection; still risks lazy collections.

**Fix:** load child sets with separate queries/fetches and assemble DTOs.

### Mistake 18: Assuming Mapping Libraries Solve N+1 Automatically

Mappers only copy objects; they do not plan fetches.

**Fix:** measure SQL and design queries deliberately.

### Mistake 19: Nested Interface Projections Without Checking SQL

Can join or materialize unexpected data.

**Fix:** inspect generated queries; consider scalar constructor DTOs.

### Mistake 20: Attaching Too Many Associations to List-Page EntityGraphs

To-many graphs multiply rows and break clean pagination.

**Fix:** graph to-one relations when needed; load collections separately.

### Mistake 21: List Queries Calling `lines.size()` per Root

Initializes full collections or triggers N+1.

**Fix:** aggregate counts or batch count queries.

### Mistake 22: Exposing Emails/Sensitive Fields Because the Entity Has Them

Projections should follow a strict allow-list per use case.

**Fix:** separate public and internal DTOs and enforce authorization.

### Mistake 23: Sending Entities Over Events/Async

Workers run post-commit with detached lazy proxies.

**Fix:** send scalar event DTOs or IDs for workers to re-query.

### Mistake 24: Reusing Response DTOs to `merge` Back into Entities

Can overwrite omitted fields or associations.

**Fix:** use dedicated command DTOs and domain updates on managed entities.

### Mistake 25: Testing with Warm Persistence Context Fixtures

Pre-loaded associations hide N+1 and `LazyInitializationException`.

**Fix:** seed and commit, switch to a fresh context, and control caches.

### Mistake 26: Assuming DTO Projections Are Always a Single Fast SQL Query

Count queries, heavy joins/sorts, or missing indexes can still bottleneck.

**Fix:** inspect SQL, row counts, query plans, and workload metrics.

## 51. Guided Practice

### Exercise 1 — Replacing Entity Responses with DTOs

Convert:

```java
public PurchaseOrder get(Long id);
```

into:

```java
public OrderDetailDto getDetail(Long id);
```

Design an entity-free DTO and perform mapping inside the transaction.

### Exercise 2 — Avoiding Customer N+1 on Lists

Build `Page<OrderListDto>` via JPQL constructor projection selecting `c.name` through a `JOIN` instead of calling `order.getCustomer().getName()` after fetching a `Page` of entities.

### Exercise 3 — Testing JSON Serialization Post-Transaction

Call the service to obtain a DTO, then serialize it with `ObjectMapper` in a separate step and confirm no `Session` is required.

### Exercise 4 — Detail Page with Lines

Compare:

- Fetch-joining one `Order` with `Customer` and `lines`, then mapping.
- Two scalar queries (header + lines), then assembling the DTO.

Measure query counts and SQL row counts.

### Exercise 5 — Enabling Fail-Fast Pagination Over Collection Fetches

Configure Hibernate to fail when combining collection fetch joins with pagination. Write a test intentionally running the bad query to observe why two phases are needed.

### Exercise 6 — Two-Phase ID Pagination

Paginate `Order` IDs, fetch associations for those IDs, reorder, and map DTOs inside the transaction. Test with orders having 0 lines and 20 lines.

### Exercise 7 — Tenant-Scoped Count Queries

Add `tenantId` to `PurchaseOrder`; verify both data and count queries filter by tenant and status.

### Exercise 8 — Replacing `Page<Dto>` with `Slice<Dto>`

For an infinite-scroll screen needing no `totalPages`, switch to `Slice` to avoid count queries and compare SQL.

### Exercise 9 — Mapping Nested Lists

Try `List.copyOf(order.getLines())` and analyze why entities remain inside. Fix with `map(line -> new OrderLineDto(...))`.

### Exercise 10 — Session-Independent Events

Replace `OrderCreatedEvent(PurchaseOrder order)` with a record carrying IDs or scalar snapshots. Verify a listener on another thread triggers no lazy loading.

### Exercise 11 — Criteria DTO Queries

Use `cb.construct(OrderListDto.class, ...)` with status and time filters. Keep `ORDER BY placedAt desc, id desc`.

### Exercise 12 — Access Control Checks

Simulate two tenants each owning orders. Verify one tenant cannot fetch detail by another tenant's ID, even via direct DTO queries.

### Exercise 13 — Measuring Query Count Before and After

Across 50 orders and 50 distinct customers, compare entity+mapper against JPQL constructor projection in a fresh context.

### Exercise 14 — Optional Lines in Responses

Avoid adding `lines` to every list DTO. Design a detail endpoint or controlled `include=lines` option with explicit fetch plans and size limits.

### Exercise 15 — Aggregate DTOs

Write an `OrderStatusSummary` query returning status, count, and `totalAmount`. Handle missing groups and `SUM` `NULL` per API contract.

## 52. Self-Check Questions

**1. Why shouldn't entities be the default API response?**

Entities carry persistence lifecycles, lazy proxies/collections, dirty-checking behavior, mapping coupling, and internal fields unsuitable for API contracts.

**2. Can a DTO hold a `Customer` entity and still avoid lazy loading?**

Not reliably. A DTO holding an entity can still retain proxies and lazy getters.

**3. When should entity → DTO mapping run?**

Inside an active transaction/Persistence Context once needed data is loaded; or use a direct projection without an entity mapper.

**4. Does mapping inside a transaction fix N+1 automatically?**

No. Mappers calling lazy getters across entities still issue extra `SELECT`s.

**5. What is the advantage of JPQL `select new ...`?**

The database returns only the needed columns and Hibernate instantiates DTOs/records directly without returning managed entity graphs.

**6. Should `join fetch` be used in constructor projections solely to read `customerName`?**

Normally no. A regular `JOIN` suffices to select scalars; fetch joins belong to materialized entity owners.

**7. Does `EntityGraph` guarantee a single SQL statement?**

No. Providers may choose joins or multiple queries depending on mappings and fetch plans.

**8. Why can `Page<Entity>` still cause lazy errors?**

`Page` merely wraps entities; serializers can still invoke lazy getters on content elements.

**9. What extra query can `Page<Dto>` run?**

A count query to compute `totalElements`/`totalPages`, depending on framework and data.

**10. When does `Slice<Dto>` make sense?**

When the UI only needs to know whether a next page exists, without total element or page counts.

**11. Why are collection fetch joins dangerous with pagination?**

To-many joins multiply SQL rows; row limits do not match complete root entity limits, so providers may paginate in memory.

**12. How does two-phase fetching work?**

Fetch a page of root IDs first, fetch associations for those IDs without pagination in the second query, reorder by IDs, and map DTOs.

**13. Why must you reorder after `where id in :ids`?**

SQL does not guarantee result order matches elements inside `IN`.

**14. Does `List.copyOf(List<OrderLine>)` produce a fully independent DTO?**

No. The new list still holds `OrderLine` entities. Map every element to `OrderLineDto`.

**15. Does OSIV prevent N+1?**

No. It permits lazy `SELECT`s during serialization, even hiding N+1s.

**16. Does `@JsonIgnore` replace DTOs?**

Not completely. It adjusts JSON for one field without separating the persistence model from the API contract.

**17. Does `Hibernate.initialize(lines)` load nested associations inside each line?**

Not necessarily. Nested associations may remain lazy.

**18. Why don't Java records guarantee deep immutability?**

Record fields are `final` references, yet mutable objects/lists/arrays referenced inside can still mutate; copy them when needed.

**19. Do DTO projections replace authorization?**

No. Queries must still filter by tenant/permissions and select only permitted fields.

**20. Why not send entities over async events?**

Workers can run post-transaction when entities/proxies are detached and lazy loading fails.

**21. Why isn't `@Transactional(readOnly=true)` enough to prevent `LazyInitializationException`?**

It neither fetches associations nor turns entities into DTOs; callers can still hit uninitialized state past the boundary.

**22. Why should list DTOs and detail DTOs differ?**

Lists need compact data across many roots; details need deeper relations for one root. Sharing one DTO over-fetches and breaks pagination.

**23. Once a query returns DTOs, does JSON serialization need an open `EntityManager`?**

No, provided the DTO truly holds self-contained materialized values and serializers do not query the database themselves.

**24. Why must count queries enforce the same tenant/status filters as data queries?**

So `totalElements` is accurate and never leaks counts of out-of-scope data.

**25. Are DTO projections always faster than entities in every scenario?**

No. SQL projections can still be slow due to joins, sorts, or missing indexes. Entity mapping can make sense for complex domain logic; measure your workload.

**26. What is the single best verification test for a DTO boundary?**

After the service/transaction ends, the caller can consume and serialize the DTO **without firing SQL and without needing a `Session`**.

## 53. Core Takeaways

- **Never pass entities, proxies, or persistent collections across boundaries where callers do not control the `Session`.**
- **True DTOs are self-contained values** holding scalars, nested DTOs, and plain Java collections—never "hidden" entities.
- **Map entities → DTOs inside transactions**, or use JPQL/Criteria/Spring Data projections to build DTOs directly from SQL results.
- **In-transaction mapping avoids post-boundary lazy errors, yet does not cure N+1 on its own.**
- **Tailor fetch plans to use cases:** prefer scalar DTOs for lists; fetch needed associations then map for details.
- **Regular `JOIN`s suffice for scalar constructor projections; omit entity fetch joins when not materializing owners.**
- **Avoid mixing collection fetch joins with pagination by default.** Use two-phase IDs, DTO queries, or separate child queries.
- **`Page` and `Slice` serve different goals.** `Page` may add a count query; counts must enforce identical filters and permissions.
- **JSON serializers must never act as a database query layer.** OSIV hides symptoms rather than fixing architecture.
- **Mappers, `BeanUtils`, and Jackson annotations do not replace fetch planning** or guarantee access control.
- **For async flows, events, queues, and caches**, send scalar snapshot DTOs or identifiers so workers load inside their own transactions.
- **Test with fresh Persistence Contexts**, serialize post-transaction, and assert SQL counts so caches do not mask bugs.
- **Enforce tenant/authorization checks in queries and services**, even when returning DTOs.
- **Response DTOs are not entities for reverse merging:** handle writes via command DTOs and managed entities in write transactions.
- **Measure query plans and row counts** rather than assuming DTO projections are automatically optimal.

A reliable Hibernate API never lets data "complete itself" via accidental SQL triggered when controllers, serializers, or background workers invoke getters. Define the required payload, load and map it within a controlled unit of work, and **pass complete DTOs across application boundaries**. This design prevents lazy initialization failures, curbs N+1 queries, keeps pagination accurate, and keeps data contracts clear, safe, and testable.
