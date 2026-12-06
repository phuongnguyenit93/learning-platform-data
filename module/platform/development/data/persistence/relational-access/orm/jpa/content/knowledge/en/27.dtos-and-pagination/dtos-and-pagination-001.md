# Choosing Between Entities and DTOs Based on Data Reading Purpose in JPA

In the Java Persistence API (JPA), a query can return either an **entity managed by the persistence context** or a **DTO (Data Transfer Object)** containing only the values that a specific use case actually needs. Both can represent an order number, status, and total amount, but they differ significantly in lifecycle, mutability, query cost, lazy loading, pagination, and security.

Consider two requirements:

- A list screen needs to display 20 orders: order number, status, total amount, customer name, and creation date.
- A payment processing service needs to retrieve an order, verify its current status, update the aggregate, and enforce optimistic locking.

The same `PurchaseOrder` entity can participate in both use cases. However, **the list screen is usually suited for a DTO projection**, whereas **the service performing business state changes is usually suited for a managed entity**.

An Entity query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
~~~

A DTO projection query:

~~~java
List<OrderListItem> items = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderListItem(
        o.id, o.orderNumber, o.status, o.totalAmount,
        c.displayName, o.createdAt
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItem.class
)
.setParameter("tenantId", tenantId)
.setMaxResults(20)
.getResultList();
~~~

The two queries serve different purposes. The first returns managed entities within an appropriate persistence context; the second constructs DTOs carrying only the selected fields. For a simple read-only list, a DTO avoids materializing unused attributes and associations. For a command that modifies data, a managed entity is advantageous because it integrates domain methods, dirty checking, and optimistic locking.

**Core principle:** Do not choose between an entity and a DTO because one tool is assumed to be "faster" in every situation. Decide based on **how the data will be used after reading, the number of records, the relationships that need to be loaded, transaction requirements, and the output contract**.

This lesson progresses from the entity model to methods for creating DTOs in JPQL, Criteria API, and Spring Data JPA; compares entity + mapper against direct projection; and covers one-to-many relationships, N+1 queries, `LazyInitializationException`, `Page`/`Slice`, `COUNT` queries, keyset pagination, read-only transactions, security, and testing.

## 1. What Is an Entity from a Data-Reading Perspective?

A JPA entity represents an object with identity and a mapping to relational data:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    private long version;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    // Other mappings...
}
~~~

When calling:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
~~~

within an appropriate persistence context, `order` can be a **managed entity**. It has the following characteristics:

- An identity map binds the identity to the managed instance.
- Dirty checking detects field modifications at flush time.
- `@Version` supports optimistic locking when JPA updates a managed entity.
- `@ManyToOne`, `@OneToMany`, and other association mappings.
- Attributes/associations may not yet be loaded depending on the fetch strategy.
- Lifecycle callbacks, domain methods, and cascading according to JPA.
- Managed/detached state depending on the point in time.

A returned entity does not necessarily hold the entire object graph in memory. The provider may use proxies/lazy collections, or load additional associations via SQL when code accesses them.

### 1.1. Managed Entities and Detached Entities

~~~text
EntityManager.find(...)
          |
          v
       managed
          |
      +---+----------+
      |              |
   flush/query      close/clear/detach
      |              |
      v              v
  managed state   detached entity
                     |
                     +-- loaded fields: usually still readable
                     +-- unloaded LAZY fields: may fail
~~~

A detached entity is still a Java object. Already loaded values can continue to be read, but uninitialized lazy associations may require a session/context that no longer exists.

### 1.2. Why Does Returning an Entity Not Mean "Reading the Entire Database"?

There are various fetch strategies and provider optimizations. An entity result does not load all relations by default. However, an entity result typically carries state/metadata for the persistence context, unlike a plain DTO.

## 2. What Is a DTO?

A DTO is a data type for a use case and does not need to be a JPA entity.

~~~java
package com.example.shop.read;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItem(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    String customerName,
    Instant createdAt
) {}
~~~

A record like `OrderListItem`:

- Has no `@Entity` annotation and is not managed by the `EntityManager`.
- Is not automatically dirty-checked when modified or recreated.
- Contains no JPA proxies if it holds only pure values/DTOs.
- Can be used in controllers, serialization, exports, and tests without needing an open persistence context to access its existing data.
- Clearly defines which fields the API/use case is permitted to return.
- Must not be passed to `em.merge` merely because it has an `id` field.

### 2.1. A DTO Does Not Have to Be a Record

A DTO can be:

- A Java `record`.
- An immutable class with a constructor.
- A POJO with getters/setters.
- An interface-based projection in Spring Data JPA.
- A response type containing nested DTOs.

Records are often well-suited for read-only data, though not mandatory.

### 2.2. DTOs Differ from Partial Entities

Do not create an entity with only an ID and two fields and assume JPA will manage it completely:

~~~java
PurchaseOrder order = new PurchaseOrder();
// Only setting id, number, and status and passing it to merge.
~~~

An object with an entity mapping but missing state is not a safe DTO for updates. `merge` can copy null/stale fields and cause data loss if improperly designed.

If partial reading is needed, create a **read DTO** independent of persistence mappings.

## 3. Comparing Entities and DTOs

| Criterion | Managed Entity | DTO / Projection |
|---|---|---|
| Purpose | Domain/persistence identity | Transferring data for a use case |
| Managed by `EntityManager` | Yes when managed | No |
| Dirty checking | Yes | No |
| `@Version` automatically managed by JPA on update | Yes per JPA | No |
| Lazy loading | Possible | No if DTO holds pure value fields |
| Entity callbacks | Per lifecycle | No |
| Selecting a subset of fields | Not the default of an entity query | Directly via projection |
| Identity map | Yes | No |
| Suitable for domain commands | Usually yes | Does not replace a managed entity |
| Suitable for REST lists | Requires weighing risks | Usually good |
| Suitable for aggregate reports | Can be too heavy | Usually good |
| Pagination | Possible, but fetch graph affects it | Convenient when fetching only root rows |
| Easy to restrict API fields | May require serializer rules | Explicit from the DTO class |
| Modifying DB via object changes | Possible when managed | No |
| Depends on schema mapping | Yes | DTO query still relies on entity/SQL fields |

**A DTO is not automatically faster than an entity.** To benefit from reading only the required columns, the query itself must also be a scalar/constructor projection; mapping from an already fully loaded entity to a DTO only changes the object type afterward.

## 4. Data Reading Purposes in an Application

Before writing a repository, identify the task:

1. **Reading for business mutations:** confirm payment, cancel order, update inventory reservation; usually requires a managed entity.
2. **Reading for list display:** order table, customer lookup, autocomplete; usually requires DTO projection and pagination.
3. **Reading details:** an Order along with its Customer and Lines; can fetch the entity and map to DTO or query multiple DTOs.
4. **Reading for reporting:** SUM/COUNT/GROUP BY, dashboards; usually uses scalar/aggregate DTOs.
5. **Reading for export:** hundreds of thousands of rows; uses DTO projection in batches/keyset.
6. **Reading for existence checks:** EXISTS or COUNT/ID; no need to instantiate the full entity.
7. **Reading to send to an async process:** pass an ID or an immutable snapshot DTO, do not pass lazy entities across threads.

### 4.1. Selection Table by Purpose

| Scenario | Usually Suitable Read Type | Reason |
|---|---|---|
| Paying an Order | Managed entity | Domain method, version, transaction |
| List of 20 Orders | Page DTO | Fetch only columns needed for display |
| Details of an Order with 5 Lines | Detail DTO | API contract, lazy control |
| Daily revenue report | Aggregate DTO | Database computes totals |
| Fetching only Customer name | String/scalar DTO | No entity needed |
| Checking if Order exists in tenant | EXISTS/ID | No entity graph needed |
| Reading 1,000,000 Orders for export | Chunked DTOs | Reduces managed state/memory |
| Deleting an Order via JPA lifecycle | Managed entity | `em.remove`, cascade per mapping |
| Querying a simple internal entity | Entity or DTO | Based on maintenance cost |
| List of parents with children | Page IDs + batch DTOs | Avoids paginating over JOIN rows |

A service can use **entities for commands and DTOs for queries** without needing to implement full CQRS.

## 5. Example Entity Model

Suppose a sales system has:

~~~text
Customer (1) -------- (N) PurchaseOrder
                             |
                             | (1)
                             |
                             +------ (N) OrderLine
~~~

### 5.1. OrderStatus

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED,
    EXPIRED
}
~~~

### 5.2. Customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Column(name = "email", nullable = false, length = 254)
    private String email;

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

### 5.3. PurchaseOrder

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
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

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_number", nullable = false,
            length = 40, unique = true)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public Long getTenantId() { return tenantId; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }

    public void confirmPayment() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Order is not pending"
            );
        }
        status = OrderStatus.PAID;
    }
}
~~~

### 5.4. OrderLine

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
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

    public Long getId() { return id; }
    public String getProductSku() { return productSku; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
~~~

### 5.5. Conceptual SQL Schema

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    email VARCHAR(254) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(14,2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    product_sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL
);

CREATE INDEX idx_order_tenant_created
    ON purchase_order(tenant_id, created_at DESC, id DESC);

CREATE INDEX idx_orderline_order
    ON order_line(order_id);
~~~

This is an illustrative mapping/DDL, not a complete migration. Choose temporal types, precision, identity generation, indexes, and domain constraints according to the actual database.

## 6. Entities for Commands: Managed Data Mutations

A payment confirmation use case:

~~~java
@Service
public class PaymentApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void confirmPayment(
            long orderId,
            long authenticatedTenantId) {

        PurchaseOrder order = em.createQuery(
            """
            SELECT o
            FROM PurchaseOrder o
            WHERE o.id = :id
              AND o.tenantId = :tenantId
            """,
            PurchaseOrder.class
        )
        .setParameter("id", orderId)
        .setParameter("tenantId", authenticatedTenantId)
        .getSingleResult();

        order.confirmPayment();
    }
}
~~~

Within an appropriate transaction:

- The entity result can be managed.
- The domain method checks the `PENDING` status before transitioning to `PAID`.
- Dirty checking generates an `UPDATE` at flush/commit.
- `@Version` supports optimistic locking.
- There is no need to call `em.merge(order)` just to save an entity that is still managed.

### 6.1. What If You Use a DTO to Read and Then Update?

~~~java
public record OrderSnapshot(
    Long id,
    OrderStatus status,
    long version
) {}
~~~

When writing:

~~~java
OrderSnapshot snapshot = ...;

snapshot = new OrderSnapshot(
    snapshot.id(),
    OrderStatus.PAID,
    snapshot.version()
);
~~~

the database does not automatically change. DTOs are not dirty-checked. The application must build a separate command/update query and handle concurrency explicitly. That can be a valid choice, but it differs from how JPA managed entities work.

### 6.2. Managed Entities Do Not Automatically Solve Every Risk

The backend still needs to verify payment receipts, enforce tenant boundaries, handle double payments, idempotency, isolation, and events/outbox when external systems are involved. The reason to choose an entity is that it fits the **behavior to be executed**, not because the ORM handles all business rules automatically.

## 7. DTOs for Lists: Reading Only Required Fields

An Order list only needs:

~~~text
ID | Order Number | Status | Total Amount | Customer | Created At
~~~

DTO:

~~~java
package com.example.shop.read;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItem(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    String customerName,
    Instant createdAt
) {}
~~~

JPQL constructor projection:

~~~java
List<OrderListItem> items = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderListItem(
        o.id,
        o.orderNumber,
        o.status,
        o.totalAmount,
        c.displayName,
        o.createdAt
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItem.class
)
.setParameter("tenantId", tenantId)
.setMaxResults(20)
.getResultList();
~~~

The result consists of DTOs, not `PurchaseOrder` entities.

### 7.1. Why Does the Query JOIN Customer?

The screen needs `customerName`. The query joins the to-one association to select `Customer.displayName` instead of lazy-loading `Customer` for each `Order` in Java.

### 7.2. JPQL Uses Java Properties, Not SQL Columns

`o.totalAmount` and `c.displayName` are entity attributes. The JPA provider uses the mapping to select the corresponding SQL columns.

### 7.3. The Constructor Must Be Compatible

`new com.example.shop.read.OrderListItem(...)` requires the class/record to have a constructor matching the parameter count, order, and Java types. If `status` is changed to `String` in the DTO while JPQL returns the `OrderStatus` enum, an appropriate conversion must be designed.

### 7.4. A DTO Projection Is Not a Managed Entity

You cannot call `entityManager.remove(orderListItem)` or expect JPA to persist changes made to a DTO. The read model is decoupled from the persistence lifecycle.

## 8. Is Converting an Entity to a DTO After Reading the Same as Direct Projection?

Two approaches:

**Approach A — Load the entity, then map to a DTO:**

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

List<OrderListItem> items = orders.stream()
    .map(o -> new OrderListItem(
        o.getId(),
        o.getOrderNumber(),
        o.getStatus(),
        o.getTotalAmount(),
        o.getCustomer().getDisplayName(),
        o.getCreatedAt()
    ))
    .toList();
~~~

**Approach B — Query directly into a DTO:**

~~~java
List<OrderListItem> items = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderListItem(
        o.id, o.orderNumber, o.status, o.totalAmount,
        c.displayName, o.createdAt
    )
    FROM PurchaseOrder o JOIN o.customer c
    """,
    OrderListItem.class
).getResultList();
~~~

In Approach A:

- JPA has already materialized the entities.
- The persistence context manages their identity/state accordingly.
- Each `getCustomer()` call may trigger a lazy `SELECT`.
- The initial query may select entity fields that the DTO does not need.

In Approach B:

- The query selects only the fields needed to construct the DTO.
- Neither `PurchaseOrder` nor `Customer` entities need to be materialized for this result.
- There is no lazy `Customer` proxy inside the DTO.
- It can reduce the object graph and network payload.

### 8.1. Mapping After Loading an Entity Still Has Valid Cases

If an entity has already been loaded for a domain command or a detail view has a small graph, mapping to a DTO inside the transaction can be very natural. Do not create a second DTO query solely because of a rigid rule.

### 8.2. MapStruct Does Not Automatically Fix the Fetch Plan

A mapper:

~~~java
@Mapping(target = "customerName",
         source = "customer.displayName")
OrderListItem toDto(PurchaseOrder order);
~~~

still needs to read `order.getCustomer().getDisplayName()`. If `Customer` is not loaded and the context is closed, the mapper may fail; if the context is open, it may trigger N+1 queries.

**Changing the output type does not replace determining what SQL needs to be read.**

## 9. When Are Scalars or Tuples Enough?

If the use case only needs to count orders:

~~~java
Long count = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    """,
    Long.class
)
.setParameter("tenantId", tenantId)
.getSingleResult();
~~~

There is no need for an entity or a separate DTO class to return a single scalar.

If multiple columns are needed internally:

~~~java
List<Tuple> rows = em.createQuery(
    """
    SELECT o.id AS orderId,
           o.orderNumber AS orderNumber,
           o.totalAmount AS total
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    """,
    Tuple.class
)
.setParameter("tenantId", tenantId)
.getResultList();
~~~

Reading:

~~~java
for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    String number = row.get("orderNumber", String.class);
    BigDecimal total = row.get("total", BigDecimal.class);
}
~~~

### 9.1. Advantages of Scalars and Tuples

- No need to materialize an entity graph.
- Convenient for aggregates/reporting.
- Can be used in dynamic queries before shaping a DTO.

### 9.2. Disadvantages

- Tuple aliases are `String`s.
- Changing an alias/type can cause runtime errors.
- Passing `Tuple`/`Object[]` across multiple layers makes code harder to read.

For a long-lived API, a named DTO is usually clearer than an ad-hoc data type.

## 10. Criteria API: Selecting DTOs with `cb.construct`

When there are many optional filters, the Criteria API can build both the `WHERE` clause and the projection.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderListItem> cq =
    cb.createQuery(OrderListItem.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(
    cb.construct(
        OrderListItem.class,
        order.get("id"),
        order.get("orderNumber"),
        order.get("status"),
        order.get("totalAmount"),
        customer.get("displayName"),
        order.get("createdAt")
    )
);

cq.where(
    cb.equal(order.get("tenantId"), tenantId),
    cb.greaterThanOrEqualTo(
        order.get("totalAmount"),
        minimumTotal
    )
);

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<OrderListItem> items =
    em.createQuery(cq)
      .setMaxResults(20)
      .getResultList();
~~~

The result is still a DTO. `Root<PurchaseOrder>` is used to describe the query; it does not mean the result itself must be an entity.

### 10.1. When Criteria Is Appropriate

- Many runtime filters.
- Dynamic `JOIN`/`AND`/`OR` structures.
- Need to reuse filter logic across data and count queries.
- The project uses the static metamodel to reduce `String` path errors.

### 10.2. When JPQL Constructor Expressions Are More Readable

Fixed queries with a few conditions are usually more concise when written directly in JPQL. Do not convert every `SELECT` to Criteria just to return DTOs.

## 11. Fetch Plans When Entities Are Actually Needed

A domain use case needs to read `Customer` to check permissions/conditions. You can request loading `Customer` via JPQL:

~~~java
PurchaseOrder order = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    JOIN FETCH o.customer
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """,
    PurchaseOrder.class
)
.setParameter("id", orderId)
.setParameter("tenantId", tenantId)
.getSingleResult();
~~~

`JOIN FETCH` requests that the association be loaded along with the entity per JPQL semantics, unlike a regular `JOIN` used only for filtering or selecting fields.

### 11.1. EntityGraph

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    WHERE o.id = :id AND o.tenantId = :tenantId
    """,
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setParameter("tenantId", tenantId);
query.setHint("jakarta.persistence.loadgraph", graph);

PurchaseOrder order = query.getSingleResult();
~~~

`jakarta.persistence.fetchgraph` can be used according to fetch graph semantics. The provider may implement this using a `JOIN` or secondary `SELECT`, not necessarily a single SQL statement.

### 11.2. Returning a DTO After Fetching an Entity

A service can:

1. Query the entity with `JOIN FETCH`/`EntityGraph`.
2. Map it to a DTO inside the transaction.
3. Return the DTO for the controller to serialize.

Thus **reading an entity and returning a DTO are not mutually exclusive**. Weigh the cost against direct DTO projection to choose the appropriate approach.

### 11.3. Do Not Change Every Relation to EAGER

Global `EAGER` fetching can load unused associations, increase SQL/row width, and cause N+1 queries via secondary `SELECT`s. Choose the fetch plan per use case.

## 12. N+1 When Reading Entities to Build a List

Code:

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

If each `Customer` has not been loaded yet, the provider may execute:

~~~text
1 SELECT for Orders
N additional SELECTs for Customers
----------------------------
1 + N SQL queries (worst-case scenario)
~~~

This is the **N+1 query problem**. If many `Orders` share the same `Customer` or a cache already holds `Customer`, the number of additional SQL queries may be lower, but you should not design based on that assumption.

### 12.1. Fixes for Lists

- JPQL constructor projection selecting `customer.displayName` via `JOIN`.
- `JOIN FETCH` to-one when the entity is genuinely needed.
- An appropriate `EntityGraph`.
- Provider batch fetching if verified.
- Querying by a set of IDs and mapping in Java.

### 12.2. DTOs Do Not Automatically Fix N+1 If the Mapper Calls Lazy Getters

If you load `List<PurchaseOrder>` and then convert to DTOs, the SQL can still be 1+N. The benefit of direct DTO projection lies in **query selection and result shape**, not in the class name.

## 13. LazyInitializationException and API Boundaries

A common flow:

~~~text
Controller
    |
    v
Service @Transactional
    |
    +-- SELECT Order
    +-- lines remain LAZY
    +-- return PurchaseOrder
    |
    v
Transaction-scoped persistence context ends
    |
    v
JSON serializer calls getLines()
    |
    v
Hibernate LazyInitializationException
~~~

Hibernate throws its specific `org.hibernate.LazyInitializationException` when attempting to initialize a proxy/collection without an active session. Other JPA providers may behave differently.

### 13.1. Why Returning Entity Lists Directly Is Risky

The serializer may traverse getters outside the service scope. Associations may:

- Be unloaded.
- Trigger additional queries when OSIV keeps the context open.
- Contain bidirectional reference cycles.
- Cause the response to grow unexpectedly.
- Contain fields not permitted to be exposed.

### 13.2. Materialized DTOs Resolve the Boundary

If the service returns a pure `OrderListItem` record, the serializer does not need to load `Order.lines` or `Customer`. The output contract is explicit and more independent of the persistence context.

### 13.3. Do Not Use OSIV as a Default Solution

Spring's Open EntityManager in View can keep the `EntityManager` open through serialization, allowing lazy access to sometimes succeed. However, N+1 queries can shift from the service into the controller/serializer; SQL can run after the business transaction, making latency unpredictable. Some applications intentionally use OSIV, but APIs with clear DTO/fetch boundaries are generally easier to control.

### 13.4. Do Not Return an Empty List When Lazy Loading Fails

"Collection not loaded" does not mean "database has no rows." Catching the exception and returning `List.of()` corrupts business semantics.

## 14. Order Details with Lines: Building DTOs in the Service

DTOs:

~~~java
package com.example.shop.read;

public record OrderLineView(
    Long id,
    String productSku,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetailsView(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    String customerName,
    List<OrderLineView> lines
) {}
~~~

A service can fetch an `Order` with `Customer` and `Lines`:

~~~java
@Transactional(readOnly = true)
public OrderDetailsView getDetails(
        long tenantId, long orderId) {

    PurchaseOrder order = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN FETCH o.customer
        LEFT JOIN FETCH o.lines
        WHERE o.id = :id
          AND o.tenantId = :tenantId
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .setParameter("tenantId", tenantId)
    .getSingleResult();

    List<OrderLineView> lines = order.getLines().stream()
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
        order.getStatus(),
        order.getTotalAmount(),
        order.getCustomer().getDisplayName(),
        List.copyOf(lines)
    );
}
~~~

### 14.1. Why This Works Well for a Single Order

The query fetches a single parent by ID, not 20 or 200 parents requiring pagination. For small/medium collections, fetching a single `Order` and converting to a DTO inside the transaction can be straightforward.

### 14.2. When You Should Not Fetch All Lines

If an `Order` has tens of thousands of `Lines`, a collection fetch query can consume excessive memory/traffic. You can paginate `Lines` or use two separate projection queries.

### 14.3. Nested Associations Need Explicit Fetching

If `OrderLine` has a `LAZY` `Product product` and the DTO needs `Product.name`, fetching only `o.lines` does not guarantee `Product` is loaded. You must identify all paths accessed by the mapper.

## 15. Detail DTO via Two Projection Queries

Another option is not to materialize the `PurchaseOrder` entity.

Header DTO:

~~~java
public record OrderHeaderView(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    String customerName
) {}
~~~

Header query:

~~~java
OrderHeaderView header = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderHeaderView(
        o.id, o.orderNumber, o.status,
        o.totalAmount, c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """,
    OrderHeaderView.class
)
.setParameter("id", orderId)
.setParameter("tenantId", tenantId)
.getSingleResult();
~~~

Lines query:

~~~java
List<OrderLineView> lines = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderLineView(
        l.id, l.productSku, l.quantity, l.unitPrice
    )
    FROM OrderLine l
    WHERE l.order.id = :orderId
      AND l.order.tenantId = :tenantId
    ORDER BY l.id
    """,
    OrderLineView.class
)
.setParameter("orderId", orderId)
.setParameter("tenantId", tenantId)
.getResultList();
~~~

Assemble:

~~~java
OrderDetailsView details = new OrderDetailsView(
    header.id(),
    header.orderNumber(),
    header.status(),
    header.totalAmount(),
    header.customerName(),
    List.copyOf(lines)
);
~~~

### 15.1. Advantages

- Selects only the required columns.
- Does not create managed entities for a read-only screen.
- No lazy collections inside the DTO.
- Does not multiply parent columns by the number of `Lines` like a flat `JOIN`.
- Allows limiting or paginating `Lines` separately if needed.

### 15.2. Disadvantages

- Two DB round trips instead of one.
- Code must assemble the two pieces of data.
- Two `SELECT`s may observe different states under concurrent writes depending on isolation.
- Must handle header not found or zero `Lines`.

There is no guarantee that "two queries are always slower than one JOIN query"; a SQL join can transfer substantial duplicated data. Measure against your workload.

## 16. Why Does SELECT JOIN To-Many Not Automatically Build Nested DTOs?

Suppose an `Order` has three `Lines`:

~~~text
Order 101 | Line 501
Order 101 | Line 502
Order 101 | Line 503
~~~

A query:

~~~jpql
SELECT o.id, o.orderNumber, l.id, l.productSku
FROM PurchaseOrder o
LEFT JOIN o.lines l
WHERE o.id = :id
~~~

returns three SQL/result rows. A JPQL constructor expression produces one result per row and **does not automatically group** into an `OrderDetailsView` containing a `List<OrderLineView>`.

You can:

1. Fetch the entity graph and map the collection in the service.
2. Use a header DTO + lines DTO query and assemble them.
3. Fetch flat DTO rows and group by `orderId` in Java.

If using option 3, you must handle repeated parent data, `NULL` rows when there are no children, and ordering.

## 17. Pagination: Do Not Load All and Slice in Java

Avoid:

~~~java
List<PurchaseOrder> all = repository.findAll();

List<OrderListItem> pageItems = all.stream()
    .skip((long) page * size)
    .limit(size)
    .map(this::toDto)
    .toList();
~~~

on large tables, because:

- `findAll()` may load all `Orders`.
- Many managed entities consume memory.
- The mapper may generate N+1 queries.
- The database does not limit rows; Java only slices after the data is loaded.
- SQL order may be non-deterministic.
- Users may request a page with a very large offset.

**Push limit/offset or keyset into the database query rather than paging an entire `List` in memory.**

## 18. Plain JPA: DTO Projection with OFFSET Pagination

~~~java
public List<OrderListItem> pageOrders(
        EntityManager em,
        long tenantId,
        int page,
        int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException(
            "Invalid pagination"
        );
    }

    int offset = Math.multiplyExact(page, size);

    TypedQuery<OrderListItem> query = em.createQuery(
        """
        SELECT new com.example.shop.read.OrderListItem(
            o.id, o.orderNumber, o.status, o.totalAmount,
            c.displayName, o.createdAt
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderListItem.class
    );

    return query
        .setParameter("tenantId", tenantId)
        .setFirstResult(offset)
        .setMaxResults(size)
        .getResultList();
}
~~~

### 18.1. Notes on Offset and Size

- Page index in the example is 0-based.
- `setFirstResult` takes the number of rows to skip.
- `setMaxResults` limits the number of rows.
- `Math.multiplyExact` detects `int` overflow when computing offset.
- Cap page size to protect memory and the DB.

### 18.2. Deterministic ORDER BY

~~~jpql
ORDER BY o.createdAt DESC, o.id DESC
~~~

If sorting only by `createdAt`, multiple `Orders` may share the same timestamp and their relative order is undefined. Using ID as a tie-breaker makes paging deterministic over static data.

Concurrent inserts/updates can still cause offset pages to shift. Do not promise that offset pagination guarantees a consistent snapshot across multiple requests.

### 18.3. Whitelist Sort Fields

Do not concatenate arbitrary client-supplied field names into JPQL:

~~~java
"ORDER BY o." + requestedField
~~~

Map a server-side enum to allowed attributes. `setParameter` cannot be used to bind field names or `ASC`/`DESC` keywords.

## 19. COUNT Queries and Total Page Count

If the UI displays:

~~~text
Page 1/618
Total 12,345 orders
~~~

a `COUNT` query matching the filter is required.

~~~java
Long total = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    """,
    Long.class
)
.setParameter("tenantId", tenantId)
.getSingleResult();
~~~

**The data query and count query must share the same filter semantics and authorization scope.** If the data query reads only tenant 7 while `COUNT` counts the entire system, the UI will be wrong and tenant data may leak.

### 19.1. COUNT with To-Many JOIN

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productSku = :sku
~~~

may double-count an `Order` if it has two `Lines` with the same SKU. If unique `Orders` are needed:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productSku = :sku
~~~

Or use `EXISTS`:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.productSku = :sku
)
~~~

### 19.2. COUNT Queries Should Not Fetch Collections

If the data query has a fetch join, the count query does not need/may not be allowed to fetch associations when the result is `Long`. Separate filter logic from selection/fetch/pagination.

### 19.3. COUNT Can Be Expensive

On tables with millions of rows, an exact `COUNT` with complex filters can be slow. If the UI only needs to know whether a next page exists, consider using `Slice` instead of `Page`.

## 20. Page and Slice in Spring Data

`Page<T>`, `Slice<T>`, and `Pageable` belong to **Spring Data**, not the standard JPA API.

| Type | Contents | When to Use |
|---|---|---|
| `List<T>` | Elements | No page metadata needed |
| `Page<T>` | Content + `totalElements`/`totalPages` + metadata | UI with page numbers |
| `Slice<T>` | Content + whether a next page exists | Infinite scroll |
| `Window<T>` | Window/scrolling abstraction depending on Spring Data version | Cursor/keyset |
| DTO chunk | Data in small batches | Export or batch reads |

### 20.1. Page Requires a Total Count

Spring Data may execute a `COUNT` or optimize it in certain scenarios; do not assume every `Page` always runs exactly two SQL queries without inspecting the implementation/queries.

### 20.2. Slice Can Avoid COUNT

A common technique to determine `hasNext` is reading `size + 1` elements and returning at most `size`. How Spring Data executes this can vary by repository/query method.

### 20.3. Choose by UI Contract, Not Framework Default

If the application only has a "Load more" button, a total `COUNT` may be unnecessary. If users need to jump directly to page 20 and see the total count, `Page` is usually appropriate.

## 21. Spring Data: Page DTO with JPQL @Query

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            SELECT new com.example.shop.read.OrderListItem(
                o.id,
                o.orderNumber,
                o.status,
                o.totalAmount,
                c.displayName,
                o.createdAt
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.tenantId = :tenantId
            """,
        countQuery = """
            SELECT COUNT(o)
            FROM PurchaseOrder o
            WHERE o.tenantId = :tenantId
            """
    )
    Page<OrderListItem> findListPage(
        @Param("tenantId") Long tenantId,
        Pageable pageable
    );
}
~~~

Service:

~~~java
public Page<OrderListItem> list(
        long authenticatedTenantId,
        int page,
        int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid page");
    }

    Pageable pageable = PageRequest.of(
        page,
        size,
        Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id")
        )
    );

    return repository.findListPage(
        authenticatedTenantId,
        pageable
    );
}
~~~

### 21.1. Why Declare countQuery?

With custom JPQL constructor projections/`JOIN`s, framework count query derivation may hit limitations. An explicit `countQuery` keeps semantics clear and easy to test.

### 21.2. Pageable Sort

When combining a custom query with `Pageable.Sort`, how the framework appends `ORDER BY` depends on Spring Data version/query syntax. Inspect the generated JPQL/SQL and whitelist fields.

If the query already has a fixed `ORDER BY`, pass a `PageRequest` without dynamic sort to avoid duplicates or conflicts.

### 21.3. Do Not Use Page Constructor DTO with To-Many JOIN While Forgetting Row Multiplication

Spring Data does not automatically group DTO rows into parents with a `List` of children. If a query produces one DTO per `Line`, paging counts query rows. This is a cardinality issue, not solved merely by returning `Page<DTO>`.

## 22. Spring Data Interface Projections

An interface projection:

~~~java
public interface OrderSummaryProjection {
    Long getId();
    String getOrderNumber();
    BigDecimal getTotalAmount();
    String getCustomerName();
}
~~~

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        SELECT
            o.id AS id,
            o.orderNumber AS orderNumber,
            o.totalAmount AS totalAmount,
            c.displayName AS customerName
        FROM PurchaseOrder o
        JOIN o.customer c
        WHERE o.tenantId = :tenantId
        ORDER BY o.createdAt DESC, o.id DESC
        """)
    List<OrderSummaryProjection> findSummaries(
        @Param("tenantId") Long tenantId
    );
}
~~~

Spring Data can create proxies implementing the projection interface backed by alias/tuple data, depending on the implementation.

### 22.1. Benefits

- Getters serve as the read contract.
- No DTO constructor needed for a simple set of scalars.
- Can combine with Spring Data pagination when appropriate.
- Closed projections can sometimes help the framework optimize selected fields.

### 22.2. Things to Watch

- Aliases must match getters/properties.
- Nested projections may cause the provider to `JOIN`/load more data than expected.
- Open projections using SpEL/computed getters can hinder column pruning.
- Dynamic projections and query rewriting depend on the Spring Data version.
- Projection interfaces do not automatically turn nested entities into pure value DTOs.

Do not assume interface projections are always faster than record DTOs. Inspect the actual SQL.

## 23. Nested Projections and DTOs with Collections

Example:

~~~java
public interface OrderWithCustomerProjection {
    Long getId();
    CustomerNameProjection getCustomer();
}

public interface CustomerNameProjection {
    String getDisplayName();
}
~~~

Nested projections are convenient, but query execution depends on the provider/framework. If strict optimization is required, a flat DTO with `customerName` and explicit JPQL is easier to analyze.

Specifically avoid:

~~~java
public interface OrderBadProjection {
    List<OrderLine> getLines();
}
~~~

because it may still depend on entities/persistent collections. Merely switching to an interface does not guarantee the API layer is completely decoupled from JPA.

## 24. Paginating Parents with To-Many Children

Suppose the UI needs 20 `Orders`, **each with its list of `Lines`**.

A query:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.tenantId = :tenantId
ORDER BY o.createdAt DESC, o.id DESC
~~~

combined with `setMaxResults(20)` carries risks:

- SQL `JOIN` multiplies parent rows by the number of `Lines`.
- Limiting SQL rows in the DB does not equate to limiting 20 `Order` roots.
- The provider may have to paginate in memory or emit a warning.
- Wide collection joins can transfer very large amounts of data.
- `DISTINCT` does not automatically solve all paging issues.

### 24.1. Page IDs First Strategy

Step 1: select the exact root IDs in the page.

~~~java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("tenantId", tenantId)
.setFirstResult(Math.multiplyExact(page, size))
.setMaxResults(size)
.getResultList();
~~~

If `ids` is empty, return an empty page.

### 24.2. Step 2: Header DTOs for the Set of IDs

~~~java
List<OrderListItem> headers = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderListItem(
        o.id, o.orderNumber, o.status, o.totalAmount,
        c.displayName, o.createdAt
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.tenantId = :tenantId
      AND o.id IN :ids
    """,
    OrderListItem.class
)
.setParameter("tenantId", tenantId)
.setParameter("ids", ids)
.getResultList();
~~~

### 24.3. Step 3: Lines for All IDs in One Query

DTO:

~~~java
public record OrderLineRow(
    Long orderId,
    Long lineId,
    String productSku,
    int quantity
) {}
~~~

Query:

~~~java
List<OrderLineRow> lineRows = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderLineRow(
        o.id, l.id, l.productSku, l.quantity
    )
    FROM OrderLine l
    JOIN l.order o
    WHERE o.tenantId = :tenantId
      AND o.id IN :ids
    ORDER BY o.id, l.id
    """,
    OrderLineRow.class
)
.setParameter("tenantId", tenantId)
.setParameter("ids", ids)
.getResultList();
~~~

### 24.4. Step 4: Group and Preserve Page Order

~~~java
Map<Long, List<OrderLineRow>> linesByOrder =
    lineRows.stream().collect(
        Collectors.groupingBy(
            OrderLineRow::orderId
        )
    );

Map<Long, OrderListItem> headerById =
    headers.stream().collect(
        Collectors.toMap(
            OrderListItem::id,
            Function.identity()
        )
    );

List<OrderPageItem> items = ids.stream()
    .filter(headerById::containsKey)
    .map(id -> new OrderPageItem(
        headerById.get(id),
        List.copyOf(
            linesByOrder.getOrDefault(id, List.of())
        )
    ))
    .toList();
~~~

Wrapper:

~~~java
public record OrderPageItem(
    OrderListItem header,
    List<OrderLineRow> lines
) {}
~~~

### 24.5. Why Restore the Order?

`WHERE o.id IN :ids` does not guarantee the database returns rows in the order of the `ids` list. Page order is determined by the IDs query; code must use it to re-order headers/children.

### 24.6. Concurrent Delete/Update Cases

An `Order` selected in the IDs step might be deleted or modified before the headers query runs. `filter(headerById::containsKey)` illustrates a policy of skipping disappeared `Orders`; the system may choose to retry or use a snapshot transaction if strict consistency is needed.

### 24.7. Do Not Load Unbounded Collections

If each `Order` has tens of thousands of `Lines`, even a batch query can be huge. The UI may only need the line count or the 5 most recent `Lines`; design the contract and child pagination separately.

## 25. When Only Child Counts Are Needed: Do Not Load the Collection

The list screen only displays:

~~~text
Order | Total Amount | Line Count
~~~

You can run an aggregate query:

~~~java
public record OrderLineCountView(
    Long id,
    String orderNumber,
    Long lineCount
) {}
~~~

~~~java
List<OrderLineCountView> rows = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderLineCountView(
        o.id, o.orderNumber, COUNT(l)
    )
    FROM PurchaseOrder o
    LEFT JOIN o.lines l
    WHERE o.tenantId = :tenantId
    GROUP BY o.id, o.orderNumber
    ORDER BY o.id DESC
    """,
    OrderLineCountView.class
)
.setParameter("tenantId", tenantId)
.setMaxResults(20)
.getResultList();
~~~

`COUNT(l)` is computed on the database and returns `Long`. There is no need to load every `OrderLine` just to call `lines.size()`.

### 25.1. Joining Multiple Collections Can Distort Counts

If you also join `Payments`, each `Line` can be multiplied by the number of `Payments`. Then `COUNT(l)` may overcount; consider `COUNT(DISTINCT ...)`, subqueries, or separate aggregate queries.

### 25.2. GROUP BY and Pagination

A `GROUP BY` page query needs a corresponding `COUNT` that computes the total number of **`Order` groups**, not total rows after `JOIN`. Do not use `COUNT(*)` in another query and assume it equals `totalGroups` if the semantics do not match.

## 26. OFFSET and Keyset Pagination

DTO projections do not have to be paired with `OFFSET`. Keyset/cursor pagination can be used when deep traversal is needed.

### 26.1. OFFSET

Illustrative SQL:

~~~sql
SELECT ...
FROM purchase_order
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
~~~

The database may need to skip many rows to return the last 20 rows, depending on the index/plan.

### 26.2. Keyset with Descending Sort

Suppose the cursor at the end of the previous page is:

~~~text
createdAt = 2026-11-01T10:00:00Z
id = 500
~~~

JPQL for the next page:

~~~jpql
SELECT new com.example.shop.read.OrderListItem(
    o.id, o.orderNumber, o.status, o.totalAmount,
    c.displayName, o.createdAt
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.tenantId = :tenantId
  AND (
      o.createdAt < :cursorTime
      OR (
          o.createdAt = :cursorTime
          AND o.id < :cursorId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
~~~

Binding:

~~~java
query.setParameter("tenantId", tenantId);
query.setParameter("cursorTime", cursorTime);
query.setParameter("cursorId", cursorId);
query.setMaxResults(size);
~~~

### 26.3. Benefits and Limitations

- Can avoid deep `OFFSET`s.
- Requires a deterministic sort with a unique tie-breaker key.
- The cursor must contain all sort keys.
- If sorting by multiple fields/`NULL`s/mixed `ASC`-`DESC`, the cursor condition becomes more complex.
- Concurrent updates to sort fields can cause items to shift position.
- Not convenient for "jumping directly to page 250" without a corresponding anchor.
- Indexes must support the filter/order.
- The cursor must never replace server-side access checks.

Keyset and DTO are two orthogonal design dimensions: keyset chooses **which set of rows**, while DTO chooses **the result shape**.

## 27. Read-Only Transactions and DTOs

In Spring:

~~~java
@Transactional(readOnly = true)
public List<OrderListItem> listOrders(...) {
    // Query projection
}
~~~

`readOnly = true` is a framework transaction hint/configuration whose optimization effects depend on the provider. It does not automatically turn an entity into a DTO, nor is it a security barrier replacing database write permissions.

### 27.1. An Entity in a Read-Only Transaction Is Still an Entity

If a query returns `PurchaseOrder`, it still has mappings, identity, and lazy associations; depending on the provider, read-only may reduce dirty-checking overhead, but it does not turn it into a value object.

### 27.2. Materialized DTOs Usually Do Not Need a Context Afterward

If the service returns a record containing only `String`, `BigDecimal`, `Instant`, and initialized DTO `List`s, the controller can serialize after the transaction without loading additional data.

### 27.3. Transactions and Consistency of Multiple SELECTs

If a detail DTO is built from two SQL queries, they may observe data at two different points in time under certain isolation levels. DTOs do not guarantee snapshot consistency. For business cases requiring strict snapshots, design appropriate transactions/isolation.

## 28. First-Level Cache, Second-Level Cache, and Memory

Managed entities are typically tracked by the persistence context to support the identity map, dirty checking, and lazy associations. Holding hundreds of thousands of entities in a single transaction can significantly increase memory usage.

DTO projections generally do not require persistence-context metadata for each result. However, a `List` holding millions of DTOs still consumes substantial RAM.

### 28.1. When Caching Benefits Entities

If an entity is already managed in the current context, calling `em.find` again for the same ID may avoid issuing a new `SELECT`. For command logic needing the same identity, this is an important benefit.

### 28.2. Do Not Compare Performance Only on a Warm Cache

Benchmarking an entity query on a warm cache against a DTO query on a cold cache is unfair. Measure multiple scenarios and inspect the actual SQL and objects.

### 28.3. Second-Level Cache vs Query Cache

A second-level entity cache can assist entity reads if configured on the provider. DTO results may be cached via separate query caches or application caches, but they are not automatically entity entries in the persistence cache. Exact behavior depends on the provider.

## 29. Security When Designing DTOs and Entity Outputs

`Customer` may contain email, phone number, address, internal notes, or compliance information. The `Order` list screen only needs the display name.

If the raw `Customer` entity is returned and the JSON serializer traverses all getters, the API may accidentally expose out-of-contract data when mappings change.

A DTO:

~~~java
public record CustomerDisplayView(
    Long id,
    String displayName
) {}
~~~

restricts the fields sent.

### 29.1. Projection Does Not Automatically Replace Authorization

DTO queries must still filter:

~~~jpql
WHERE o.tenantId = :authenticatedTenantId
~~~

The tenant ID must come from the server-side security context, not a client-asserted ID.

### 29.2. COUNT Is Also Sensitive Information

If the data query returns `Orders` for the current tenant while the `COUNT` query counts the whole system, `totalElements` can leak statistics of other tenants. Apply the same permission scope across data, count, and child queries.

### 29.3. API DTOs Need Intentional Versioning

Changing an entity field should not automatically alter JSON output. DTOs create a boundary to manage compatibility when an API serves multiple clients.

## 30. DTO Snapshots Are Not Authoritative State for Updates

A DTO read from the database is a **snapshot at the time of the query**.

~~~java
public record InventoryView(
    Long productId,
    int availableQuantity,
    Instant observedAt
) {}
~~~

If a user sees `availableQuantity=5`, that does not guarantee 5 units remain available when the user places an order 10 seconds later.

The command service must re-verify invariants under an appropriate transaction and locking strategy.

### 30.1. Read Models and Write Models Can Differ

An application can use:

~~~text
GET /orders      -> DTO projection/page
GET /orders/{id} -> OrderDetailsView
POST /orders/{id}/pay -> load managed PurchaseOrder
~~~

This separates read and write responsibilities. You do not need to implement full event sourcing or complex CQRS to use DTOs for queries.

### 30.2. Do Not Blindly Map DTOs Back

If a client sends a DTO containing only ID and status, copying all missing fields as `null` onto a managed entity can cause data loss. Command DTOs should express **intent** (`ConfirmPaymentCommand`, `ChangeShippingAddressCommand`), rather than partial entity snapshots.

## 31. Native SQL Reports Should Still Return DTOs

A report may require specialized SQL:

~~~sql
SELECT
    o.status AS status,
    COUNT(*) AS order_count,
    SUM(o.total_amount) AS total_amount
FROM purchase_order o
WHERE o.tenant_id = ?
GROUP BY o.status
ORDER BY o.status;
~~~

DTO:

~~~java
public record OrderStatusReport(
    String status,
    long orderCount,
    BigDecimal totalAmount
) {}
~~~

It can be mapped from `Object[]`, `Tuple`/provider mappings, or `@SqlResultSetMapping` with `@ConstructorResult`.

~~~java
List<OrderStatusReport> reports = new ArrayList<>();

for (Object result : nativeQuery.getResultList()) {
    Object[] row = (Object[]) result;

    reports.add(new OrderStatusReport(
        (String) row[0],
        ((Number) row[1]).longValue(),
        (BigDecimal) row[2]
    ));
}
~~~

Numeric types returned by native SQL/JDBC can depend on the driver/provider, so verify them before hard casting.

**Do not create a fake entity for `GROUP BY` results just to have a return class type.** DTOs/aggregate results are much more appropriate.

## 32. Large Exports: Chunked DTOs Instead of Holding All Entities

Suppose you need to export one million `Orders` to CSV. Loading all entities into one `List` and then rendering easily spikes memory.

A generally suitable design:

1. Select only the export columns via projection.
2. Read in small batches.
3. Write each batch to the output.
4. Do not retain prior batches in RAM.
5. Use ID-based keyset or an appropriate cursor.
6. Manage transaction/connection/stream lifecycles.
7. Choose a consistency policy for concurrently changing data.

DTO:

~~~java
public record OrderExportRow(
    Long id,
    String orderNumber,
    BigDecimal totalAmount
) {}
~~~

Reading by keyset:

~~~java
Long lastId = 0L;
int batchSize = 500;

while (true) {

    List<OrderExportRow> batch = em.createQuery(
        """
        SELECT new com.example.shop.read.OrderExportRow(
            o.id, o.orderNumber, o.totalAmount
        )
        FROM PurchaseOrder o
        WHERE o.tenantId = :tenantId
          AND o.id > :lastId
        ORDER BY o.id ASC
        """,
        OrderExportRow.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("lastId", lastId)
    .setMaxResults(batchSize)
    .getResultList();

    if (batch.isEmpty()) {
        break;
    }

    for (OrderExportRow row : batch) {
        csvWriter.write(row);
    }

    lastId = batch.get(batch.size() - 1).id();
}
~~~

This is pseudocode for the workflow; the application must define transaction boundaries and checkpoints. If data is inserted/deleted during export, the result set may shift; snapshot consistency must be designed when needed.

### 32.1. A Stream Is Not Necessarily a True Cursor

`getResultStream()` can be implemented in various ways by providers. Do not assume every stream avoids buffering all data or closes the `ResultSet` properly on its own. Avoid returning streams tied to the `EntityManager` outside the transaction scope.

### 32.2. DTOs Do Not Solve Memory If You Still Accumulate All DTOs

Projection reduces row width and result management overhead; **chunking** is what prevents holding one million result objects in RAM.

## 33. Testing Entity vs DTO Choices

Tests should verify both semantics and query behavior.

### 33.1. Fixture

~~~text
Tenant 7:
  Order 101: Customer A, 2 Lines, total 200000
  Order 102: Customer B, 0 Lines, total 300000
  Order 103: Customer A, 4 Lines, total 500000

Tenant 8:
  Order 201: Customer C, 1 Line, total 900000
~~~

### 33.2. Testing DTO Lists

- Are the fields and types accurate?
- Is tenant 8 filtered out of tenant 7's list?
- Is the ordering by `createdAt DESC, id DESC` correct?
- Does page size 2 return at most 2 root `Orders`?
- Does `COUNT` count only tenant 7?
- Is `Customer.email` exposed?

### 33.3. Testing Details

- Does Order 101 have exactly 2 `Lines`?
- Does Order 102 have an empty `Lines` `List`?
- Do header/child joins avoid dropping parents without `Lines`?
- Are wrong tenant/IDs handled per the security contract?
- Can the DTO returned from the service be read without a persistence context?

### 33.4. Testing Outside Service Transactions

If a test method itself is annotated with `@Transactional` wrapping serialization as well, it can mask lazy-loading errors that occur in production. Test HTTP or service boundaries with transactions genuinely closed and OSIV configured as in production.

### 33.5. Testing for N+1

With Hibernate, you can use statistics/SQL logging in integration tests. Read 1, 20, and 100 `Orders` to observe how the SQL count scales. Do not assert JSON correctness solely on a 1-Order fixture.

### 33.6. Testing Count Duplicates

An `Order` has two `Lines` with the same SKU. When filtering by SKU, `totalElements` must be 1 `Order`, not 2 SQL JOIN rows.

### 33.7. Testing Entity Commands and Versions

After calling `confirmPayment`, commit and read with a fresh `EntityManager`. Test that the status is correct and optimistic locking detects stale versions per provider contract.

### 33.8. Testing Against the Target Database

H2 can differ from PostgreSQL/MySQL/Oracle in temporal types, SQL pagination, `NULL` ordering, collation, query plans, and constraints. Important queries should be verified on the real or closely matching DB/dialect.

## 34. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| API returns entity and fails with `LazyInitializationException` | Serializer reads `LAZY` after context closes | Build DTO in service and fetch properly |
| Switched response to DTO but query is still slow | Still querying large entity graph and mapping | Direct projection |
| 100 Orders produce 101 SELECTs | N+1 lazy `Customer` | JOIN/projection/to-one fetch |
| `Page<Entity>` JSON is too large | Serializer traverses relations | Page DTO |
| To-many page drops/duplicates Orders | `JOIN FETCH` collection with `OFFSET` | Page IDs then fetch/group children |
| `COUNT` exceeds number of Orders | To-many `JOIN` multiplies roots | `DISTINCT`/`EXISTS` |
| DTO constructor error | Wrong FQN/constructor arg types/order | Align `SELECT` and DTO |
| Interface projection field is null | Alias/getter mismatch | Check aliases/framework |
| DTO contains entity | Lazy context not separated | Hold only values/child DTOs |
| Modifying DTO does not update DB | DTO is not managed | Command + managed entity |
| `@Transactional` service still throws lazy error | Mapping/serialization runs after return | Map inside boundary |
| Spring test passes but production fails | Test keeps transaction or OSIV open | Test outside boundary |
| Deep `OFFSET` is slow | DB skips many rows | Keyset/cursor |
| Page sort is unstable | Missing unique tie-breaker | `ORDER BY field, id` |
| DTO leaks another tenant's data | Query lacks permission predicate | Scope data/count/children |
| Export uses too much heap | Loads all rows at once | Chunked/keyset DTOs |
| Aggregate DTO reads wrong `COUNT` | Duplicate JOINs or type mapping | `COUNT DISTINCT` and verify result types |
| `EntityGraph` still runs many SELECTs | Provider fetch strategy differs from expectation | Observe SQL |
| Read-only transaction still returns entity | Read-only does not turn it into a DTO | Separate output contract |
| UI needs Line count but query loads Lines | Using collection instead of `COUNT` | Aggregate DTO |
| Client sends stale DTO and overwrites data | No version/invariant check | Managed command and concurrency |

## 35. Practice Exercises

### Exercise 1. Customer List

Need to return 50 `Customers`, each with only `id` and `displayName`.

**Question:** Entity or DTO?

**Answer:** A DTO projection is usually appropriate; no need to load `email` or managed state.

### Exercise 2. Paying an Order

Service must transition status from `PENDING` to `PAID` and use `@Version`.

**Answer:** A managed entity with a transaction and domain method is usually appropriate; a read DTO is not automatically dirty-checked.

### Exercise 3. Entity to DTO After findAll

~~~java
repository.findAll().stream()
    .map(this::toDto)
    .toList();
~~~

**Question:** Does this guarantee minimal SQL and memory?

**Answer:** No; it loads all entities, the mapper may trigger N+1 queries, and there is no DB pagination.

### Exercise 4. Constructor Expression

~~~jpql
SELECT new com.example.shop.read.OrderListItem(...)
FROM PurchaseOrder o
~~~

**Question:** Is the result a managed `PurchaseOrder`?

**Answer:** No; the result consists of DTO constructor instances, not dirty-checked by JPA.

### Exercise 5. Wrong Tenant in COUNT

Data query filters `tenantId=7`, but `COUNT` does not filter by tenant.

**Answer:** Wrong page count and risk of leaking other tenants' statistics. Count must apply the same authorization scope.

### Exercise 6. N+1

100 `Order` entities read `Customer.name` inside a loop.

**Answer:** Can generate 1+N SQL queries. Use a projection `JOIN` or an appropriate to-one fetch.

### Exercise 7. Lazy Loading in Controller

Service returns `Order` entity, and serializer reads `getLines()` after the context closes.

**Answer:** May throw Hibernate `LazyInitializationException`. Build the DTO inside the service and load data before the boundary.

### Exercise 8. To-Many Projection

`JOIN OrderLine` yields 5 rows for one `Order`. Does it automatically build a DTO with a `List` of 5 `Lines`?

**Answer:** No. You need to group results, query header/lines separately, or fetch the entity + mapper.

### Exercise 9. Fetch Join + Page

Using `LEFT JOIN FETCH o.lines` with `setMaxResults(20)`.

**Answer:** Risk of paginating over rows instead of `Order` roots. Paging IDs and then loading children is one approach.

### Exercise 10. Page vs Slice

Infinite scroll only needs to know if there is a next page.

**Answer:** `Slice` or fetching `size+1` rows can avoid an exact `COUNT`; use `Page` if total count is needed.

### Exercise 11. Tie-Breaker

Two `Orders` have the same `createdAt`.

**Answer:** Add ID to sort for deterministic order: `ORDER BY createdAt DESC, id DESC`.

### Exercise 12. Keyset

Need to traverse one million `Orders` where `OFFSET` is too deep.

**Answer:** Cursor consisting of `createdAt` and `id`, `WHERE` after cursor matching the sort order, and an appropriate index.

### Exercise 13. Interface Projection

`getCustomerName()` is always null.

**Answer:** Check the SQL/JPQL alias `customerName`, the getter, and the Spring Data version.

### Exercise 14. DTO Wrapping an Entity

~~~java
public record OrderDto(PurchaseOrder order) {}
~~~

**Answer:** Not decoupled from JPA; the entity/proxy is still accessed by the serializer. Use value/child DTO fields.

### Exercise 15. Exporting 2 Million Orders

**Answer:** Chunked/keyset DTO projections written sequentially, without loading all entities/DTOs into a `List`.

### Exercise 16. Optimistic Version

Client read `version=4`, DB is now at `version=5`.

**Answer:** The command must verify state/version within a transaction and rely on JPA optimistic locking or conditional update for protection, rather than trusting a stale DTO snapshot.

### Exercise 17. Security

DTO has only a few fields, but the query lacks a tenant filter.

**Answer:** DTOs are not authorization. Server-side scope must be present in every data, count, and child query.

### Exercise 18. Aggregates

UI only needs the number of `Lines`.

**Answer:** A `COUNT`/aggregate projection can be better than loading `List<OrderLine>`.

### Exercise 19. Read-Only

Does `@Transactional(readOnly=true)` convert an entity into a DTO?

**Answer:** No. It configures the transaction/framework; it does not remove mappings or lazy associations.

### Exercise 20. Two SELECTs for Detail

Header and `Lines` are read via two queries.

**Answer:** Adds a round trip and can observe different snapshots under some isolation levels; choose an appropriate consistency contract.

## 36. Decision-Making Process

### Step 1. Identify the Action After Reading

Do you need to mutate the database using domain methods? If yes, a managed entity is usually appropriate. If only presenting data, start with a projection DTO.

### Step 2. Write the Output Contract

List the exact fields needed by the UI/API/report. Do not select the entire graph out of habit.

### Step 3. Determine Cardinality

- Single root or multiple roots?
- Are there to-one associations?
- Are there to-many collections?
- Multiple collections simultaneously?
- `GROUP BY`/aggregate query?
- How many rows in the worst case?

### Step 4. Choose the Query Shape

- Managed entity + fetch plan for commands.
- JPQL/Criteria DTO constructor for lists.
- Detail DTO from entity graph or two projection queries.
- Aggregate DTO/`COUNT`/`SUM` for reports.
- Chunk/keyset DTO for exports.

### Step 5. Choose Pagination

- `OFFSET` + stable sort when suitable.
- `Page` if `COUNT` is needed.
- `Slice` if only next page is needed.
- Keyset/cursor for deep scrolling/high volume.
- Page IDs before loading to-many children.

### Step 6. Place Transaction Boundaries

Perform entity-to-DTO mapping inside the service while the context is still valid; do not let controllers/serializers trigger lazy loads.

### Step 7. Apply Security

Tenant and authorization predicates must be inside the queries or an equivalently verified mechanism, including `COUNT` and secondary queries.

### Step 8. Test Correctness and Performance

Measure SQL count, row width, latency, memory, N+1, `COUNT` duplicates, sort/paging boundaries, and test DTOs after the context closes.

### Step 9. Adapt When Requirements Change

If the UI needs `Customer.region` or `Line` count, update the DTO and query intentionally. Do not enable global `EAGER` fetching just to make a new screen work.

## 37. Summary

~~~text
                   DATA READ REQUEST
                             |
                             v
             Mutate domain state after reading?
                     /              \
                   Yes              No
                   |                 |
                   v                 v
              Managed entity      DTO / projection
              + domain method         |
              + @Version              |
              + transaction           v
                   |           Single root or multiple?
                   |              /         \
                   |        Single root     List
                   |            |             |
                   |            v             v
                   |        Detail DTO     Page/Slice DTO
                   |        + children     + stable sort
                   |        if needed      + COUNT if needed
                   |            |             |
                   +------------+-------------+
                                |
                                v
                   Use-case-driven fetch/selection
                                |
                                v
                  Verify N+1, to-many JOIN,
                  boundaries, tenant & pagination
                                |
                                v
                      Test SQL + real data
~~~

Key takeaways:

1. **Entities fit when managed state, domain methods, dirty checking, and optimistic locking are needed.**
2. **DTO projections fit lists, read-only APIs, and reports needing only a subset of columns.**
3. **Loading an entity and then mapping to a DTO is not equivalent to direct projection** in terms of data fetched and N+1 queries.
4. **A DTO is only safe from lazy access when it holds pure materialized data**, not wrapped entities/proxies.
5. **`JOIN FETCH`/`EntityGraph` serve use cases that need entities and associations**, not as a reason to fetch everything.
6. **To-many `JOIN`s can multiply SQL rows**; paginating roots requires an appropriate strategy, usually paging IDs first and then fetching/grouping children.
7. **`COUNT` must use the same filters/authorization and count the exact roots**, not confuse them with `JOIN` rows.
8. **`Page`, `Slice`, and keyset answer different UI requirements**; do not compute expensive `COUNT`s when unnecessary.
9. **Stable sorting requires a unique tie-breaker**, though concurrent data changes must still be considered.
10. **Returning entities directly in JSON APIs risks lazy errors, recursion, and field exposure**, so use intentional DTO contracts.
11. **Read-only transactions do not convert entities into DTOs** and do not replace authorization.
12. **Read DTO queries and managed entity commands can coexist** in a JPA application.
13. **Measure actual SQL, row counts, memory, and latency**, rather than drawing conclusions from source code length alone.
14. **Test outside service transactions/contexts**, especially regarding serializers and lazy associations.
15. **Design DTOs for actual read needs**, instead of creating one giant DTO with dozens of optional fields.

Conclusion: the best choice is not "entities are always better than DTOs" or vice versa. **Use entities for behavior and the JPA lifecycle; use DTOs/projections for data to transfer/display; and combine fetch plans, transactions, and pagination suited to each use case.**
