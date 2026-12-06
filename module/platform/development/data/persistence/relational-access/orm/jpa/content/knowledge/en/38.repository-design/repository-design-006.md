# Avoiding Expanding Entity Relationship Graphs Just for Query Convenience in JPA

In applications using Spring Data JPA, a common requirement is: "From a customer, how do I get their list of orders?", "From a product, how do I know which orders purchased it?", or "How do I return a screen containing data from multiple tables?". A common reflex is to add bidirectional relationships, add collections to entities, and then traverse chains of getters to fetch data. This may feel convenient when writing code, but it can bloat the domain model, increase points where queries are triggered, create circular references, and push query responsibilities onto entities that do not need to own those relationships.

The Repository design principle is: **only expand relationships in an entity when the relationship serves the domain model, data invariants, or object lifecycle; if you only need to read data, design an appropriate query in the Repository**. The database still has foreign keys and can perform JOINs normally even if the entity does not declare the inverse collection.

## 1. Distinguishing Four Types of "Graphs"

Do not treat the following concepts as the same thing:

| Component | Role | Example |
| --- | --- | --- |
| **Database relationship** | Defines foreign keys and integrity constraints | Column `purchase_orders.customer_id` references `customers.id` |
| **JPA object graph** | References between entities that the application can navigate | `PurchaseOrder.customer`, with or without `Customer.orders` |
| **Loaded data graph** | Attributes/associations fetched for a specific operation | Query loading order with customer via `JOIN FETCH` or `@EntityGraph` |
| **Return result shape** | Fields that the API, report, or list actually needs | DTO containing order code, order time, total amount, customer name |

A foreign key in the database **does not require** bidirectional JPA mapping. SQL/JPQL queries also do not have to load the entire object graph. And an API needing information from multiple tables does not mean an entity must contain collections pointing to all of those tables.

For example, if an order stores `customer_id`, we can find all orders of a customer using `PurchaseOrderRepository`. Adding `List<PurchaseOrder> orders` to `Customer` just to call `customer.getOrders()` usually adds no business value.

## 2. Example: Not Adding an Inverse Collection Just to Display a List

Suppose a system has customers and orders. Each order belongs to one customer; the customer screen needs to display the 20 most recent orders.

Design entities only in the direction actually needed:

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false)
    private Instant orderedAt;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Instant getOrderedAt() { return orderedAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
~~~

With these two entities:

- An order knows which customer it belongs to.
- The customer does not need to hold a collection of orders.
- The foreign key `purchase_orders.customer_id` still guarantees referential integrity in the database if the schema defines the corresponding constraint.
- The Repository can filter, sort, and paginate orders by customer ID.

A direct query approach:

~~~java
package com.example.sales.repository;

import com.example.sales.domain.PurchaseOrder;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.customer.id = :customerId
        order by o.orderedAt desc, o.id desc
        """)
    List<PurchaseOrder> findRecentByCustomerId(
        @Param("customerId") Long customerId,
        Pageable pageable
    );
}
~~~

Call with `PageRequest.of(0, 20)` to limit to 20 results. Here `Pageable` is used to bound the query; since JPQL already includes `ORDER BY`, ordering is determined in the query. The pair `orderedAt, id` provides a stable order when multiple orders share the same timestamp.

If using Spring Data query derivation, you can declare `findByCustomer_Id(Long customerId, Pageable pageable)` to traverse the `customer.id` property without needing `Customer.orders`. Which approach to choose depends on filtering requirements, ordering, and project conventions.

### Easy-to-write approach that is unsuitable for this requirement

~~~java
@Entity
public class Customer {
    @Id
    private Long id;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();
}

// In another service:
Customer customer = customerRepository.findById(customerId).orElseThrow();
List<PurchaseOrder> allOrders = customer.getOrders();
List<PurchaseOrder> recentOrders = allOrders.stream()
    .sorted(Comparator.comparing(PurchaseOrder::getOrderedAt).reversed())
    .limit(20)
    .toList();
~~~

The approach above pushes filtering and taking 20 elements into memory after initializing the collection. For a customer with tens of thousands of orders, this can be an unnecessary large query/data load. A lazy collection can still be triggered when accessed, and loading a collection is not equivalent to database-level pagination.

Replace this with a Repository query that includes conditions and result limits. **Needing to read a subset of data is not a reason to expand the navigation capabilities of the entire entity.**

## 3. Designing Read APIs Using Projections or DTOs

For list pages, you usually do not need the entire `PurchaseOrder` object managed by JPA. DTOs allow selecting only the fields needed for display, reducing the risk of accidentally accessing lazy associations in the controller or during JSON serialization.

Example DTO using a Java record:

~~~java
package com.example.sales.api;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummary(
    Long id,
    Instant orderedAt,
    BigDecimal totalAmount
) {}
~~~

Repository returning the data directly in the query:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        value = """
            select new com.example.sales.api.OrderSummary(
                o.id, o.orderedAt, o.totalAmount
            )
            from PurchaseOrder o
            where o.customer.id = :customerId
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.customer.id = :customerId
            """
    )
    Page<OrderSummary> findSummariesByCustomerId(
        @Param("customerId") Long customerId,
        Pageable pageable
    );
}
~~~

In this example, `Pageable` can carry `Sort.by(DESC, "orderedAt").and(Sort.by(DESC, "id"))` for stable pagination. `Page` may issue a count query; if the UI only needs "is there a next page?", consider `Slice` to avoid requesting the total record count. For large datasets and continuous scrolling, consider keyset pagination if requirements permit.

Read service:

~~~java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Page<OrderSummary> listCustomerOrders(
            Long customerId, int page, int size) {
        Pageable request = PageRequest.of(
            page,
            Math.min(Math.max(size, 1), 100),
            Sort.by(Sort.Order.desc("orderedAt"), Sort.Order.desc("id"))
        );
        return orders.findSummariesByCustomerId(customerId, request);
    }
}
~~~

In a real project, access control checks and tenant scoping must be added directly in the query or in the appropriate service layer. A type-valid `customerId` must never be treated as proof that the caller has permission to view those orders.

### Multiple tables can still be queried without an inverse relationship

Suppose a screen needs the customer's name along with order information:

~~~java
public record OrderRow(
    Long id,
    String customerName,
    Instant orderedAt,
    BigDecimal totalAmount
) {}

@Query("""
    select new com.example.sales.api.OrderRow(
        o.id, c.name, o.orderedAt, o.totalAmount
    )
    from PurchaseOrder o
    join o.customer c
    where o.orderedAt >= :fromTime
    """)
Page<OrderRow> findOrderRows(
    @Param("fromTime") Instant fromTime,
    Pageable pageable
);
~~~

JPQL can JOIN along the `PurchaseOrder.customer` mapping. There is no need to declare `Customer.orders`. For summary screens that do not require managed entities, native SQL, Spring Data projections, Criteria API, or Querydsl can also be used depending on query complexity. The selection criteria are expressiveness of conditions, data bounding, and maintainability.

## 4. Distinguishing Relationship Mapping from Fetch Strategy

Some performance issues are often mishandled by adding associations:

**N+1 queries.** When iterating through a list of orders and calling `order.getCustomer().getName()`, if `customer` is lazy and not yet loaded, the ORM may execute many extra queries. Adding `Customer.orders` does not fix the root cause. Fetch the right data using DTO projections, or use per-use-case fetching.

**Detail queries needing a to-one relationship.** When you genuinely need the order entity along with the customer in the same operation, you can use:

~~~java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id = :orderId
    """)
Optional<PurchaseOrder> findDetailWithCustomer(
    @Param("orderId") Long orderId
);
~~~

Or use `@EntityGraph(attributePaths = "customer")` on an appropriate query method. Both approaches specify the data to load for **a single read operation**; they do not force every other query to traverse that relationship.

**Lazy/Eager.** By JPA default, `@ManyToOne` and `@OneToOne` are EAGER, whereas `@OneToMany` and `@ManyToMany` are LAZY. Therefore, evaluate requirements explicitly and typically declare `fetch = FetchType.LAZY` for to-one associations where appropriate. However, lazy only defers loading; it does not automatically guarantee optimal queries. EAGER also does not mean a single SQL JOIN will always be used.

**Pagination with collections.** Using `JOIN FETCH` on a to-many collection in a paginated query can cause SQL row multiplication and lead the ORM to paginate unexpectedly or in memory; exact behavior depends on the provider and version. For lists, prefer DTOs or paginating IDs first and then fetching necessary details in batches. Do not solve the problem by turning every relationship into EAGER.

## 5. When Does `@OneToMany` Actually Have a Reason to Exist?

Having a collection is not automatically bad design. A collection is appropriate when the parent object genuinely manages **the child set as part of its business logic**, such as:

- `PurchaseOrder` manages the line items of that order; adding/removing lines must validate total amount invariants or order status.
- An aggregate root is responsible for modifying and controlling the lifecycle of child entities.
- Business operations frequently act consistently on the entire child group within a single transaction, and the relationship has a clear scope, typically of manageable size.

Example of an intra-aggregate relationship:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<PurchaseOrderItem> items = new ArrayList<>();

    public void addItem(PurchaseOrderItem item) {
        items.add(item);
        item.assignTo(this);
    }

    public void removeItem(PurchaseOrderItem item) {
        if (items.remove(item)) {
            item.assignTo(null);
        }
    }
}

@Entity
public class PurchaseOrderItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    void assignTo(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

This illustrates synchronizing both sides of a relationship, not a complete business model. In practice, you also need constructors, order status checks, monetary values, line creation/deletion rules, and corresponding nullable constraints. **`orphanRemoval = true` can cause child records to be deleted when removed from the relationship**, so only use it if the child lifecycle truly belongs to the parent. `CascadeType.REMOVE` or `CascadeType.ALL` must not be copied indiscriminately to shared relationships such as `Customer`–`PurchaseOrder` or `OrderItem`–`Product`.

An important point: in a bidirectional `@OneToMany(mappedBy = "order")` and `@ManyToOne` relationship, `PurchaseOrderItem.order` is the owning side of the foreign key. Only adding an element to the collection without updating the owning side may fail to persist the link as intended. Helper methods that maintain both sides reduce errors.

If "getting all orders of a customer" is the sole purpose, that case differs from "an order manages line items under business invariants." The two requirements should lead to two different mapping decisions.

## 6. Risks of Over-Expanding the Graph

### 6.1. Increasing paths that can accidentally initialize data

When `Customer.orders`, `PurchaseOrder.items`, `PurchaseOrderItem.product`, and `Product.orders` all exist, code can easily navigate across multiple levels. A mapper, debugger, logger, or serializer can invoke getters and trigger unexpected queries. With large collections, the cost increases significantly.

### 6.2. Circular references and leaking domain structure to APIs

Returning entities directly from a REST controller can cause circular references during serialization (customer → order → customer), encounter lazy-loading exceptions once the persistence context closes, or expose fields outside the API contract. Annotations suppressing JSON recursion only treat a symptom. DTOs give APIs a clear structure independent of ORM mappings.

### 6.3. Cascades and unintended data deletion

When adding an inverse relationship, developers may add `cascade = ALL` to make operations "simpler." However, cascade governs **persistence state propagation**, not query optimization. When multiple aggregates reference an entity, choosing the wrong cascade/remove setting can cause data loss or unintended operations outside the desired scope.

### 6.4. Difficulty preserving aggregate boundaries

Entities with too many traversal paths make it easy for services to modify data of another aggregate via getters, blurring transaction boundaries and invariant enforcement responsibilities. For relationships used solely for reporting, a query service and DTO provide a much clearer boundary.

### 6.5. Unpredictable `equals`, `hashCode`, and `toString` behavior

If auto-generated methods include associations or collections, they can trigger lazy loading, recursion, or become unstable. Avoid including relationships in these methods, especially for entities whose ID is assigned after persist. Establish clear project identity rules.

## 7. Designing the Repository Around Data Usage Operations

The Repository should express business questions and support filtering directly at the database level.

| Need | Design approach to consider | Is a collection on the parent entity needed? |
| --- | --- | --- |
| List the 20 most recent orders of a customer | Query by `customerId`, `ORDER BY`, limit rows | No |
| Search orders by status, date, and buyer | Repository query/specification returning paginated DTO | No |
| Display customer name in an order list | Projection JOIN via `order.customer` | No |
| Count orders or sum revenue per customer | `COUNT`, `SUM`, `GROUP BY` query | No |
| Change quantity of a line item and recalculate order total | Operate through `PurchaseOrder` aggregate root and items | Possibly yes |
| Delete a line whose lifecycle belongs solely to the order | Collection with helper, consider `orphanRemoval` | Possibly yes |
| Show products frequently bought together | Dedicated analytical/aggregate query | No |
| Access control by customer or tenant | Predicate in query and application layer | No |

A Repository should not return all entities and rely on `stream().filter(...)` for conditions that can be pushed down to SQL, especially as data grows. For queries with multiple optional criteria, use Specification/Criteria/Querydsl to build clear predicates rather than adding associations just to chain getters.

## 8. Database Relationships and Indexes Remain Crucial

Not declaring `Customer.orders` **does not mean removing foreign keys**. Constraints and indexes must still match query needs. For example, on a database supporting this syntax:

~~~sql
ALTER TABLE purchase_orders
    ADD CONSTRAINT fk_order_customer
    FOREIGN KEY (customer_id) REFERENCES customers(id);

CREATE INDEX idx_orders_customer_time_id
    ON purchase_orders (customer_id, ordered_at DESC, id DESC);
~~~

The composite index above can support filtering orders by customer and scanning in time order. Verify with execution plans and realistic data volumes; index design depends on the DBMS, write frequency, and query types. Avoid creating duplicate indexes.

An underlying query might look like:

~~~sql
SELECT id, ordered_at, total_amount
FROM purchase_orders
WHERE customer_id = :customer_id
ORDER BY ordered_at DESC, id DESC
LIMIT 20;
~~~

Row-limiting syntax varies by database; Spring Data `Pageable` lets the ORM generate dialect-compatible pagination syntax. Constraints, filtering, and JOINs at the database are a separate concern from whether a Java entity holds a bidirectional collection.

## 9. Decision Process Before Adding an Association

When someone proposes adding `@OneToMany`, `@ManyToMany`, or an inverse relationship, answer in order:

1. **Does the business logic need to navigate and modify children from the parent?** If only reading lists or reports, start with a Repository query.
2. **Who owns the lifecycle and data invariants?** If children belong to the aggregate root and are modified through the root, mapping the collection can make sense.
3. **Is the relationship size bounded?** A collection that can grow unboundedly is a strong signal for a paginated query.
4. **Which fields does the screen actually need?** If only a few fields are needed, prefer DTO/projection over loading an entity graph.
5. **Which fetch plan fits each operation?** Choose `JOIN FETCH`, `@EntityGraph`, batch fetching, or DTO queries based on actual access patterns, rather than fetching everything by default.
6. **What are the consequences for cascade, orphan removal, serialization, and equality?** Only add mappings once responsibilities and side effects are understood.
7. **Have filtering, access control, indexing, ordering, and pagination been defined?** These factors usually determine query quality more than the number of associations.

### Decision illustration

Requirement: "On the customer detail page, display the five most recent orders along with total order count."

Appropriate design:

- `CustomerRepository.findById(customerId)` to retrieve customer information.
- `PurchaseOrderRepository.findRecentByCustomerId(customerId, PageRequest.of(0, 5))` to get the exact five rows, or a DTO version.
- `PurchaseOrderRepository.countByCustomer_Id(customerId)` (or an appropriate aggregate query) to get the count.
- The service combines these into `CustomerDetailResponse` containing customer info, five orders, and `totalOrders`.

There is no need to add `Customer.orders`, load all orders, count via `getOrders().size()`, and slice five elements. With `LAZY` and collection optimization settings, `size()` can trigger varying query behavior depending on the provider; the safe, explicit approach is a dedicated count query.

Different requirement: "When confirming an order, validate every line item, recalculate the total amount, and forbid editing lines after shipment." Here, line items belong to the order's business rules. Having the `PurchaseOrder` aggregate root manage the `items` collection has a clear design rationale, provided scale and lifecycle are controlled.

## 10. Common Misconceptions

**"Having a foreign key requires bidirectional mapping."** False. A FK is a data relationship; JPA mappings only express the navigation directions the model needs.

**"Adding `@OneToMany` makes JOINs faster."** False. Mapping does not create automatic performance optimizations; speed depends on SQL queries, indexes, rows returned, fetch strategy, and execution plans.

**"Making a collection LAZY means no resource concerns."** Insufficient. Accessing the collection can still load massive numbers of records; looping over multiple entities easily causes N+1 queries.

**"Every entity should be returned directly via REST to avoid writing DTOs."** This couples database structure, persistence state, and API contract. Projections/DTOs are usually clearer for read use cases.

**"Without an inverse relationship, you cannot query from the parent side."** You can filter by FK in the child entity's repository, use JPQL/SQL, projections, and aggregate queries. Lookup needs do not imply requiring in-memory navigation.

**"Every collection is an anti-pattern."** Also false. Collections are used properly when expressing ownership, invariants, or genuine business interactions; the issue is adding collections *purely for data-fetching convenience*.

## Conclusion

**Design entity relationships according to business obligations; design Repositories around data read and update needs.** A screen needing a list of records is not a strong enough reason to add bidirectional relationships or expand the object graph. When a requirement can be expressed through filters, JOINs, projections, aggregations, or pagination, let the database and Repository handle it. Only include a collection in an entity when it helps express an aggregate boundary, consistency rules, or the lifecycle of related objects.
