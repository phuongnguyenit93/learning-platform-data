# Designing Data-Loading Boundaries Before Mapping to DTOs in JPA

In applications using **Jakarta Persistence (JPA)**, successfully reading an entity **does not mean** all required data has been loaded. An entity may hold `LAZY` relationships; accessing such a relationship can trigger extra SQL from the provider. If accessed after the persistence context closes or once the entity becomes detached, the application may encounter data-initialization failures.

This is why we need to **design a data-loading boundary before mapping to DTOs**. This boundary defines **what data to read, how to read it, when to read it, and where converting entities into standalone data objects completes**.

For example, an endpoint returning order details needs:

~~~text
OrderDetailDto
  id, code, createdAt, totalAmount
  customer
    id, email
  lines[]
    id, productCode, quantity, unitPrice
~~~

A call such as:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
~~~

does not automatically guarantee `order.getCustomer()` and `order.getLines()` are loaded. If the DTO mapper is invoked after closing EntityManager, reading uninitialized associations can fail.

A solid design direction:

~~~text
HTTP request
     |
     v
Application service [transaction / persistence context]
     |
     +-- Choose DTO contract
     +-- Check access permissions
     +-- Execute query per fetch plan
     +-- Complete mapping into DTO
     |
     v
DTO holding strictly independent data
     |
     v
Serialization / caller [no EntityManager needed]
~~~

This lesson belongs to the **Fetch Plans** chapter, **Data Persistence Relational Access ORM JPA** topic. It explains the interplay among persistence context, `LAZY`, `JOIN FETCH`, `EntityGraph`, DTO projections, N+1, collection pagination, transactions, batch loading, security, and SQL verification.

**Core principle:** *DTOs must be fully assembled before leaving the persistence boundary, while loading only what the use case genuinely requires.*

---

## 1. The data-loading boundary concept

A data-loading boundary is the architectural point where the application explicitly defines:

1. **Inputs**: order ID, filters, current user, tenant, offset/limit.
2. **Outputs**: which scalar fields and associations belong in the DTO.
3. **Fetch plan**: fetch joins, entity graphs, batch loading, DTO constructor projections, or multiple queries.
4. **Management scope**: which transaction and persistence context are used.
5. **Mapping point**: entity → DTO conversion must finish before exiting the chosen scope.
6. **Independence**: once the DTO is returned, controllers and JSON serializers need no JPA interaction to read further data.

This boundary **does not mean** converting all relationships to `FetchType.EAGER`. EAGER is a global mapping configuration, whereas each endpoint has different data requirements.

### 1.1. One entity, many data contracts

| Need | Data required | Strategy worth considering |
| --- | --- | --- |
| View a small order | Order, Customer, Lines | Fetch join/EntityGraph, map inside transaction |
| List of 20 orders | ID, code, status, date, email | Constructor DTO projection |
| List with line counts | Order + COUNT(lines) | Aggregate/DTO projection |
| Page of orders with full lines | Paginated parents, children by ID set | Two-phase fetching and grouping |
| Report of hundreds of thousands of rows | Selected scalars/aggregates | Projections, chunking, or managed streaming |
| Business operation mutating entity | Managed entity and invariant relations | Domain-operation-specific fetch plan |

If a list screen does not need lines, loading lines for every order is **over-fetching**. If a detail screen needs lines yet the mapper receives an unloaded entity, that is **under-fetching**.

The goal is not minimal SQL statement count at any price: an overly wide join query can return hundreds of thousands of rows despite being a single SQL statement.

## 2. Loaded entity, managed entity, and DTO are three distinct concepts

- **Managed entity**: an entity attached to the current persistence context; JPA tracks identity and changes according to context/transaction rules.
- **Loaded attribute**: a field or association loaded sufficiently by the provider for application access without extra lazy initialization.
- **DTO**: an object carrying data for transfer; it has no managed identity and no dirty checking when implemented as a regular record or class.

Example:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
boolean managed = em.contains(order);
~~~

`managed == true` does not prove `order.getLines()` is initialized.

Conversely, a detached entity can still read fields and associations **that were loaded prior to detachment**, though uninitialized LAZY relationships should not be accessed once the context is no longer active.

### 2.1. Constructs to keep in mind

| Construct | Meaning |
| --- | --- |
| `@ManyToOne(fetch = LAZY)` | To-one relationship can defer loading |
| `@OneToMany(fetch = LAZY)` | Collection is typically loaded on demand |
| `JOIN` | Join used for selecting/filtering data |
| `JOIN FETCH` | Requests loading the association in the fetch plan |
| `@NamedEntityGraph` | Declares a set of attributes to load for a use case |
| `SELECT new ...Dto(...)` | Builds DTO data directly from JPQL expressions |
| `PersistenceUnitUtil.isLoaded(...)` | Checks load state; does not trigger loading |
| `em.close()` / `em.clear()` | Closes context / detaches managed entities |

**A regular JOIN does not automatically act as a JOIN FETCH.** A query can join Customer to filter by email while still leaving `order.customer` uninitialized on the returned entities.

---

## 3. Model used in this lesson

Examples use Java 17+, `jakarta.persistence.*`, and some Spring `@Transactional` illustrations. With Jakarta EE/JTA or resource-local JPA, establish equivalent boundaries using your environment's transaction API.

### 3.1. OrderStatus Enum

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

### 3.2. Customer Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true)
    private String email;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

### 3.3. PurchaseOrder Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "total_amount",
            nullable = false, precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @OrderBy("id ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public LocalDateTime getCreatedAt() {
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

### 3.4. OrderLine Entity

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
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price",
            nullable = false, precision = 15, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public Long getId() {
        return id;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
~~~

`@OrderBy("id ASC")` describes the load ordering of `lines` elements. It is not `@OrderColumn` and does not add a position column to the table. If line ordering is required business data, design persistent ordering accordingly in the model/schema.

### 3.5. Illustrative relational schema

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(255) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);

CREATE INDEX idx_orders_status_created_id
    ON purchase_orders (status, created_at, id);

CREATE INDEX idx_lines_order_id
    ON order_lines (order_id, id);
~~~

This DDL is illustrative and must be adapted for real databases and migrations.

---

## 4. Design the DTO contract before designing the fetch plan

A detail API needs order fields, customer info, and lines. Define:

~~~java
package com.example.shop.dto;

public record CustomerSummaryDto(
    Long id,
    String email
) {
}
~~~

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record OrderLineDto(
    Long id,
    String productCode,
    int quantity,
    BigDecimal unitPrice
) {
}
~~~

~~~java
package com.example.shop.dto;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public record OrderDetailDto(
    Long id,
    String orderCode,
    OrderStatus status,
    LocalDateTime createdAt,
    BigDecimal totalAmount,
    CustomerSummaryDto customer,
    List<OrderLineDto> lines
) {
    public OrderDetailDto {
        lines = List.copyOf(lines);
    }
}
~~~

Contract:

~~~text
PurchaseOrder.id/code/status/createdAt/totalAmount
       |
       +-- customer.id/email
       |
       +-- lines[*].id/productCode/quantity/unitPrice
       |
       v
OrderDetailDto contains no JPA proxies or entities
~~~

From the DTO, you can deduce **which associations the mapper will read**:

- Scalar attributes of the order.
- `customer.id` and `customer.email`.
- Collection `lines` and each line's fields.
- Other relationships like payments or discount history are unnecessary when the DTO omits them.

### 4.1. Do not wrap entities inside a DTO

Anti-pattern:

~~~java
public record OrderDetailDto(
    Long id,
    Customer customer,
    List<OrderLine> lines
) {
}
~~~

This record still leaks a JPA object graph outward. If a serializer accesses unloaded LAZY relationships, the persistence boundary is breached.

Nested DTOs should contain only **scalars or standalone DTOs**:

~~~java
new CustomerSummaryDto(
    customer.getId(),
    customer.getEmail()
);
~~~

Do not consider merely naming a class `Dto` sufficient to decouple persistence.

### 4.2. Data minimization

A DTO is also the **API response** boundary. When a screen only needs a customer's code or name, do not load and return their full profile, address, payment info, and transaction history.

Data minimization reduces SQL, bandwidth, and leak exposure, though it **does not replace authorization**.

## 5. Mapper converting entities to DTOs

A pure Java mapper:

~~~java
package com.example.shop.mapper;

import com.example.shop.domain.OrderLine;
import com.example.shop.domain.PurchaseOrder;
import com.example.shop.dto.CustomerSummaryDto;
import com.example.shop.dto.OrderDetailDto;
import com.example.shop.dto.OrderLineDto;
import java.util.List;

public final class OrderDtoMapper {

    private OrderDtoMapper() {
    }

    public static OrderDetailDto toDetail(PurchaseOrder order) {
        CustomerSummaryDto customer =
            new CustomerSummaryDto(
                order.getCustomer().getId(),
                order.getCustomer().getEmail()
            );

        List<OrderLineDto> lineDtos = order.getLines()
            .stream()
            .map(OrderDtoMapper::toLine)
            .toList();

        return new OrderDetailDto(
            order.getId(),
            order.getOrderCode(),
            order.getStatus(),
            order.getCreatedAt(),
            order.getTotalAmount(),
            customer,
            lineDtos
        );
    }

    private static OrderLineDto toLine(OrderLine line) {
        return new OrderLineDto(
            line.getId(),
            line.getProductCode(),
            line.getQuantity(),
            line.getUnitPrice()
        );
    }
}
~~~

The mapper never invokes `EntityManager` directly, yet it **can still trigger JPA SQL** through `order.getCustomer().getEmail()` or `order.getLines().stream()`.

Therefore:

- Repository/service layers own the **fetch plan**.
- Mappers own **data transformation**.
- Mapping must run while required associations are loaded and the context remains valid.
- The returned DTO must be usable outside any transaction.

**Never assume a mapper "never touches the database"** merely because its code never calls `createQuery`.

---

## 6. First mistake: mapping after EntityManager closes

Problematic example:

~~~java
public PurchaseOrder findOrder(Long id) {
    EntityManager em = emf.createEntityManager();
    try {
        return em.find(PurchaseOrder.class, id);
    } finally {
        em.close();
    }
}

// Outside:
PurchaseOrder order = findOrder(orderId);
OrderDetailDto dto = OrderDtoMapper.toDetail(order);
~~~

After `em.close()`, `order` is detached. If `customer`/`lines` are uninitialized, the mapper can fail with a lazy-loading exception because the provider lacks an active context.

The proper fix is to **load data and finish mapping inside the unit of work**:

~~~java
public OrderDetailDto findDetail(Long id) {
    EntityManager em = emf.createEntityManager();
    try {
        PurchaseOrder order = loadWithFetchPlan(em, id);
        return OrderDtoMapper.toDetail(order);
    } finally {
        em.close();
    }
}
~~~

`loadWithFetchPlan` is a placeholder method for the queries shown in the following sections. If a consistent snapshot or multi-query operation is needed, the caller requires a transaction per application policy; having an open EntityManager alone does not imply an appropriate transaction exists.

## 7. Second mistake: mapper runs inside a transaction yet triggers N+1

Example:

~~~java
@Transactional(readOnly = true)
public List<OrderDetailDto> listDetails() {
    List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

    return orders.stream()
        .map(OrderDtoMapper::toDetail)
        .toList();
}
~~~

This snippet avoids lazy-loading crashes because the context stays open, yet still fails to control query efficiency. With 100 orders:

~~~text
SELECT orders
SELECT customer WHERE id = ...
SELECT lines WHERE order_id = ...
SELECT customer WHERE id = ...
SELECT lines WHERE order_id = ...
...
~~~

many SQL statements can fire. Exact counts depend on caches, distinct customer counts, batch fetching, and the provider.

**Transactions solve access scope; they do not automatically eliminate N+1.** You must define a per-use-case fetch plan and measure SQL counts.

### 7.1. Do not try to "fix" it with global EAGER

~~~java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
~~~

forces every code path loading an order to deal with lines, even endpoints needing only the order code. EAGER also does not necessarily equate to a JOIN; providers can still issue secondary SELECTs.

Keep LAZY on appropriate associations and **pick the graph per query** for easier optimization.

## 8. Placing the boundary at the service and transaction layer

Example with Spring:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final EntityManager em;

    public OrderQueryService(EntityManager em) {
        this.em = em;
    }

    @Transactional(readOnly = true)
    public OrderDetailDto detail(Long orderId) {
        PurchaseOrder order = loadDetailEntity(orderId);
        return OrderDtoMapper.toDetail(order);
    }

    private PurchaseOrder loadDetailEntity(Long orderId) {
        // Use JOIN FETCH or EntityGraph.
        throw new UnsupportedOperationException();
    }
}
~~~

`@Transactional` is a **Spring** annotation, not part of Jakarta Persistence. With Spring proxy-based transactions, public methods normally need to be invoked from outside the Spring-managed proxy for advice to apply.

`readOnly=true` is generally a **transaction hint/configuration**, not a security barrier strictly forbidding all writes.

Proper boundary:

~~~text
Controller
    |
    v
@Transactional service
    |
    +-- check permissions
    +-- execute query / graph
    +-- map DTO
    |
    v
Return OrderDetailDto
    |
    +-- transaction ends
    +-- serializer touches only scalar/nested DTOs
~~~

When using JTA/Jakarta EE or an application-managed EntityManager, establish the boundary using equivalent mechanisms.

---

## 9. Option A: JOIN FETCH when viewing a single order

If a single order is known to have few lines and needs full detail, a JPQL fetch join can work well:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id = :id
~~~

Explanation:

- `JOIN FETCH o.customer`: loads the required customer relationship.
- `LEFT JOIN FETCH o.lines`: loads lines **while preserving orders without lines**.
- `WHERE o.id = :id`: restricts to one root.
- `DISTINCT`: expresses unique-root intent; actual SQL rendering/deduplication depends on the provider.

Example:

~~~java
public PurchaseOrder findDetailEntity(
        EntityManager em,
        Long orderId) {

    List<PurchaseOrder> rows = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN FETCH o.customer
        LEFT JOIN FETCH o.lines
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .getResultList();

    if (rows.isEmpty()) {
        throw new jakarta.persistence.EntityNotFoundException(
            "Order not found: " + orderId
        );
    }

    return rows.get(0);
}
~~~

Service:

~~~java
@Transactional(readOnly = true)
public OrderDetailDto detail(Long id) {
    PurchaseOrder order = repository.findDetailEntity(em, id);
    return OrderDtoMapper.toDetail(order);
}
~~~

Generated SQL may look similar to:

~~~sql
SELECT
    o.id, o.order_code, o.status,
    o.created_at, o.total_amount, o.customer_id,
    c.id, c.email,
    l.id, l.product_code, l.quantity, l.unit_price
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.id = ?;
~~~

This is **illustrative SQL**, not a real runtime log. Dialect and provider may select different aliases, columns, or query shapes.

### 9.1. Why LEFT JOIN FETCH?

If an order has no lines:

~~~jpql
JOIN FETCH o.lines
~~~

is an inner join and can drop the order from results. `LEFT JOIN FETCH` preserves the parent even when the collection is empty.

### 9.2. Row multiplication

An order with 40 lines can produce around 40 SQL rows because order/customer columns repeat on every joined row. The ORM merges them into one root entity and its collection, yet bandwidth and processing memory still incur cost.

For an order with tens of thousands of lines, fetching the entire collection just to show a few lines is a poor design. Use line pagination or projections/aggregates.

### 9.3. Fetching multiple collections can cause Cartesian multiplication

Suppose:

~~~text
Order.lines:    20
Order.payments: 4
Order.notes:    10
~~~

A single query fetch-joining all three independent collections can emit hundreds of SQL rows for the same root:

\[
20 \times 4 \times 10 = 800
\]

Some providers also impose restrictions on multiple bag collections.

Never treat "one SELECT" as an absolute goal. Multiple smaller SELECTs or DTO projections can dramatically cut row multiplication.

## 10. Option B: EntityGraph by use case

JPA supports `EntityGraph` to request loading specific attributes without changing global `FetchType`.

### 10.1. Named entity graph

Placed on the entity:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("lines")
    }
)
@Entity
public class PurchaseOrder {
    // Mappings as shown in the model above.
}
~~~

This is supplementary metadata; do not create a second entity class in your project.

When querying:

~~~java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.detail");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    java.util.Map.of(
        "jakarta.persistence.fetchgraph",
        graph
    )
);

if (order == null) {
    throw new jakarta.persistence.EntityNotFoundException();
}

OrderDetailDto dto = OrderDtoMapper.toDetail(order);
~~~

Map the DTO while the context remains valid. Attributes in the graph are requested per graph semantics; the provider may execute joins or secondary selects.

### 10.2. Dynamic graph

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
graph.addAttributeNodes("lines");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    java.util.Map.of(
        "jakarta.persistence.fetchgraph",
        graph
    )
);
~~~

Dynamic graphs are handy when a fetch plan belongs to a single repository method without registering shared metadata names.

### 10.3. fetchgraph and loadgraph

| Hint | Meaning |
| --- | --- |
| `jakarta.persistence.fetchgraph` | Attributes in the graph are requested to load; unlisted attributes are treated as LAZY under graph semantics, though providers may fetch additional state |
| `jakarta.persistence.loadgraph` | Attributes in the graph are loaded; unlisted ones follow regular mapping fetch semantics |

Example:

~~~java
query.setHint(
    "jakarta.persistence.loadgraph",
    graph
);
~~~

**EntityGraph does not guarantee strictly one SQL statement** and does not automatically make collection fetch + pagination safe across all providers.

### 10.4. Subgraphs when DTOs have deeper relationship levels

Suppose a DTO needs `order.customer.address.city`. An entity graph can declare a subgraph:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<Customer> customerGraph =
    graph.addSubgraph("customer", Customer.class);

customerGraph.addAttributeNodes("address");
~~~

This is a **conceptual** example assuming `Customer` has an `address` association. Do not run this subgraph against the sample entity above without an `address` mapping.

With deep graphs, measure cardinality and avoid fetching multiple to-many associations simultaneously.

---

## 11. Option C: direct DTO projection queries

For screens reading only scalars, the simplest option may be skipping entity graph materialization altogether.

Define:

~~~java
package com.example.shop.dto;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderListItemDto(
    Long id,
    String orderCode,
    OrderStatus status,
    LocalDateTime createdAt,
    BigDecimal totalAmount,
    String customerEmail
) {
}
~~~

JPQL:

~~~jpql
SELECT new com.example.shop.dto.OrderListItemDto(
    o.id,
    o.orderCode,
    o.status,
    o.createdAt,
    o.totalAmount,
    c.email
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

Java:

~~~java
List<OrderListItemDto> page = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderListItemDto(
        o.id,
        o.orderCode,
        o.status,
        o.createdAt,
        o.totalAmount,
        c.email
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderListItemDto.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
~~~

In scalar-only projections, the provider does not materialize managed `PurchaseOrder` and `Customer` entities just to map DTOs the way regular entity loading does.

This is a **read model**, not managed entities. Modifying DTO fields will not be dirty-checked to update the database.

### 11.1. JOIN vs JOIN FETCH

In the projection above:

~~~jpql
JOIN o.customer c
~~~

is solely used to read `c.email`. We **do not need `JOIN FETCH`**, because we are not returning `PurchaseOrder` entities and need no `order.customer` proxy hydrated.

### 11.2. Constructor types must match

Argument order in `SELECT new ...` must match the record's constructor. Adding a field to the record or changing its type without updating JPQL triggers parsing or constructor-mapping errors.

Write integration tests for key DTO projections.

### 11.3. Never load a collection just to count it

If a list only needs line count, use proper aggregation:

~~~jpql
SELECT o.id, COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
~~~

For a DTO carrying additional order fields, design `GROUP BY` appropriately for JPQL and your database, or run a separate subquery/aggregate query. Do not load all `lines` just to count them in Java when the database can return one number.

## 12. Nested collection DTOs: a single constructor projection does not group lists automatically

If `OrderDetailDto` contains `List<OrderLineDto>`, a to-many JOIN yields multiple rows:

~~~text
order_id | line_id | product_code
101      | 1       | AA
101      | 2       | BB
101      | 3       | CC
~~~

JPQL `SELECT new OrderDetailDto(...)` **does not automatically know** how to collapse those three rows into one `List<OrderLineDto>` per order under standard constructor projections.

Three options exist:

1. Fetch managed entity + lines, then map.
2. Query header DTO and lines DTO separately, then combine.
3. Query flat projections and group by order ID in the repository.

Assembling nested DTOs must be an explicit design step, never left to a serializer traversing a LAZY graph afterward.

## 13. Building detail DTOs with two projection queries

Header projection:

~~~java
public record OrderHeaderRow(
    Long id,
    String orderCode,
    OrderStatus status,
    LocalDateTime createdAt,
    BigDecimal totalAmount,
    Long customerId,
    String customerEmail
) {
}
~~~

Line projection:

~~~java
public record OrderLineRow(
    Long id,
    String productCode,
    int quantity,
    BigDecimal unitPrice
) {
}
~~~

Header query:

~~~java
OrderHeaderRow header = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderHeaderRow(
        o.id, o.orderCode, o.status,
        o.createdAt, o.totalAmount,
        c.id, c.email
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.id = :id
    """,
    OrderHeaderRow.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

Lines query:

~~~java
List<OrderLineRow> lines = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderLineRow(
        l.id, l.productCode,
        l.quantity, l.unitPrice
    )
    FROM OrderLine l
    WHERE l.order.id = :id
    ORDER BY l.id ASC
    """,
    OrderLineRow.class
)
.setParameter("id", orderId)
.getResultList();
~~~

Assemble DTO:

~~~java
List<OrderLineDto> lineDtos = lines.stream()
    .map(l -> new OrderLineDto(
        l.id(), l.productCode(),
        l.quantity(), l.unitPrice()
    ))
    .toList();

OrderDetailDto dto = new OrderDetailDto(
    header.id(),
    header.orderCode(),
    header.status(),
    header.createdAt(),
    header.totalAmount(),
    new CustomerSummaryDto(
        header.customerId(),
        header.customerEmail()
    ),
    lineDtos
);
~~~

Benefits:

- Fetches only needed columns.
- Avoids materializing a managed graph.
- Does not rely on LAZY loading to assemble nested DTOs.
- Easy to limit line counts in the separate query if needed.

Trade-offs:

- Two round-trips.
- Must define snapshot semantics across the two SELECTs.
- If business logic needs managed entities for domain methods, projections do not replace entities.

### 13.1. When are two queries faster than one fetch join?

If an order has many lines and a wide parent with dozens of columns, a single fetch join repeats all parent columns on every SQL row.

Two queries selecting the header once and child rows separately can transfer less data. However, round-trip latency also has cost, so measure on real data rather than assuming two queries always win.

---

## 14. Pagination: avoid collection fetch joins on paginated root queries

Risky example:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class
)
.setParameter("status", status)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
~~~

An order with 10 lines produces multiple SQL rows. Limiting 20 rows at the database **is not equivalent** to 20 root orders with complete collections.

Providers may paginate in memory, log warnings, or throw errors depending on version/configuration; behavior cannot be assumed uniform.

**Never combine root pagination with collection fetch joins without verifying the query plan and semantics.**

### 14.1. DISTINCT does not fix the underlying issue

`DISTINCT` can remove duplicate roots at the JPA layer, yet SQL still emits rows per distinct child. It does not ensure the database applies limits at **parent count** as desired.

## 15. Two-phase pagination: IDs first, graph second

A common strategy:

~~~text
Query A: IDs belonging to the page
    [105, 102, 99]
         |
         v
Query B: load orders where ID IN (...)
         |
         v
Map by ID, restore order [105, 102, 99]
         |
         v
List<OrderDetailDto>
~~~

### 15.1. Query A: select root IDs

~~~java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("status", status)
.setFirstResult(offset)
.setMaxResults(limit)
.getResultList();
~~~

Include `o.id DESC` as a tie-breaker when multiple orders share the same `createdAt`.

If `ids.isEmpty()`, return an empty list; never send an empty `IN ()` clause expecting every database to handle it identically.

### 15.2. Query B: fetch the graph for the ID set

~~~java
List<PurchaseOrder> fetched = em.createQuery(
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

Here **pagination does not sit on the collection fetch join**; the root ID set was already bounded by Query A.

Still watch out: if one order has 20,000 lines, Query B will be large. This strategy fixes parent page count, not an absolute bound on SQL rows.

### 15.3. Restoring order

SQL `IN :ids` does not guarantee preserving the ID list's order. Reorder in Java:

~~~java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(java.util.stream.Collectors.toMap(
        PurchaseOrder::getId,
        java.util.function.Function.identity()
    ));

List<OrderDetailDto> page = ids.stream()
    .map(byId::get)
    .filter(java.util.Objects::nonNull)
    .map(OrderDtoMapper::toDetail)
    .toList();
~~~

Filtering nulls in the example avoids NPEs if a record disappears between the two queries. However, **production code must define an explicit contract**: retry, report conflict, return a sparse page, or use suitable isolation/snapshots.

### 15.4. Limitations

- `IN` lists can hit bind-parameter limits; overly large pages need bounds or batching.
- Collection loads can still multiply rows.
- Two queries may observe different data depending on transaction isolation.
- Ordering must be restored from Query A.
- When only scalars are needed, paged projections can be simpler.

## 16. Two-phase pagination with DTO projections

When read-only DTOs are wanted, instead of Query B fetching an entity graph, you can use:

1. Query paginated parent DTOs.
2. Query child DTOs for the page's IDs.
3. Group children by parent ID.
4. Assemble nested DTOs.

Parent query:

~~~java
List<OrderHeaderRow> headers = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderHeaderRow(
        o.id, o.orderCode, o.status,
        o.createdAt, o.totalAmount,
        c.id, c.email
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    OrderHeaderRow.class
)
.setParameter("status", status)
.setFirstResult(offset)
.setMaxResults(limit)
.getResultList();
~~~

Extract IDs:

~~~java
List<Long> ids = headers.stream()
    .map(OrderHeaderRow::id)
    .toList();
~~~

When the ID list is non-empty, query children:

~~~java
public record OrderLineWithParentRow(
    Long orderId,
    Long lineId,
    String productCode,
    int quantity,
    BigDecimal unitPrice
) {
}
~~~

~~~java
List<OrderLineWithParentRow> childRows = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderLineWithParentRow(
        l.order.id,
        l.id,
        l.productCode,
        l.quantity,
        l.unitPrice
    )
    FROM OrderLine l
    WHERE l.order.id IN :ids
    ORDER BY l.order.id, l.id
    """,
    OrderLineWithParentRow.class
)
.setParameter("ids", ids)
.getResultList();
~~~

Group by parent:

~~~java
Map<Long, List<OrderLineDto>> byOrder =
    new java.util.HashMap<>();

for (OrderLineWithParentRow line : childRows) {
    byOrder.computeIfAbsent(
        line.orderId(),
        ignored -> new java.util.ArrayList<>()
    ).add(new OrderLineDto(
        line.lineId(),
        line.productCode(),
        line.quantity(),
        line.unitPrice()
    ));
}
~~~

Build DTOs in header order:

~~~java
List<OrderDetailDto> result = headers.stream()
    .map(h -> new OrderDetailDto(
        h.id(),
        h.orderCode(),
        h.status(),
        h.createdAt(),
        h.totalAmount(),
        new CustomerSummaryDto(
            h.customerId(),
            h.customerEmail()
        ),
        byOrder.getOrDefault(
            h.id(),
            java.util.List.of()
        )
    ))
    .toList();
~~~

Benefits:

- Parents are paginated in SQL.
- Child query selects exact needed fields.
- Avoids materializing a managed entity graph.
- Prevents per-order N+1 queries.
- Parents without children receive an empty list.
- Both parent and child ordering are controlled.

**Drawbacks:** requires grouping logic and choosing consistency semantics between the two SELECTs. Do not use this pattern for business flows that modify managed entities after reading.

---

## 17. Batch loading when using managed entities

If a query loads a page of order entities and the mapper touches lazy associations, some providers support **batch fetching**.

With Hibernate:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 32)
private List<OrderLine> lines;
~~~

Or:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

Concept:

~~~text
Without batching:
  SELECT orders
  SELECT lines WHERE order_id = 1
  SELECT lines WHERE order_id = 2
  SELECT lines WHERE order_id = 3
  ...

With batching:
  SELECT orders
  SELECT lines WHERE order_id IN (1, 2, 3, ...)
  ...
~~~

Depending on cache/context/provider, query count can drop. Yet **`@BatchSize` is a Hibernate extension**, not a portable JPA annotation.

### 17.1. Batching does not replace loading boundaries

If the mapper executes after the context has closed, an uninitialized collection will still fail. Batch fetching helps only when associations **are actually loaded** within a valid context.

Important use cases can combine:

- A clear root query.
- Workload-tuned batch fetching.
- Running the mapper inside a transaction.
- Measuring SQL and row counts.

Provider-specific `SUBSELECT` fetching can help in some models, though you should not assume every provider supports it identically.

## 18. Checking load state with PersistenceUnitUtil

JPA provides:

~~~java
jakarta.persistence.PersistenceUnitUtil util =
    em.getEntityManagerFactory().getPersistenceUnitUtil();

boolean customerLoaded =
    util.isLoaded(order, "customer");

boolean linesLoaded =
    util.isLoaded(order, "lines");
~~~

`isLoaded` inspects provider load state; it **does not fetch** the association itself.

Example guard in a mapper:

~~~java
if (!util.isLoaded(order, "lines")) {
    throw new IllegalStateException(
        "Fetch plan does not load order lines"
    );
}
~~~

This guard is useful when a team wants to prevent mappers from accidentally triggering SQL.

However:

- `isLoaded` does not count SQL statements.
- It does not prove multi-level graphs are completely loaded.
- Data could be loaded from cache rather than a fresh SELECT.
- On detached entities, it does not reopen the context.
- It does not replace integration tests.

A common mistake is calling `order.getLines().size()` in a loop just to "force loading". That easily turns into N+1 and hides the fetch plan outside repositories.

---

## 19. N+1: you must measure the whole service method

Root query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
~~~

Followed by the mapper:

~~~java
return orders.stream()
    .map(OrderDtoMapper::toDetail)
    .toList();
~~~

Additional SELECTs may fire **strictly inside the mapper**. If logs inspect only the `createQuery` step, teams easily miss N+1.

Measure from the start of the use case until DTO creation completes:

~~~text
START service method
  SELECT orders
  [SELECT customers/lines due to lazy]
  Map DTO
END service method
~~~

SQL count isn't always `1 + 2N` because multiple orders may share a customer, contexts/caches may hold entries, or providers may batch.

A good measurement scales the order set from 10 to 100 and checks how SQL count, latency, and rows grow.

### 19.1. JOIN for filtering is not fetching

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.email LIKE :pattern
~~~

joins Customer to filter, yet does not request `o.customer` to be initialized for the mapper to read email.

For a list DTO needing only email, projecting `c.email` directly usually makes more sense.

## 20. Open Session in View is not a fetch-plan solution

Some frameworks provide **Open Session in View (OSIV)**, keeping the Session/persistence context open through the rendering/serialization phase.

If a controller returns an entity:

~~~java
@GetMapping("/orders/{id}")
public PurchaseOrder detail(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

the serializer may access `customer` or `lines` and trigger SQL after the service transaction ended.

Consequences:

- Queries fire in a layer that does not deliberately design fetch plans.
- Easily hides N+1.
- Keeps sessions/database resources open longer.
- Payloads accidentally vary with entity mappings.
- Can trigger circular references or expose sensitive data.
- Makes endpoint latency hard to control.

A common Spring Boot setting:

~~~properties
spring.jpa.open-in-view=false
~~~

This architectural choice must be rolled out with testing; disabling OSIV does not magically fix queries lacking fetch plans. Once services return complete DTOs, serializers no longer depend on OSIV.

## 21. Never pass entities or JPA streams across threads

Do not do:

~~~java
CompletableFuture.supplyAsync(
    () -> OrderDtoMapper.toDetail(entity)
);
~~~

expecting the background thread to lazy-load from the prior request's persistence context. `EntityManager` is not thread-safe to pass around arbitrarily.

A better approach:

- Map DTOs inside the current transaction.
- Pass only DTOs or IDs across async boundaries.
- If an async task needs further queries, open its own unit of work inside the task.

With `getResultStream()`, never return a raw stream from a repository once the transaction/connection could close. JPA/JDBC streaming requires dedicated **resource lifetime** handling and closing streams properly.

---

## 22. Consistency across multi-step queries

In a detail endpoint using two queries:

~~~text
Query 1: header, totalAmount = 1200
Query 2: lines, possibly altered by another transaction
~~~

Under `READ COMMITTED`, depending on the DB, each SELECT may observe a different snapshot.

A read-only transaction **does not automatically guarantee** every SELECT sees identical data across all isolation modes.

When strict consistency is required, consider:

- Appropriate snapshot/transaction isolation.
- Optimistic version checks or comparing versions across steps.
- Designing aggregates maintained as business invariants.
- Dedicated queries/snapshots for exact reports.
- Retry strategies upon concurrent modification.

Do not blindly apply maximum isolation everywhere. Choose based on cost and correctness needs.

### 22.1. Offset pagination is also affected by inserts/deletes

Even with `ORDER BY createdAt DESC, id DESC`, an order inserted before page 2 is fetched can cause offset pagination to repeat or skip items across requests. For live feeds, keyset pagination or explicit snapshots can work better.

## 23. Security and DTO boundaries

The DTO contract decides **which fields are returned**, while the query/service must decide **who can see them**.

Example detail query with ownership check:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id = :orderId
  AND o.customer.id = :authorizedCustomerId
~~~

`authorizedCustomerId` must come from a **trusted security context**, never raw client parameters.

In multi-tenant systems, ensure tenant filters apply to:

- Parent ID queries.
- Detail fetch-graph queries.
- Child line batch-ID queries.
- Count queries and report queries.
- Alternative paths like native SQL.

DTOs do not enforce ownership automatically. They only restrict exposed fields once the right records are selected.

### 23.1. Avoid fetching unneeded sensitive data

If an API only needs a customer code, exclude address/email/transaction history from the DTO. That shrinks payloads and sensitive exposure, though access control must still be enforced independently.

## 24. EntityGraph in Spring Data JPA

Spring Data JPA offers its own annotation:

~~~java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer", "lines"})
    @Query(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :id
        """
    )
    Optional<PurchaseOrder> findDetailById(
        @Param("id") Long id
    );
}
~~~

In the service:

~~~java
@Transactional(readOnly = true)
public OrderDetailDto detail(Long id) {
    PurchaseOrder order = repository.findDetailById(id)
        .orElseThrow(
            () -> new jakarta.persistence.EntityNotFoundException()
        );

    return OrderDtoMapper.toDetail(order);
}
~~~

Spring Data's `@EntityGraph` and Jakarta Persistence's `@NamedEntityGraph` serve different roles; Spring Data configures repository query methods, whereas Jakarta's annotation registers graph metadata.

Never attach a to-many graph indiscriminately onto repository methods taking `Pageable` without evaluating pagination semantics.

### 24.1. Interface projections still require SQL inspection

Spring Data supports interface projections, yet nested projections can still trigger JOINs/fetches depending on framework/provider. Do not treat the label "projection" as proof every query selects only minimal columns; inspect actual SQL.

---

## 25. Verifying SQL, round-trips, and row counts

When picking a fetch plan, measure:

| Criterion | Question |
| --- | --- |
| SQL statement count | Is there N+1? |
| DB rows returned | Is there row multiplication from to-many joins? |
| Row width | Are parent columns repeated excessively? |
| Graph size | Are thousands of unneeded objects materialized? |
| Round-trips | Does one wide query or several small queries win? |
| Pagination | Limits exact parents or just joined SQL rows? |
| Indexes/query plan | Are JOIN/WHERE/ORDER BY optimized? |
| Transaction duration | Are connections held too long during mapping? |
| Serializer | Does any SQL fire after the service returns? |
| Security | Does any query omit tenant filtering? |

Hibernate 6 dev/test logging example:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Hibernate 5 typically uses a different bind logger:

~~~properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
~~~

Do not turn on verbose bind logging in production without redaction policies: emails, IDs, amounts, and PII can leak into logs.

### 25.1. Hibernate Statistics

When using Hibernate:

~~~java
org.hibernate.SessionFactory sf =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sf.getStatistics();

stats.setStatisticsEnabled(true);
stats.clear();

// Call service/query in test.

long prepared = stats.getPrepareStatementCount();
~~~

This is a Hibernate-specific API counting across the whole `SessionFactory`, making it susceptible to interference from concurrent tests/requests. Isolate measurements carefully.

### 25.2. Fewer SQL statements does not equal high performance

One SQL query joining three collections can emit thousands of rows, whereas two DTO queries transfer only a few hundred narrower rows. Observe query plans, memory, and latency together.

`EXPLAIN`/`EXPLAIN ANALYZE` against a real database reveals scans, joins, sorts, and estimated vs. actual rows. Never run heavy analysis queries or unchecked DML experiments on production.

## 26. Building integration tests for the fetch boundary

Sample data:

| Order | Customer | Status | Line count |
| --- | --- | --- | ---: |
| PO-101 | a@example.com | CONFIRMED | 2 |
| PO-102 | b@example.com | CONFIRMED | 0 |
| PO-103 | a@example.com | DRAFT | 3 |
| PO-104 | c@example.com | CONFIRMED | 10 |
| PO-105 | d@example.com | CONFIRMED | 1 |

Tests should verify:

1. DTO has accurate order ID, code, status, and amount.
2. Customer email matches.
3. Order with zero lines returns an empty list.
4. Lines are complete and properly ordered if required by contract.
5. Page contains only orders matching status with exact root count.
6. Orders sharing timestamps have deterministic ID ordering.
7. Scaling order counts does not scale SQL count linearly unexpectedly.
8. Zero SQL fires when serializing DTOs after the service returns.
9. No unauthorized or cross-tenant data is exposed.
10. Collections with many lines do not exceed memory/latency targets.

### 26.1. Testing outside the transaction

~~~java
OrderDetailDto dto = service.detail(orderId);

// Left the service method boundary.
assertEquals(orderId, dto.id());
assertEquals("a@example.com", dto.customer().email());
assertEquals(2, dto.lines().size());
~~~

This is an illustrative JUnit assertion assuming suitable fixtures. The complete DTO is read outside the transaction without relying on JPA lazy loading.

### 26.2. Testing with a clean persistence context

If a test persists fixtures and keeps entities/associations in the same context, cache hits can mask additional SELECTs.

Inside a valid test transaction:

~~~java
em.flush();
em.clear();

// Reset SQL measurement counter then run use case.
~~~

Alternatively, prepare fixtures in a separate transaction and use a fresh EntityManager/persistence context to act. Never sprinkle `flush`/`clear` into production mechanically.

### 26.3. Testing without relying on OSIV

If an app has OSIV enabled, a flawed endpoint returning an entity may still pass HTTP tests because the session stays open. Keep a suite of integration tests with OSIV disabled to ensure responses never rely on lazy loading inside serializers.

## 27. Common issues

| Symptom | Cause | Fix |
| --- | --- | --- |
| LazyInitializationException in mapper | Mapping after context closed | Map within boundary; load needed data |
| Mapping works yet SQL scales with orders | N+1 on lazy associations | Fetch join/EntityGraph/batch/projection |
| EntityGraph still emits multiple SELECTs | Graph does not dictate SQL count | Measure SQL and pick proper plan |
| Collection pagination returns wrong root count | Join rows differ from root entities | Page IDs/headers first, then load children |
| Single order duplicated | To-many join multiplies rows | Check cardinality, apply distinct/grouping |
| Orders with no lines disappear | Inner fetch join on to-many | Use `LEFT JOIN FETCH` |
| DTO still causes lazy loading | DTO wraps entities/proxies | Contain only nested DTOs/scalars |
| Projection fails to instantiate record | Mismatched constructor types/order | Align query with record signature |
| Query B returns wrong order | `IN` does not guarantee list order | Reorder using Query A's IDs |
| Query B misses some IDs | Concurrent change between two SELECTs | Define consistency/retry/isolation rules |
| Page has fewer roots with child join | `LIMIT` applied to SQL rows | Avoid pagination directly on fetched collection |
| Global EAGER slows endpoints | Global over-fetch | Use LAZY + per-use-case fetch plans |
| Fetching multiple collections is very slow | Cartesian row explosion | Split queries, load only what's needed |
| Extra SQL fires after service returns | Serializer accesses lazy entity | Return DTOs, don't depend on OSIV |
| Mapping on async thread fails | Context doesn't cross threads | Pass IDs/DTOs; open separate scope in task |
| Wrong COUNT | To-many join multiplies rows | Use `COUNT DISTINCT` / `EXISTS` |
| Header/lines DTOs out of sync | Different snapshots across two queries | Isolation/consistency strategy |
| Other customer's data leaks | Missing authorization/tenant predicate | Check permissions in service/query |
| Test misses N+1 | Cached/fixture entities in same context | Clear/fresh context and measure full use case |
| 20,000-line collection spikes RAM | Fetching full collection instead of paging | Child pagination or aggregates |
| DML still occurs with `readOnly` | Read-only is not a security boundary | Enforce transaction policy and DB grants |

---

## 28. Misconceptions to avoid

**“Having `@Transactional` eliminates N+1.”** False. Transactions allow associations to load in scope without enforcing optimal SQL.

**“Setting every relation to EAGER solves everything.”** False. EAGER causes over-fetching elsewhere and does not promise one SQL query.

**“Regular JOIN already fetches the association.”** False. `JOIN` filters/selects rows; `JOIN FETCH` asks to load the association into returned entities.

**“EntityGraph always executes one SQL.”** False. Graphs state which attributes to load; providers decide the execution strategy.

**“One SELECT is always faster than two SELECTs.”** Untrue when a JOIN multiplies rows or repeats wide columns.

**“`DISTINCT` solves every collection pagination issue.”** False. It does not change underlying pre-hydration row cardinality.

**“A DTO record wrapping an entity is fully decoupled.”** False. Entities/proxies inside DTOs retain persistence semantics.

**“OSIV removes the need to design loading boundaries.”** OSIV hides SQL triggered outside services and makes latency unpredictable.

**“DTO projections automatically group multiple children into a nested List.”** Standard JPQL constructor projections have no automatic list grouping; use explicit grouping or deliberate fetch graphs.

**“DTOs ensure data security.”** DTOs control output fields; authorization must be enforced separately.

## 29. Practice exercises and solutions

### Exercise 1. Lazy access after EntityManager closes

A repository returns a `PurchaseOrder` with LAZY `lines`; the controller calls `getLines().size()`.

**Explanation:** Accessing an association outside context boundaries. Load and map to DTOs inside the service/repository before closing the context.

### Exercise 2. JOIN instead of JOIN FETCH

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.email LIKE :pattern
~~~

**Explanation:** `JOIN` only filters; it does not require `customer` to be initialized. When DTOs only need email, use projection; when entities need `customer`, use fetch join or a suitable graph.

### Exercise 3. Order without lines

~~~jpql
SELECT o FROM PurchaseOrder o JOIN FETCH o.lines
WHERE o.id = :id
~~~

**Explanation:** Inner join drops orders with no lines. Use `LEFT JOIN FETCH` when parents must be preserved.

### Exercise 4. Paginating 20 parents with to-many

**Explanation:** Never apply `setMaxResults(20)` directly on a collection fetch join expecting 20 complete parents. Query paginated IDs/headers first, then load children afterward.

### Exercise 5. DTO returning Customer entity

**Explanation:** Not a fully independent DTO. Map into `CustomerSummaryDto` holding needed fields.

### Exercise 6. N+1 inside mapper

100 orders; mapper reads `getCustomer().getEmail()` and `getLines()`.

**Explanation:** Can fire many SELECTs when associations are LAZY. Use an appropriate fetch plan or DTO projection, and count SQL statements.

### Exercise 7. LIMIT 20 leaves only 8 orders

**Explanation:** SQL rows after a collection join were paginated; root count differs from joined row count. Inspect SQL and switch to paging roots.

### Exercise 8. IN query does not preserve ID order

Query A returns `[21, 18, 14]`, Query B returns `[14, 21, 18]`.

**Explanation:** Map by ID and reassemble results in Query A's order.

### Exercise 9. Very large collection

An order has 80,000 lines, and the screen shows only 25 lines.

**Explanation:** Use child pagination or aggregates instead of fetching the whole collection merely for a detail endpoint.

### Exercise 10. EntityGraph runs two SQL queries

**Explanation:** This can be a completely valid plan. Graphs request attribute loading without guaranteeing statement counts. Measure total rows and latency.

### Exercise 11. Mapping in `@Async`

**Explanation:** Never share a managed EntityManager across threads. Pass DTOs or IDs; open a fresh scope inside the task if DB access is needed.

### Exercise 12. Does `@BatchSize` prevent lazy exceptions?

**Explanation:** No. Batch fetching optimizes SQL count when lazy loads occur inside an active context; it cannot reopen a closed context.

### Exercise 13. Mismatched header and lines DTOs

**Explanation:** Two queries may read two different snapshots depending on isolation. Choose snapshot/version/transaction guarantees per requirements.

### Exercise 14. COUNT query with JOIN FETCH

**Explanation:** Do not use fetch joins to count entities. COUNT queries need only filter/predicate joins, using `DISTINCT`/`EXISTS` where needed to prevent row multiplication.

### Exercise 15. Does EAGER guarantee one JOIN?

**Explanation:** No. Providers may issue secondary SELECTs. Check real SQL rather than guessing from annotations.

### Exercise 16. OSIV enabled and API returns entity

**Explanation:** Serializers can trigger SQL outside the service. Return complete DTOs and test with OSIV disabled.

### Exercise 17. Another tenant's data leaks into Query B

**Explanation:** Filtering permissions in Query A does not permit passing client IDs unchecked into Query B. Keep IDs server-trusted and apply tenant filters consistently.

### Exercise 18. `isLoaded` returns false

**Explanation:** The attribute is not marked loaded; `isLoaded` does not trigger loading. Adjust the fetch plan or map within a context where the association is loaded.

### Exercise 19. Does DTO projection support dirty checking?

**Explanation:** No. DTOs created from constructor projections are not managed entities. Updating domain state requires entities/commands within transactions.

### Exercise 20. Are two DTO queries always faster than fetch join?

**Explanation:** No. Measure round-trips, row counts, row widths, caches, indexes, and memory on real workloads.

## 30. Decision checklist

Before finalizing an endpoint:

1. Which fields/associations does the DTO need?
2. Is any field over-fetched?
3. Which getters will the mapper call?
4. Have all accessed associations been properly fetched in scope?
5. Does mapping finish while the context is still valid?
6. Does the DTO contain any JPA entity/proxy/collection?
7. Should a projection replace managed entities?
8. For collections, how large can joined row counts become?
9. Is root pagination mixed with collection fetching?
10. Is a two-phase IDs/headers-first, children-second strategy needed?
11. Is parent and child ordering deterministic?
12. Could the `IN` list be empty or exceed DB limits?
13. Do the two SELECTs require the same snapshot?
14. Are valid user/tenant checks enforced across every query?
15. Have SELECT counts and SQL rows been measured through DTO creation?
16. Is there a test verifying usage after the service transaction completes?
17. Are test caches masking N+1?
18. Is OSIV hiding boundary flaws?
19. Can oversized collections spike memory?
20. Are transactions holding DB resources open longer than needed?

## 31. Summary

Designing a data-loading boundary before DTO mapping combines the **output contract**, **fetch plan**, and **persistence lifecycle**.

~~~text
Request + access policy
          |
          v
  Define DTO contract
          |
   +------+----------------+
   |                       |
   v                       v
Need managed graph?     Need read data only?
   |                       |
   v                       v
JOIN FETCH / Graph      DTO projection
or batch                or header + children
   |                       |
   +-----------+-----------+
               |
               v
        Observe SQL,
        row count, pagination
               |
               v
        Complete DTO inside
        valid boundary
               |
               v
        Standalone DTO for API
~~~

Key principles:

- Never leave lazy loading to chance inside serializers or controllers.
- Do not switch every association to EAGER; pick fetch plans per use case.
- `JOIN FETCH` and `EntityGraph` are helpful for entity graphs, yet do not automatically ensure performance or collection pagination.
- DTO projections fit read models well; nested collections may require separate queries and grouping.
- Transactions allow mapping in valid scope, yet **do not fix N+1 automatically**.
- Across multiple queries, preserve ordering, authorization, and data consistency requirements.
- Measure SQL and test post-transaction access to prove the boundary truly holds.

**Good design loads just enough to build a complete DTO before leaving the persistence context, while avoiding fetching data unrequested by the DTO contract or business use case.**
