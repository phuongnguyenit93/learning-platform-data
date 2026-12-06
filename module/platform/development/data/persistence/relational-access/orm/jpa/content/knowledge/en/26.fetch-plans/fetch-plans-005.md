# Accessing Unloaded Data After the Context Ends in JPA

In the Java Persistence API (JPA), an entity can contain relationships that were not loaded immediately from the database. When an application reads `PurchaseOrder`, JPA may retrieve only the columns of the order table, while `OrderLine`, `Customer`, or other links are loaded only when code actually accesses them. This mechanism is commonly called **lazy loading**.

Lazy loading is useful because it avoids loading a massive object graph for every query. However, it comes with a condition: **unloaded data typically requires an active persistence context/session to be retrieved from the database**.

A typical error:

~~~java
PurchaseOrder order = orderService.findOrder(orderId);

// When the controller/serializer is already outside the persistence context:
int count = order.getLines().size();
~~~

If `lines` has not been initialized and the entity is already detached, Hibernate commonly throws:

~~~text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection of role ...
could not initialize proxy - no Session
~~~

This is not a bug in `size()` or `List` in general. The code is asking the ORM to load more data **after the entity management mechanism has ended or can no longer load further**.

This lesson focuses on identifying the root cause, distinguishing transactions and persistence contexts, determining which parts of the data are already loaded, and then designing appropriate fetch plans via `JOIN FETCH`, entity graphs, DTO projections, transaction boundaries, and other query strategies. The goal is to fix the **cause of accessing unloaded data**, not merely hide the exception.

## 1. Real-world problem: an API returning order details

Suppose an e-commerce system has the relationships:

~~~text
Customer 1 -------- N PurchaseOrder
                           |
                           | 1
                           |
                           N OrderLine
                           |
                           | N
                           |
                           1 Product
~~~

The **order list** screen needs only order code, status, creation time, and total amount. The **order detail** screen also needs customer name and order lines.

The two screens have different data needs:

| Use case | Needs to read | Not necessarily needed |
|---|---|---|
| Order list | ID, order code, status, total amount | All `lines` and `product` details |
| Order details | Order info, customer name, order lines | Associations not displayed |
| Total revenue report | Total amounts, grouped by date | Entity object graphs |
| Status update task | ID, version, status, and related business data | Any collection if unused |

If the entire order graph is always loaded, the application easily slows down, uses excessive RAM, and generates large JOINs. If all relationships are kept lazy and entities are returned directly outward, data may still be unloaded when accessed by controllers/serializers.

**The problem to solve is identifying the exact dataset for each use case and loading it before ending the query management scope.**

## 2. What is a persistence context?

A persistence context is the set of entity instances currently managed by an `EntityManager` along with associated synchronization state. While an entity remains **managed**:

- JPA can track its changes for flushing.
- The identity map ensures a given identity maps to the same managed instance in the context.
- The provider can perform lazy-loading operations when an association is unloaded and runtime conditions allow.
- Other queries can interact with the managed objects.

You can visualize it as:

~~~text
             EntityManager
                   |
                   v
           Persistence Context
                   |
           +-------+-------+
           |               |
           v               v
     Order #101        Customer #8
     (managed)         (managed/proxy)
           |
           v
       lines: LAZY
       (unloaded)
           |
           | When accessed in an appropriate context
           v
       SELECT order_line ...
~~~

When the context closes, is cleared, or the entity is detached, the entity becomes **detached**. Already-loaded values can still be read from the Java object, yet unloaded associations generally no longer have a valid mechanism to query further on their own.

### 2.1. Persistence context differs from a database connection

A persistence context is not simply a JDBC connection. It has an identity map, snapshots, managed entities, and lifecycle rules. A connection may be acquired/returned to a pool at different times depending on the provider and transaction manager.

Therefore, "as long as there is a connection, lazy loading will run" does not express the principle accurately. The core question is: **is the entity still attached to a persistence context/session capable of performing the load?**

### 2.2. Persistence context differs from a transaction

Two related but distinct concepts:

- A **transaction** defines atomicity, commit/rollback, and isolation/locking rules for DB operations.
- A **persistence context** defines the scope of managed entities, identity map, and loaded/unloaded state.
- In a typical transaction-scoped model, the context ends when the transaction ends as managed by the container/framework.
- An application-managed `EntityManager` can remain open across multiple transactions; an extended persistence context also outlives a single transaction.
- Spring Open EntityManager in View can keep the EntityManager open through response rendering, even though the service transaction has finished.

Hence, do not assert **"once committed, every lazy access definitely fails"** or **"while in a transaction, every lazy access always succeeds."** Inspect the actual EntityManager/session scope and configuration.

## 3. Managed, detached, and loaded data

A JPA entity typically goes through these states:

~~~text
new/transient
       |
       | persist()
       v
    managed
       |
       +-- flush / query / lazy loading
       |
       +-- detach(entity), clear(), close()
       |                         |
       v                         v
    detached  <-------------  context ends
       |
       | merge()
       v
managed copy (instance returned by merge)
~~~

In most cases:

- Managed objects can access lazy associations when the provider/session allows.
- Detached objects **are still Java objects**; already-loaded basic fields remain readable.
- Collections fully initialized before detaching can generally continue to be used for the data they hold.
- **Uninitialized** collections or proxies can fail when code tries to read their contents after detaching.
- One loaded association does not mean **every deeply nested association inside it** is loaded.

Example:

~~~text
PurchaseOrder #101        loaded
  ├─ id                    loaded
  ├─ orderNumber           loaded
  ├─ status                loaded
  ├─ customer              unloaded
  └─ lines                 loaded
       ├─ Line #1          loaded
       │    └─ product     unloaded
       └─ Line #2          loaded
            └─ product     unloaded
~~~

After the context ends, code can iterate the two loaded Lines yet still fail when accessing `line.getProduct().getName()`. What must be checked is **all attributes the use case will read**, not just the first collection.

## 4. LAZY and EAGER in the JPA specification

JPA defines `FetchType.LAZY` and `FetchType.EAGER`:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

General meaning:

- **LAZY**: asks the provider to defer loading the attribute until needed; for certain mapping kinds, LAZY is a hint and execution capability depends on the provider.
- **EAGER**: requires the attribute to be loaded per fetch-strategy semantics; the provider may choose a JOIN, secondary SELECT, or suitable execution approach.
- EAGER does not mean strictly a single SQL statement.
- LAZY does not guarantee every query skips loading that attribute: fetch joins, entity graphs, or the provider can still fetch it.

### 4.1. Easily forgotten default fetch types

| Mapping | JPA default fetch |
|---|---|
| `@OneToMany` | LAZY |
| `@ManyToMany` | LAZY |
| `@ElementCollection` | LAZY |
| `@ManyToOne` | EAGER |
| `@OneToOne` | EAGER |
| `@Basic` | EAGER |

If code omits `fetch = FetchType.LAZY` on a `@ManyToOne`, the JPA default is EAGER. In projects with many to-one relationships, default EAGER can make queries load more data than expected.

### 4.2. LAZY on to-one has implementation limits

Some providers use proxies, bytecode enhancement, or other mechanisms to support lazy loading of to-one/basic attributes. With certain one-to-one mappings or field-access patterns, deferred loading may require specific configuration.

Do not take a `@OneToOne(fetch = LAZY)` mapping and conclude it is **guaranteed unloaded** on every provider. Observe SQL and loaded state on your actual stack.

### 4.3. Fetch strategy is not access control

EAGER/LAZY affects the data loading plan, not authorization. A sensitive attribute already loaded into an entity still must be protected when mapping to response DTOs/JSON.

## 5. Illustrative entities

To understand the issue concretely, suppose the application uses three entities: `Customer`, `PurchaseOrder`, and `OrderLine`.

### 5.1. Customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

### 5.2. PurchaseOrder

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
~~~

### 5.3. OrderLine

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Long getId() {
        return id;
    }

    public String getProductSku() {
        return productSku;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
~~~

Conceptual schema:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    version BIGINT NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customer(id)
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    product_sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL
);
~~~

This is an illustrative model, not a complete migration with ID generation configuration and all constraints.

## 6. Reproducing the error: closed EntityManager

A resource-local JPA example:

~~~java
EntityManager em = emf.createEntityManager();

PurchaseOrder order;

try {
    order = em.find(PurchaseOrder.class, orderId);
} finally {
    em.close();
}

// The entity is no longer managed by the old EntityManager.
System.out.println(order.getOrderNumber());

// May throw an error with providers using lazy collections:
System.out.println(order.getLines().size());
~~~

Difference between the two calls:

- `getOrderNumber()` typically reads only an already-loaded basic field.
- `getLines().size()` can require the ORM to query the `order_line` table if the collection is not yet loaded.

There is no session/persistence context capable of querying at the second point; Hibernate commonly throws `LazyInitializationException`.

### 6.1. Does the error only occur when the attribute is unloaded?

Regarding the underlying cause, yes: if the collection was fully initialized before closing the context, that data can usually still be read after detaching.

~~~java
EntityManager em = emf.createEntityManager();
PurchaseOrder order;

try {
    order = em.find(PurchaseOrder.class, orderId);

    // While the context is still active, force iterating/reading the collection.
    order.getLines().size();
} finally {
    em.close();
}

// Iterating an already-initialized collection can succeed.
for (OrderLine line : order.getLines()) {
    System.out.println(line.getProductSku());
}
~~~

However, this is merely a **mechanism illustration**, not a recommendation to call `size()` to force loading in every service. `size()` can have provider/collection-specific optimizations; to ensure a clear fetch plan, prefer queries/graphs/DTOs designed for the use case.

### 6.2. Deeply nested fields can still be unloaded

If each OrderLine has a LAZY `product` relationship, loading `lines` does not necessarily load `product`. The condition for safety after detaching is that **all data that will actually be used is already available**, not just the parent collection.

## 7. Hibernate LazyInitializationException and the JPA standard

`org.hibernate.LazyInitializationException` is a **Hibernate-specific** exception. JPA specifies persistence context and fetch semantics, yet does not require every provider to throw the exact same exception class in every unloaded detached-access scenario.

Example Hibernate log:

~~~text
org.hibernate.LazyInitializationException:
could not initialize proxy [Customer#42] - no Session
~~~

or:

~~~text
failed to lazily initialize a collection of role:
com.example.shop.domain.PurchaseOrder.lines
could not initialize proxy - no Session
~~~

Interpretation:

- There is an uninitialized proxy or collection wrapper.
- Code is attempting to read data inside it.
- The required Hibernate Session is no longer attached to the object or has closed.

### 7.1. Do not confuse with `EntityNotFoundException`

`EntityNotFoundException` can occur when a proxy points to an entity that does not exist in the DB when loading is required. That is a **missing referenced identity** or data consistency issue, distinct from a closed context/session.

### 7.2. Do not confuse with `NullPointerException`

If `order.getCustomer() == null` because an optional association has no value, calling `getDisplayName()` causes a `NullPointerException`. If `customer` is a proxy without a session to initialize it, Hibernate can throw `LazyInitializationException`. These are two different errors in data and mechanism.

### 7.3. Do not look for `LazyInitializationException` in non-Hibernate apps

Projects using EclipseLink or another provider may have different exceptions/behaviors. Diagnosis should focus on **unloaded attributes, entity state, and context lifecycle**, not merely searching for one specific exception name.

## 8. Error timeline in a layered architecture

A common code pattern:

~~~text
HTTP Request
    |
    v
Controller
    |
    v
Service @Transactional
    |
    +-- repository.findById(id)
    |      |
    |      +-- SELECT purchase_order ...
    |      +-- lines remain LAZY
    |
    +-- return PurchaseOrder
    |
    v
Service transaction ends
    |
    +-- Transaction-scoped context may close
    |
    v
Controller returns entity
    |
    v
JSON Serializer
    |
    +-- calls getOrderNumber()  -> loaded
    +-- calls getLines()        -> needs lazy load
    |
    v
LazyInitializationException
~~~

The failure point is usually **not inside the repository query**. The error explodes later in the controller, mapper, or serializer when code touches an unloaded attribute.

### 8.1. Example service returning an entity directly

~~~java
@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder findOrder(Long id) {
        return repository.findById(id)
            .orElseThrow();
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public PurchaseOrder details(@PathVariable Long id) {
        return service.findOrder(id);
    }
}
~~~

The JSON serialization framework may access `getLines()` **after the service transaction has already completed**. Unless the persistence context is kept open by another mechanism, this sets up a lazy initialization failure.

### 8.2. Why does the API sometimes fail and sometimes succeed?

Several possibilities:

- The relationship was initialized by an earlier query in the same context.
- A different HTTP request had a different fetch plan.
- Open EntityManager in View is enabled in one environment and disabled in another.
- Tests wrap serialization inside a transaction while production does not.
- The provider uses different caching/enhancement.
- The serializer reads a different association branch depending on JSON views.

Inconsistent symptoms **do not make the problem disappear**. Clear data boundaries must be designed per use case.

## 9. Does transaction end always mean context end?

Not completely.

### 9.1. Transaction-scoped context

In many Spring/Jakarta EE applications, the persistence context is bound to the transaction or operation scope. When the transaction ends, entities are typically no longer managed by an EntityManager capable of lazy loading outside the data layer.

This is the common situation where a DTO mapper running after a service transaction fails.

### 9.2. Application-managed EntityManager

An `EntityManager` created directly by the application:

~~~java
EntityManager em = emf.createEntityManager();
~~~

can remain open after a committed transaction. In certain configurations, reads/lazy loading may continue while the EM is open, per provider rules and transaction requirements. Therefore, `commit()` alone cannot be used to conclude all LAZY accesses fail.

However, keeping an EM open arbitrarily so other code can hit the DB at will makes data lifecycles hard to control.

### 9.3. Extended persistence context

In some Jakarta EE models, an extended persistence context can span multiple transactions. That is a specialized architectural choice, not a default trick for REST APIs to avoid `LazyInitializationException`.

### 9.4. Open EntityManager in View

Spring has a mechanism that keeps the EntityManager open through the view/response processing phase. When enabled, a JSON serializer can sometimes access LAZY fields even after the service transaction has finished.

Yet "no more exceptions" **does not prove the fetch plan is right**: the serializer may issue new SELECTs outside the service transaction, causing N+1 or extending resource retention times.

## 10. Preferred fix: return a completed DTO from inside the service

For REST APIs, a clean solution is **not letting the web layer traverse an entity graph**. The service/query layer returns a DTO describing the exact data the API needs.

DTOs:

~~~java
package com.example.shop.api;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderLineView(
    Long id,
    String productSku,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailsView(
    Long id,
    String orderNumber,
    Instant createdAt,
    BigDecimal totalAmount,
    String customerName,
    List<OrderLineView> lines
) {}
~~~

### 10.1. Mapping to DTO inside the transaction

~~~java
@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public OrderDetailsView getDetails(Long orderId) {

        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException(
                "Order not found: " + orderId
            );
        }

        String customerName =
            order.getCustomer().getDisplayName();

        List<OrderLineView> lineViews =
            order.getLines().stream()
                .map(line -> new OrderLineView(
                    line.getId(),
                    line.getProductSku(),
                    line.getQuantity(),
                    line.getUnitPrice()
                ))
                .toList();

        return new OrderDetailsView(
            order.getId(),
            order.getOrderNumber(),
            order.getCreatedAt(),
            order.getTotalAmount(),
            customerName,
            lineViews
        );
    }
}
~~~

In this example, accessing `customer` and `lines` occurs **inside the transactional service scope**, before returning the DTO. The DTO holds plain Java data, with no Hibernate proxies or lazy collections needing the database during serialization.

### 10.2. Controller receives only the DTO

~~~java
@GetMapping("/{id}")
public OrderDetailsView details(@PathVariable Long id) {
    return orderQueryService.getDetails(id);
}
~~~

The serializer never needs to call `getLines()` on a detached entity. The response structure also does not accidentally expand when a developer adds a new association to the entity.

### 10.3. DTOs do not automatically guarantee efficient queries

The mapper code above may execute:

- One SELECT for Order.
- One SELECT for Customer when accessing `getCustomer()`.
- One SELECT for Lines when accessing `getLines()`.

For **one order**, that cost may be acceptable. For a list of hundreds of orders, similar mapping can cause N+1. Therefore, combine **DTO boundaries** with **appropriate fetch plans/queries**.

### 10.4. DTOs protect API contracts

Not returning entities directly helps:

- Avoid accidentally serializing sensitive fields.
- Avoid `Order -> Lines -> Order` reference cycles.
- Keep JSON structure independent of lazy/eager annotations.
- Version APIs without altering entity mappings.
- Keep managed/detached objects out of a layer meant only for presentation data.

**This is usually the preferred choice for APIs**, though not every application must use the exact same DTO shape for every use case.

## 11. Selecting a fetch plan with JPQL JOIN FETCH

If a use case knows upfront it will need `customer` and `lines` of an Order, declare it directly in JPQL.

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    JOIN FETCH o.customer
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
    """,
    PurchaseOrder.class
);

PurchaseOrder order = query
    .setParameter("id", orderId)
    .getSingleResult();
~~~

Meaning:

- `JOIN FETCH o.customer` requests loading Customer in the entity query.
- `LEFT JOIN FETCH o.lines` requests loading the Lines collection, even if the Order has no lines.
- `DISTINCT` expresses unique root Order results in JPQL semantics, avoiding duplicate parent entities at the entity layer when joining to-many. Exact SQL and deduplication mechanics are handled by the provider.
- The query filters by **one Order ID**, avoiding pagination issues over a large root set.

Once the query completes, if the requested associations are initialized, the DTO mapper can access them without triggering extra lazy queries for those two associations.

### 11.1. JOIN FETCH is not a regular SELECT JOIN

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.quantity > 0
~~~

This JOIN is used to filter data; it **does not mean the `o.lines` collection is marked fetched**.

Whereas:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.lines
~~~

is a request to load the association.

### 11.2. FETCH JOIN is not automatically optimal for every screen

When an Order has 500 Lines, the SQL join can return 500 rows to materialize one parent. Fetching multiple collections together can multiply rows dramatically.

There is no rule saying "whenever `LazyInitializationException` occurs, add `JOIN FETCH` to all associations."

### 11.3. Nested associations still need separate attention

If `OrderLine` has a LAZY `product` relationship, writing:

~~~jpql
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
~~~

does not necessarily load each `line.product`. Only request fetching the associations actually needed, potentially via an additional separate query or appropriate graph/subgraph.

## 12. Entity graph: fetch plan independent of JPQL structure

JPA supports `EntityGraph` to request specific associations to be fetched without necessarily writing `JOIN FETCH` into every JPQL statement.

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
graph.addAttributeNodes("lines");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Or use on a query:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.loadgraph", graph);

PurchaseOrder order = query.getSingleResult();
~~~

### 12.1. Distinguishing fetchgraph and loadgraph

| Hint | Core meaning |
|---|---|
| `jakarta.persistence.fetchgraph` | Requests fetching attributes in the graph; unlisted attributes follow fetch-graph semantics within provider limits |
| `jakarta.persistence.loadgraph` | Requests fetching attributes in the graph; unlisted attributes follow the mapping's default fetch strategy |

The provider may fetch more than the minimum and does not promise every graph becomes **a single SQL JOIN**.

### 12.2. Named entity graph

If the same fetch plan is reused:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.details",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("lines")
    }
)
@Entity
public class PurchaseOrder {
    // ...
}
~~~

Then:

~~~java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.details");

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.fetchgraph", graph);
~~~

The annotation declaration in the example shows only the relevant portion; the class still needs `@Id` and full mappings.

### 12.3. When is an entity graph appropriate?

- Same JPQL query, yet multiple screens need different fetch plans.
- Associations needed for a DTO that you want declared outside the query string.
- Need a reusable named fetch plan.
- Project uses Spring Data and `@EntityGraph` on repository methods.

Entity graphs do not automatically solve projection, to-many pagination, or authorization. Choose associations intentionally.

## 13. Spring Data JPA: @EntityGraph for a method

If using Spring Data:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(
        attributePaths = {"customer", "lines"}
    )
    @Query("""
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :id
        """)
    Optional<PurchaseOrder> findDetailsById(
        @Param("id") Long id
    );
}
~~~

Corresponding imports:

~~~java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
~~~

When the service calls this method inside an appropriate transaction, the requested associations are loaded per the provider's plan.

### 13.1. Repository entity graphs do not make controllers transaction-safe

If the repository fetches `customer` and `lines`, yet the controller accesses another unloaded association, failures can still occur after the context ends.

**Fetch plans must follow the use case**, not merely add a graph to silence one specific error while ignoring the rest of the object graph.

### 13.2. Do not assume a graph always solves N+1

Entity graphs can change SQL counts, yet how the provider executes depends on mapping/dialect/cache. Always inspect SQL logs or statistics on real data.

## 14. DTO projection directly in JPQL

If a list screen needs only some scalar fields, you can skip loading entities and converting them.

DTO:

~~~java
package com.example.shop.api;

import java.math.BigDecimal;

public record OrderListItem(
    Long id,
    String orderNumber,
    BigDecimal totalAmount,
    String customerName
) {}
~~~

JPQL constructor expression:

~~~java
List<OrderListItem> items = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id,
        o.orderNumber,
        o.totalAmount,
        c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.totalAmount >= :minTotal
    ORDER BY o.id DESC
    """,
    OrderListItem.class
)
.setParameter("minTotal", new BigDecimal("100000.00"))
.setMaxResults(50)
.getResultList();
~~~

The result consists of plain Java `OrderListItem` records. There are no unloaded `PurchaseOrder.lines` for a serializer to touch accidentally.

### 14.1. What are the advantages of projection?

- Selects only fields needed for the screen.
- Avoids creating managed entities for every row when only reading reports.
- Returned data has no lazy associations.
- Makes authorization and response fields explicit.
- Reduces N+1 risk when reading to-one associations in the SELECT.

### 14.2. Projections do not completely replace entity graphs

If a use case needs a **complex object graph** to perform business logic, managed entities and a fetch plan may fit better. When merely building JSON/lists/reports, projections are usually simpler.

### 14.3. Collection lists do not automatically fit inside a single DTO constructor

A JPQL constructor expression does not by default aggregate multiple OrderLines into a `List<OrderLineView>` inside an `OrderDetailsView`. For screens with a parent and multiple children, you can:

1. Query parent summaries.
2. Query all line summaries by parent IDs.
3. Group lines by `orderId` in Java.
4. Build completed DTOs before returning.

This makes pagination easier to control and avoids lazy collections outside transactions.

## 15. Using two queries to build a detail DTO

You do not have to force all data into one query with a collection fetch join.

Example header query:

~~~java
OrderListItem header = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderListItem(
        o.id, o.orderNumber, o.totalAmount, c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.id = :id
    """,
    OrderListItem.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

Lines query:

~~~java
List<OrderLineView> lines = em.createQuery(
    """
    SELECT new com.example.shop.api.OrderLineView(
        l.id, l.productSku, l.quantity, l.unitPrice
    )
    FROM OrderLine l
    WHERE l.order.id = :orderId
    ORDER BY l.id
    """,
    OrderLineView.class
)
.setParameter("orderId", orderId)
.getResultList();
~~~

Then the service constructs a complete response DTO from `header` and `lines`.

### 15.1. Two queries are not necessarily worse than one query

A JOIN on a large collection can repeat many Order columns on every row. Two queries can transfer less data and paginate easily. The trade-off is an extra round-trip; measure against your workload.

### 15.2. Consistency between two SELECTs

If another transaction modifies data between the header and lines queries, the results may belong to different points in time depending on isolation and transaction strategy.

For ordinary read screens, this consistency level may be acceptable. For financial reports or business decisions requiring strict consistency, use appropriate transaction isolation/snapshots or queries.

### 15.3. Do not return half-built DTOs

If a service returns a DTO containing a `Supplier<List<OrderLineView>>` for the controller to invoke later, you have merely moved lazy loading from entities to another abstraction. For synchronous responses, complete queries and materialize needed data inside the query layer.

## 16. N+1: another bug with the same fetch-plan root

Suppose:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
~~~

If `customer` is LAZY and each Order has an unloaded Customer, the provider can generate:

~~~text
1 SELECT to load the Orders list
N SELECTs to load Customer for each Order/missing Customer
--------------------------------------------------------
1 + N SQL queries (worst-case scenario)
~~~

This is the **N+1 query problem**. The difference:

- **`LazyInitializationException`**: accessing unloaded data when the context/session can no longer load.
- **N+1**: the context is still open so lazy loading succeeds, yet generates excessive queries.

A "fix" that keeps the context open longer can make `LazyInitializationException` vanish while making **N+1 harder to spot**.

### 16.1. When does N+1 happen less?

If many Orders share the same Customer or the second-level cache holds data, the extra SQL count can be smaller than N. Do not rely on that to blindly access lazy associations inside unmeasured loops.

### 16.2. How to fix it

- JPQL projection over needed fields.
- JOIN FETCH on suitable to-one associations.
- EntityGraph for the use case.
- Batch fetching or subselect fetching if supported by the provider and verified.
- Query by ID set, then group data in Java.
- Avoid "call repository once per row" DTO mapping.

## 17. Pagination and collection fetching: a special trap

An order list screen needs 20 Orders per page; each Order has Lines.

Performance-hazardous code:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class
);

query.setFirstResult(0);
query.setMaxResults(20);
~~~

With a 1:N relationship, an SQL join can return multiple rows per Order. Paginating at the SQL row level makes it hard to guarantee 20 root Orders. Some providers warn or paginate in memory when fetching collections.

**Do not conclude that collection JOIN FETCH + pagination is always correct and efficient** merely because the method returns a 20-item List on small datasets.

### 17.1. Two-step strategy: Page IDs first, fetch afterward

Step 1 — fetch IDs with a stable sort:

~~~java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.totalAmount >= :minimum
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("minimum", minTotal)
.setFirstResult(page * size)
.setMaxResults(size)
.getResultList();
~~~

Step 2 — fetch needed data for those exact IDs:

~~~java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> rows = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    JOIN FETCH o.customer
    LEFT JOIN FETCH o.lines
    WHERE o.id IN :ids
    """,
    PurchaseOrder.class
)
.setParameter("ids", ids)
.getResultList();
~~~

Step 3 — restore the order of `ids` from the page query. `WHERE id IN :ids` **does not guarantee preserving the input list's order**.

~~~java
Map<Long, PurchaseOrder> byId = rows.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

Finally, map `ordered` to DTOs **when loaded associations need to be read**, before leaving the appropriate transaction/context.

### 17.2. Separate COUNT step

If the UI needs the total count:

~~~java
long total = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.totalAmount >= :minimum
    """,
    Long.class
)
.setParameter("minimum", minTotal)
.getSingleResult();
~~~

The count query should not include the data query's collection fetch join.

### 17.3. Limits of the two-step approach

If data changes between selecting IDs and fetching details, results may differ depending on transaction isolation. If a page needs a strictly consistent snapshot, use a suitable transaction/isolation policy.

For very large datasets or rapidly changing feeds, keyset pagination can beat offset pagination, though it still needs a sensible fetch plan.

## 18. Proactively initializing LAZY inside the context: when to do it?

In some cases, the service knows exactly which association it needs and can proactively access it while the context is still active.

~~~java
@Transactional(readOnly = true)
public PurchaseOrder findWithLines(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    // Force reading the collection inside the transaction scope.
    order.getLines().forEach(
        line -> line.getProductSku()
    );

    return order;
}
~~~

For a small collection, this can meet the need. However, returning entities directly still has API/serialization drawbacks and does not guarantee other associations are loaded. This is not the preferred option for complex REST contracts.

### 18.1. `Hibernate.initialize(...)`

Hibernate has a proprietary API:

~~~java
import org.hibernate.Hibernate;

Hibernate.initialize(order.getLines());
~~~

Behavior: requests initializing a proxy/collection via Hibernate's mechanism.

However:

- It is **Hibernate-specific**, not a portable JPA API.
- Requires an appropriate active Session/persistence context still able to load data.
- Calling it **after** the session has closed does not "revive" the old context.
- Used inside a loop over many entities, it still risks N+1.
- Initializing `lines` does not automatically initialize nested associations.

### 18.2. Why is calling `size()` everywhere not recommended?

Some providers/collections have an extra-lazy mode that optimizes `size()` with a separate COUNT without materializing the entire collection. Hence, relying on `size()` as a "guarantee everything is loaded" API is unreliable across stacks.

Explicit fetch plans or DTO mapping are easier to control.

## 19. Checking whether an attribute has been loaded

JPA provides `PersistenceUnitUtil`:

~~~java
PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();

boolean linesLoaded =
    util.isLoaded(order, "lines");

boolean customerLoaded =
    util.isLoaded(order, "customer");
~~~

This API helps inspect loaded state according to JPA/provider semantics.

### 19.1. Using loaded checks for diagnosis

Example:

~~~java
System.out.println(
    "lines loaded: " + util.isLoaded(order, "lines")
);
~~~

You can print this before the context ends. If `false` and downstream will need `lines`, the use case needs an appropriate fetch/DTO plan.

### 19.2. A loaded check is not a data-load command

~~~java
util.isLoaded(order, "lines");
~~~

does not cause the collection to be fetched from the DB. It checks state; to fetch, use an appropriate operation while the context is active.

### 19.3. Hibernate `isInitialized`

If using Hibernate:

~~~java
boolean initialized =
    org.hibernate.Hibernate.isInitialized(
        order.getLines()
    );
~~~

This API also primarily inspects proxies/collection wrappers and does not replace a fetch plan.

### 19.4. Tests should not depend on proxy class names

Names like `HibernateProxy` or dynamically generated classes can change across providers/versions. When testing load capability, prefer `PersistenceUnitUtil` for portable JPA parts and use Hibernate APIs only when intentionally testing Hibernate-specific behavior.

## 20. Why does `@Transactional` not always solve the problem?

A common reaction is adding an annotation:

~~~java
@Transactional
public PurchaseOrder findOrder(...) {
    return repository.findById(...).orElseThrow();
}
~~~

Yet if the caller accesses the association **after the method returns and the transaction ends**, the annotation does not extend the transaction until the caller/serializer reads the lazy field.

### 20.1. Put mapping inside the transaction

Wrong boundary:

~~~java
PurchaseOrder order = service.findOrder(id);
return mapper.toDetailsView(order); // Reads lazy outside service.
~~~

Better:

~~~java
@Transactional(readOnly = true)
public OrderDetailsView getDetails(Long id) {
    PurchaseOrder order =
        repository.findById(id).orElseThrow();

    return mapper.toDetailsView(order);
}
~~~

Here the mapper runs before the service transaction ends.

### 20.2. Spring self-invocation

In standard Spring proxy-based transaction usage:

~~~java
@Service
public class OrderService {

    public OrderDetailsView getDetails(Long id) {
        // Called from the same instance; may bypass the proxy.
        return loadDetailsTransactional(id);
    }

    @Transactional(readOnly = true)
    public OrderDetailsView loadDetailsTransactional(Long id) {
        // ...
    }
}
~~~

An internal call `this.loadDetailsTransactional(...)` may **not trigger the transaction interceptor**, so the annotation appears present yet no real transaction starts as expected.

Fix: place the transaction boundary on a public service method invoked via the proxy, extract a collaborator bean, or use programmatic/AspectJ transaction management appropriately.

### 20.3. Do not widen transactions just to serialize JSON

Putting `@Transactional` on controllers or stretching transactions across all HTTP rendering steps may mask fetch-plan bugs while blurring transaction semantics and increasing resource hold times.

It is usually better to convert to DTOs in the service/query layer and return data independent of the persistence context.

## 21. Open EntityManager in View (OSIV): solution or trap?

Spring has **Open EntityManager in View**, which keeps the EntityManager open across the request/rendering scope. It can be configured with:

~~~properties
spring.jpa.open-in-view=false
~~~

This setting is commonly used to **disable OSIV** in Spring Boot when a project opts for explicit service transactions and fetch plans.

### 21.1. When OSIV is enabled

~~~text
Request begins
    |
    v
Open/bind EntityManager
    |
    v
Service @Transactional
    |
    +-- SELECT Order
    |
    v
Service transaction ends
    |
    v
Serializer calls getLines()
    |
    +-- May execute lazy SELECT via still-open EM
    |
    v
Response completes -> close EntityManager
~~~

This can avoid exceptions in some cases. However, extra SELECTs in the view/serialization layer may run outside the service's business transaction, depending on connection/DB behavior.

### 21.2. Costs that can arise

- Lazy SQL happens in the presentation layer, hard to see in services.
- N+1 proportional to serialized entities/associations.
- Unexpected increases in response time.
- May extend EntityManager lifetime and hold connections/resources depending on configuration.
- Data read at different times may not share the same snapshot.
- Web layer couples to JPA mappings rather than DTO contracts.

### 21.3. Should OSIV always be turned off?

No single option fits every application identically. Some server-rendered view apps may intentionally use OSIV, provided costs are understood and SQL is monitored.

For APIs with clear DTO contracts and service layers, **disabling OSIV is often worth considering** so wrong-layer data loading surfaces early. When disabled, ensure all returned data is fetched/mapped before the transaction/context ends.

### 21.4. Disabling OSIV does not fix queries automatically

If you only change:

~~~properties
spring.jpa.open-in-view=false
~~~

while controllers still return entities with lazy fields, exceptions will simply become more visible. You must also update the response layer to use DTOs/projections/fetch plans.

## 22. Anti-pattern: enabling automatic lazy loading outside transactions

Hibernate has proprietary settings such as:

~~~properties
hibernate.enable_lazy_load_no_trans=true
~~~

Some environments enable this so Hibernate loads associations outside the initial transaction using a temporary session or similar mechanism.

**Do not treat this as a default fix.** Risks include:

- SQL firing in unexpected places.
- High N+1 and round-trip counts.
- Data read outside the initial business snapshot/transaction.
- Harder detection of broken boundaries.
- Application dependence on specific Hibernate/provider/version behavior.

Without a clear architectural rationale and performance/consistency tests, prefer fetch plans and DTOs inside appropriate service boundaries.

## 23. Anti-pattern: switching all associations to EAGER

Example:

~~~java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.EAGER
)
private List<OrderLine> lines;
~~~

This can cause the collection to load earlier in many queries, at the cost of:

- Order list queries also pulling Lines even when unused.
- Provider issuing many secondary SELECTs.
- Larger payloads and higher memory usage.
- N+1 still occurring on EAGER associations when the provider loads via secondary selects.
- Nested associations remaining unloaded.
- Pagination and multi-collection fetching becoming hard to optimize.

**EAGER is not a "fix every LazyInitializationException" button.** Mapping-level fetch strategies should reflect sensible defaults; per-use-case fetch plans remain essential.

## 24. Anti-pattern: `@JsonIgnore` as the sole fix

Some teams silence serialization errors using:

~~~java
@JsonIgnore
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

This prevents the JSON serializer from touching the collection, stopping the error on that serialization path. However, if the API actually needs to return Lines, the data gets hidden instead.

Furthermore:

- Other relationships on the entity may still be lazy.
- N+1 issues in the service remain.
- JSON annotations on entities couple the persistence model to presentation.
- It does not replace access control/authorization.
- Other relationship cycles can still cause recursion.

Using DTOs separates API boundaries more cleanly. `@JsonIgnore` can help in intentional cases, yet is not a general solution for fetch planning.

## 25. Anti-pattern: returning JPA entities directly over REST

An entity is a persistence and JPA lifecycle model. A REST response is a **data contract** with clients. Using the same object for both:

~~~text
Entity mapping changes
         |
         v
JSON response can change unintentionally
         |
         +-- New fields exposed
         +-- Lazy loading during serializer access
         +-- Bidirectional reference cycles
         +-- Payload bloat
         +-- N+1 triggered
~~~

DTOs/projections decouple the two layers, even when some entities currently happen to serialize cleanly.

### 25.1. Do not use a DTO as an empty wrapper

If the DTO still contains:

~~~java
public record OrderView(
    PurchaseOrder order
) {}
~~~

the serializer can still traverse the lazy-loading entity graph. DTOs should hold **values/structures designed for the response**, not merely wrap an entity under a new name.

### 25.2. Watch out for DTOs with nested lists

An `OrderDetailsView` with `List<OrderLineView>` is appropriate when the list has been materialized into plain Java DTOs. Do not place a Hibernate persistent collection or proxy into a DTO field and consider the layers separated.

## 26. Detached entities, merge, and getReference

### 26.1. `EntityManager.detach(entity)`

~~~java
em.detach(order);
~~~

The entity is no longer managed in that context. If it has unloaded lazy associations, accessing them after detaching can fail.

### 26.2. `EntityManager.clear()`

~~~java
em.clear();
~~~

Detaches **all** managed entities from the context, not just Order.

### 26.3. `EntityManager.close()`

~~~java
em.close();
~~~

Closes the EntityManager, ending management and further loading through that EM.

### 26.4. Does `merge(detached)` fix lazy problems?

~~~java
PurchaseOrder managedCopy = em.merge(detachedOrder);
~~~

`merge` copies state from a detached entity into a managed instance per the JPA contract. It is **not an API to re-enable lazy loading on a detached object**.

Specifically:

- The original `detachedOrder` object remains detached.
- `merge` returns a different or corresponding managed instance in the context.
- Merge can trigger queries/writes and involves cascading.
- Unloaded fields, stale state, and concurrency must be considered.
- Do not merge an entity just so a JSON serializer can read another collection.

If the goal is reading data, a **fresh query/fetch plan inside the service** is usually clearer and safer.

### 26.5. `getReference(...)` does not solve unloaded access

~~~java
PurchaseOrder ref =
    em.getReference(PurchaseOrder.class, id);
~~~

`getReference` can return a proxy/reference without loading the entity immediately. It is useful for certain relationship operations, yet **not a way to guarantee all fields are loaded**. Returning a reference outside the context can make lazy-loading errors appear at the entity level itself.

## 27. Async, background jobs, and thread boundaries

Another scenario:

~~~java
@Transactional(readOnly = true)
public void scheduleReport(Long orderId) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    executor.submit(() -> {
        // Different thread, runs later:
        process(order.getLines());
    });
}
~~~

This is a risky design:

- EntityManager is not thread-safe.
- Another thread does not inherit the original persistence context/transaction.
- Async work may run after the service context has ended.
- Entities/lazy proxies passed across threads may be detached or observe inconsistent data.

### 27.1. Pass IDs instead of entities

Better:

~~~java
@Transactional(readOnly = true)
public void scheduleReport(Long orderId) {
    reportQueue.enqueue(orderId);
}
~~~

Worker processing:

~~~java
@Transactional(readOnly = true)
public void processReport(Long orderId) {
    OrderDetailsView details =
        orderQueryService.getDetails(orderId);

    reportGenerator.generate(details);
}
~~~

The snippet only illustrates the flow. In Spring, ensure the transaction actually opens via the proxy and the worker boundary is valid; do not assume annotations on internal same-bean calls take effect.

### 27.2. Pass a DTO snapshot when appropriate

If an async task needs the exact data determined at job creation time, create a DTO snapshot or store a snapshot/event in an outbox. When using an ID to re-query in the worker, data may have changed; choose semantics matching business requirements.

## 28. Streaming results and EntityManager lifecycle

JPA provides `getResultStream()`:

~~~java
Stream<PurchaseOrder> stream =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultStream();
~~~

Do not create a stream in a service, close the context, and return the stream for the caller to consume later:

~~~java
@Transactional(readOnly = true)
public Stream<PurchaseOrder> streamOrders() {
    return em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultStream();
}
~~~

The caller might consume the stream after the transaction ends, while the provider needs an active ResultSet/session/connection.

### 28.1. Consume the stream inside the boundary

~~~java
@Transactional(readOnly = true)
public List<OrderListItem> listSummaries() {
    try (Stream<OrderListItem> stream =
            em.createQuery(
                """
                SELECT new com.example.shop.api.OrderListItem(
                    o.id, o.orderNumber, o.totalAmount,
                    c.displayName
                )
                FROM PurchaseOrder o
                JOIN o.customer c
                ORDER BY o.id
                """,
                OrderListItem.class
            ).getResultStream()) {

        return stream.toList();
    }
}
~~~

Large use cases may need true incremental streaming rather than materializing into a list; in that case, carefully manage connection lifetimes and commit semantics. The key point is **do not expose a DB-dependent stream outside the scope that can serve it**.

## 29. Lazy loading and the second-level cache

Some people notice lazy associations working in dev thanks to caching and conclude a persistence context is no longer needed.

Do not rely on this:

- **First-level cache** lives inside the persistence context; once closed, detached entities do not automatically retain permission to query more.
- **Second-level cache** may hold entity data per provider configuration, yet does not guarantee all lazy associations are present or initialized on detached objects.
- Query-result caches and entity caches are two distinct mechanisms.
- Cache hits reduce SQL, without changing lifecycle/loaded-state contracts.

A sound design must be correct whether the cache is cold, warm, or evicted, and must not depend on lucky object-loading order.

## 30. When an entity has loaded its data, must the context stay open to read it?

Not always. Example:

~~~java
String number = order.getOrderNumber();
~~~

for an already-loaded basic field can be called on a detached entity. A fully initialized collection can usually be iterated after closing.

However, distinguish:

1. **Reading data already present** in Java memory.
2. **Asking the provider to hit the database for unloaded parts**.
3. **Modifying a detached entity** and expecting dirty checking to flush automatically.

Only case 1 normally needs no active EntityManager. Case 2 requires a suitable fetch context. Case 3 requires an appropriate update/merge and concurrency workflow, unrelated to fixing `LazyInitializationException`.

## 31. Diagnosing via logs and SQL

When encountering an error, trace the request flow:

~~~text
[service] begin transaction
[sql] SELECT ... FROM purchase_order WHERE id = ?
[service] return entity
[service] commit / close transaction-scoped context
[controller] build response
[serializer] access PurchaseOrder.lines
[error] LazyInitializationException
~~~

Determine:

- Which field access threw the error?
- Is the field mapped LAZY or EAGER?
- Was it loaded before the context ended?
- Is the object managed or detached?
- What fetch plan did the service query use?
- Did the mapper/serializer run before or after the transaction?
- Is OSIV enabled?
- Is there an async/thread boundary?
- If "fixed" with EAGER/OSIV, did SQL counts spike?

### 31.1. Inspect stack traces at the right layer

A stack trace typically has layers:

~~~text
Controller
  -> Jackson serializer / DTO mapper
     -> PurchaseOrder.getLines()
        -> Hibernate PersistentCollection
           -> LazyInitializationException
~~~

The exception may be wrapped in an HTTP 500 error or JSON mapping exception. Find the **root cause** so you do not mistake it for a mere serializer configuration issue.

### 31.2. Log SQL responsibly

Enabling SQL logging in dev/test helps reveal that the initial query loaded only Order and not Lines. However, do not enable bind-parameter logging containing emails, tokens, payment data, or sensitive info in production without protective policies.

### 31.3. Using metrics/statistics

With Hibernate, counts of queries, entity loads, collection fetches, and second-level cache hits/misses can help identify N+1 after fixing lazy loading. Statistics APIs are provider-specific; do not treat them as JPA standards.

## 32. Choosing strategies by use case

| Situation | Typically suitable approach | What to avoid |
|---|---|---|
| Detail API for one Order with Lines | DTO in service + JOIN FETCH or EntityGraph | Returning detached entities |
| List API for 20 Orders needing only summary | JPQL constructor projection | Fetching unused Lines collections |
| List API needing Lines of each Order | Page IDs then fetch/group lines | Direct collection FETCH JOIN + OFFSET |
| Service only needs `Customer.name` | Join/projection or fetch to-one | Separate lazy SELECT per Order if N+1 |
| Business operation mutating entity | Managed entity inside transaction | Bulk workarounds just for lazy reads |
| Analytics report | Scalar/DTO aggregation query | Loading the entire graph |
| Async job | Send ID; worker queries in its own context | Passing entities/proxies across threads |
| JSON serializer fails | Design DTO response | Unconditionally enabling OSIV or global EAGER |
| Need to check loaded status | `PersistenceUnitUtil.isLoaded` | Treating check as a fetch action |
| Data already detached, need more reads | Re-query in a new transaction | `merge` solely for serializer access |
| Transaction needs a few associations | Fetch graph per use case | Fetching "everything" for every query |

No single annotation is a universal solution. A fetch plan is a decision **at the use-case boundary**, based on needed data and measurable query cost.

## 33. Testing the failure in resource-local JPA

An isolated test can verify lazy boundaries. With Hibernate and a genuinely uninitialized collection:

~~~java
@Test
void cannotInitializeUnloadedLinesAfterClose() {

    EntityManager em = emf.createEntityManager();
    PurchaseOrder order;

    try {
        order = em.find(
            PurchaseOrder.class,
            orderIdWithLines
        );

        PersistenceUnitUtil util =
            emf.getPersistenceUnitUtil();

        assertFalse(
            util.isLoaded(order, "lines")
        );
    } finally {
        em.close();
    }

    assertThrows(
        org.hibernate.LazyInitializationException.class,
        () -> order.getLines().iterator().hasNext()
    );
}
~~~

**This test is Hibernate-dependent** because it asserts a provider-specific exception class. It requires an existing Order fixture and a LAZY mapping that is genuinely unloaded. If the provider fetches early or caching/test setup initializes it, `assertFalse` no longer holds; thus this test cannot be used to claim every provider behaves identically to Hibernate.

### 33.1. Testing the DTO solution

~~~java
@Test
void detailsDtoIsUsableOutsideTransaction() {

    OrderDetailsView result =
        orderQueryService.getDetails(orderIdWithLines);

    // The service returned a completed DTO.
    assertNotNull(result.customerName());
    assertFalse(result.lines().isEmpty());

    // Accessing the DTO needs no EntityManager.
    int itemCount = result.lines().size();

    assertTrue(itemCount > 0);
}
~~~

Good tests verify **accurate data** (codes, totals, line counts, access rights), not merely that no exception was thrown.

### 33.2. Tests independent of transaction context

In Spring, `@DataJpaTest` or `@Transactional` test methods can keep the transaction/context open across assertions. This hides production bugs.

To test data beyond the service boundary, you can:

- Use integration tests that do not wrap the entire test method in a single transaction.
- Invoke the service through the Spring proxy.
- Ensure the service transaction has ended when accessing the DTO.
- Use controller/MVC tests with OSIV disabled when appropriate.
- Verify behavior under production-like configuration.

### 33.3. Do not just call repository and assert inside a transactional test

If a test writes:

~~~java
@Transactional
@Test
void testOrder() {
    PurchaseOrder order =
        repository.findById(orderId).orElseThrow();

    assertFalse(order.getLines().isEmpty());
}
~~~

it can pass because the context stays open in the test. That does not prove the controller can serialize the entity after the service transaction.

### 33.4. Testing N+1 beyond exception tests

If fixed by keeping the context open or mapping DTOs in a loop, verify SQL counts on sufficiently large datasets:

~~~text
Load 1 Order         : ~1 query + appropriate fetches
Load 50 Orders       : should not automatically add 50 SQLs
Load 200 Orders      : monitor round-trips/payload
~~~

Strictly "1 SELECT" is not mandatory for every use case; some designs with 2–3 batched queries can outperform a very wide JOIN.

## 34. Verifying fetch plan completeness in a use case

A practical workflow:

### Step 1: Define the output contract

For example, a detail screen needs:

~~~text
OrderDetailsView
  id
  orderNumber
  createdAt
  totalAmount
  customerName
  lines:
    id
    productSku
    quantity
    unitPrice
~~~

### Step 2: Specify where data comes from

| DTO field | Source |
|---|---|
| orderNumber | `PurchaseOrder.orderNumber` |
| customerName | `PurchaseOrder.customer.displayName` |
| lines | `PurchaseOrder.lines` |
| productSku | `OrderLine.productSku` |

### Step 3: Choose the query approach

- Single Order: JOIN FETCH customer + lines, or EntityGraph.
- Summary list: projection.
- Paginated list with lines: page IDs then fetch/group.
- Reports: aggregate DTO.

### Step 4: Run the mapper inside the boundary

Do not return entities to the controller and call unloaded getters there afterward.

### Step 5: Verify queries and correctness

- Does the query load the right fields?
- Is there any N+1?
- Are root rows multiplied?
- Are page size and ordering correct?
- Is there any tenant data leak?
- Is caching masking the test?
- Do nested associations need further fetching?

### Step 6: Test after the context closes

Ensure the final DTO/result is independent of the persistence context and contains all required values.

## 35. Common errors and how to resolve them

| Symptom | Common cause | Resolution |
|---|---|---|
| `LazyInitializationException` during JSON serialization | Controller returns entity with lazy fields | DTO in service; explicit fetch plan |
| Failure at `order.getLines().size()` after close | Collection unloaded | Fetch inside context before closing |
| `getCustomer().getName()` fails on detached entity | Uninitialized to-one proxy | Fetch/project to-one |
| `@Transactional` service still fails | Mapper runs after method returns | Move mapping inside service |
| `@Transactional` annotation has no effect | Self-invocation, proxy/manager config | Check real transaction boundary |
| Unit tests pass, production fails | Test keeps context open, prod closes it | Test outside transaction/OSIV off |
| Enabling OSIV fixes error yet slows down | SQL fires in serializer | Optimize fetch/DTO and remove view dependency |
| Switching to EAGER causes SQL spike | Every query loads unneeded data | Return to use-case-specific fetch plans |
| To-many `JOIN FETCH` breaks/slows pagination | SQL rows multiplied by collection | Page IDs then fetch afterward |
| Iterating Order list issues many SELECTs | N+1 | Projection/EntityGraph/batch fetch |
| `@JsonIgnore` stops error yet JSON misses data | Field hidden instead of loaded | Design DTO matching contract |
| `Hibernate.initialize` still fails | Session already closed | Initialize inside context, not after close |
| `merge` causes confusing behavior | Using merge to try reading detached entity | Re-query by ID |
| Async worker fails accessing proxy | Entity crossed threads/contexts | Pass ID or DTO snapshot |
| Accessing Product after loading Lines still fails | Nested association unloaded | Fetch all truly needed paths |
| DTO holding `PersistentCollection` still fails | Wrapping entity collection in DTO | Materialize plain DTO List |
| SQL log shows no Lines query before close | Association remained lazy | Fetch plan incomplete |
| L2 cache "works sometimes, fails sometimes" | Loaded/cache state varies by environment | Test cold cache and boundaries |
| `EntityNotFoundException` initializing proxy | Referenced row does not exist | Check data/FK integrity |
| `NullPointerException` on optional relation | Association is actually null | Handle null; do not blame LAZY |

### 35.1. Do not fix by catching `LazyInitializationException` and returning an empty list

Example:

~~~java
try {
    return order.getLines();
} catch (LazyInitializationException ex) {
    return List.of();
}
~~~

This is a severe semantic bug: **unloaded data is not the same as zero data**. Returning an empty list can make the API lie about an Order's line count.

### 35.2. Do not fix by opening a temporary `EntityManager` inside a getter

Putting DB access inside entity getters or serializers couples domain objects to infrastructure, makes testing hard, and can trigger inconsistent new transactions and N+1.

### 35.3. Do not fix by "never closing the `EntityManager`"

An `EntityManager` needs a clear lifecycle and proper closing/release. Keeping it open indefinitely causes poor resource management, memory growth, and stale state.

## 36. Questions and practice exercises

### Exercise 1: Identify the cause

Code:

~~~java
PurchaseOrder order = repository.findById(id).orElseThrow();
// Service transaction has already ended.
return order.getLines().size();
~~~

**Question:** Why can this throw `LazyInitializationException`?

**Answer:** `lines` was not loaded and the entity is no longer attached to a session/context able to load more. Reading the collection outside the boundary triggers the error.

### Exercise 2: Can a detached entity read scalar fields?

**Question:** Is a detached `PurchaseOrder` guaranteed unable to read `getOrderNumber()`?

**Answer:** No. If the basic field was already loaded, that data remains in the Java object. The problem mainly concerns accessing attributes that require further loading.

### Exercise 3: Lines loaded, yet Product still fails

**Question:** Why does iterating `order.getLines()` succeed after close, yet `line.getProduct().getName()` fails?

**Answer:** The Lines collection was initialized, yet the Product association on each Line may still be LAZY and unfetched.

### Exercise 4: Are transaction and context the same thing?

**Answer:** No. A transaction manages commit/rollback/isolation; a persistence context manages entity state/identity/lazy loading. Their lifetimes can differ under transaction-scoped, extended, application-managed EM, or OSIV setups.

### Exercise 5: Spring `@Transactional`

A service has `@Transactional` yet returns an entity to the controller; the controller then maps to a DTO.

**Question:** Is adding the annotation on the service enough?

**Answer:** No. The mapper may run after the transaction has ended. Map to a DTO inside the service or ensure the fetch plan before returning.

### Exercise 6: JOIN and JOIN FETCH

**Question:** Does `JOIN o.lines l` automatically initialize the `o.lines` collection?

**Answer:** There is no guarantee like with a fetch join. `JOIN` serves conditions/querying; `JOIN FETCH` requests loading the association per JPQL semantics.

### Exercise 7: EntityGraph

**Question:** Can you declare a fetch plan without modifying the JPQL query?

**Answer:** Yes. Use `EntityGraph` with `jakarta.persistence.fetchgraph`/`loadgraph` hints, or Spring Data `@EntityGraph` if using that framework.

### Exercise 8: DTO projection

An Order list only needs ID, order number, total amount, and customer name.

**Question:** Do you need to load `List<OrderLine>`?

**Answer:** No. A JPQL constructor projection selects only the fields needed, avoiding unrelated lazy associations.

### Exercise 9: Fetch join and pagination

**Question:** Why is `LEFT JOIN FETCH o.lines` with `setMaxResults(20)` risky?

**Answer:** A to-many collection can multiply SQL rows; root pagination becomes unreliable. You can page IDs first, then fetch Lines for that ID set.

### Exercise 10: PersistenceUnitUtil

~~~java
util.isLoaded(order, "lines");
~~~

**Question:** Does this call load Lines?

**Answer:** No. It checks loaded state; it is not a collection-fetch command.

### Exercise 11: Hibernate.initialize

**Question:** Can `Hibernate.initialize(order.getLines())` resolve the issue after the session has closed?

**Answer:** Normally no. It is a Hibernate-specific API and requires a suitable active context/session able to load data.

### Exercise 12: OSIV

**Question:** Why can enabling OSIV eliminate the error while performance remains poor?

**Answer:** Because the EntityManager stays open during rendering, the serializer can trigger many lazy SELECTs causing N+1, increasing latency and coupling the web layer to the DB.

### Exercise 13: Changing everything to EAGER

**Question:** Should all relationships be changed to EAGER?

**Answer:** No. EAGER can load lots of unused data, increase secondary SELECTs, bloat payloads, and complicate pagination. Use per-use-case fetch plans.

### Exercise 14: Async

A service passes an entity into an executor task after the transaction ends.

**Question:** What is a better design?

**Answer:** Pass the ID or a DTO snapshot; the worker opens its own transaction/context to read data rather than passing Hibernate proxies across threads.

### Exercise 15: Merge

**Question:** Should `em.merge(detachedOrder)` be called just so a serializer can read a lazy collection?

**Answer:** No. Merge is a state-synchronization lifecycle operation that can trigger writes; the original detached object remains detached. For reading, re-query with an appropriate fetch plan inside the service.

### Exercise 16: JPA vs. Hibernate exceptions

**Question:** Is `LazyInitializationException` a standard JPA exception thrown by every provider?

**Answer:** No. It is Hibernate-specific; other providers may behave differently. The root cause to understand is unloaded data after the context/session can no longer load.

### Exercise 17: Testing the wrong boundary

A test annotated `@Transactional` reads `order.getLines()` successfully.

**Question:** Does this prove the production controller can serialize it?

**Answer:** No. The test keeps the transaction/context open. Test beyond the service boundary or test HTTP responses with production-like context settings.

### Exercise 18: Never return an empty list when lazy loading fails

**Question:** Why is catching `LazyInitializationException` and returning `List.of()` wrong?

**Answer:** Unloaded data does not mean the database has zero rows; this can corrupt business data.

### Exercise 19: Is parent initialized enough?

**Question:** If `util.isLoaded(order, "lines")` is true, are all fields on each Line loaded?

**Answer:** No. Associations on each Line may still be unloaded; check every path accessed by the DTO/use case.

### Exercise 20: N+1 differs from lazy failure

**Question:** Why can N+1 appear after "fixing" `LazyInitializationException` with OSIV?

**Answer:** Previously extra queries were blocked by the closed context; once kept open longer, bursts of lazy queries can run in the controller/serializer. Optimize fetching/projections instead of merely hiding the exception.

## 37. Fetch-plan design checklist

Before merging an API/service using JPA, confirm:

1. **Which fields does the use case need?** Does it truly need an entity graph or only a DTO?
2. **Which associations may be LAZY?** Are there nested LAZY associations?
3. **Does the mapper run inside an appropriate service transaction/context?**
4. **Does the controller return entities directly to the serializer?**
5. **Are there paths where the serializer can invoke getters causing SQL?**
6. **Are `JOIN FETCH`/EntityGraphs used for the exact associations needed?**
7. **Does the SELECT query fetch too many fields or collections?**
8. **Is there N+1 inside loops mapping entity lists?**
9. **Are you combining pagination with a to-many collection fetch join?**
10. **Is the COUNT query separated from the fetch join?**
11. **Should a projection be used to read only a few scalar fields?**
12. **Is OSIV used? If so, has SQL outside service transactions been checked?**
13. **Is a provider-specific `lazy-load-no-trans` setting enabled? Why would it be needed?**
14. **Are entities/proxies passed across async/thread boundaries?**
15. **Are DTOs tested after the service transaction completes?**
16. **Do tests accidentally keep the EntityManager open, hiding production bugs?**
17. **Are SQL counts observed as data scales from 1 to 50/200 rows?**
18. **Are detached, unloaded, and null associations distinguished?**
19. **Is caching handled without relying on cache as a correctness assumption?**
20. **Are authorization/tenant filters enforced when projecting/fetching data?**

## 38. Summary

~~~text
                   READ ENTITY FROM DATABASE
                             |
                             v
                  All attributes loaded?
                       /           \
                     Yes            No
                      |              |
                      v              v
              Read values        Needs lazy loading
              directly in RAM        |
                                 +---+---+
                                 |       |
                             Context   Context
                              active   cannot load
                                 |       |
                                 v       v
                           Extra query  Lazy initialization
                          (possible N+1)   failure
                                 |       |
                                 +---+---+
                                     |
                                     v
                           Redesign fetch plan
                                     |
                      +--------------+---------------+
                      |              |               |
                      v              v               v
                 JOIN FETCH     EntityGraph    DTO projection
                      |              |               |
                      +--------------+---------------+
                                     |
                                     v
                          Materialize right data
                         within query/service boundary
                                     |
                                     v
                        Return DTO independent of JPA context
~~~

Key principles to remember:

1. **Lazy loading defers database access until data is needed**, avoiding unused graph loads while requiring an active context/session scope.
2. **Detached entities still hold already-loaded values**, yet uninitialized associations may no longer be able to fetch when accessed.
3. **Hibernate's `LazyInitializationException` is not a universal JPA exception**; diagnose via lifecycle and loaded state.
4. **Transactions and persistence contexts are not the same concept**, even though they are tightly coupled in transaction-scoped applications.
5. **Service `@Transactional` only helps when data is read/mapped within its active scope**; it does not fix mappers running after the method returns.
6. **DTOs in the service provide a clean boundary for REST APIs**, decoupling responses from Hibernate proxies and EntityManager lifecycles.
7. **`JOIN FETCH` and `EntityGraph` load associations per use case**, yet require measuring SQL, avoiding collection-fetch abuse, and watching nested associations.
8. **Projections are a strong fit for lists/reports needing only a few fields**, avoiding entity materialization.
9. **N+1 and `LazyInitializationException` differ**: one runs too many queries while the context is open; the other needs a query when the context can no longer serve it.
10. **OSIV or `lazy-load-no-trans` can hide exceptions without solving the fetch plan**, while increasing SQL outside business transactions.
11. **Do not convert all mappings to EAGER**, do not use `@JsonIgnore` to suppress required data, and do not use `merge` merely to lazy-load.
12. **Do not pass entities/proxies across async boundaries**; pass IDs or DTO snapshots with the worker's own transaction instead.
13. **Test with the context genuinely closed**, avoiding transactional tests that mask failures occurring during REST serialization.
14. **Measure performance alongside correctness**, especially when switching to fetch joins, entity graphs, or collection-traversing mappers.

The problem of accessing unloaded data after a context ends reflects an unclear architectural boundary between **data retrieval** and **data consumption**. The sustainable fix is identifying exactly what each use case needs, choosing a matching fetch plan, and completing DTOs or read results **before leaving the scope where JPA can load data**, rather than keeping sessions open unconditionally just so a getter does not throw.
