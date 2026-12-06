# Separating Complex Queries from Domain Mutation Operations When Designing Repositories with JPA

In applications using relational databases, a single entity often serves two very different needs: **reading data for searching, filtering, statistics, or display** and **mutating state according to business rules**. Cramming both needs into one Repository and letting every layer arbitrarily modify Entities easily leads to performance, transaction, and domain consistency issues.

This lesson explains how to separate those two flows in Java, Spring Data JPA, and a shared relational database. This is a form of **application-level read/write separation** (commonly called *lightweight CQRS*); it does not require two databases, a message broker, or a distributed architecture.

## 1. Identifying the Two Types of Work

Suppose an order management application needs to perform:

- **Read tasks:** search orders by customer, status, time range, and product; paginate lists; aggregate revenue by customer.
- **Write tasks:** confirm an order, add an order line, cancel an order; verify state transition conditions and ensure all changes execute within one transaction.

The two types of tasks have different requirements:

| Aspect | Read query (query) | Domain mutation (command) |
| --- | --- | --- |
| Purpose | Return data matching a screen or report shape | Preserve invariants and valid state transitions |
| Typical output | DTO, projection, paginated result, statistics | Command outcome or identifier |
| Loaded data | Only columns and associations needed for display | Aggregate/Entity needed to check rules |
| Transaction | Usually a read-only transaction | Write transaction, dirty checking, or new persistence |
| Query style | Dynamic filtering, joins, EXISTS, GROUP BY, pagination | Load aggregate by identifier, lock, or version |
| Optimization criteria | Read speed, row count, and transferred data | Business correctness, consistency, conflict handling |

A search query may join multiple tables and return a DTO row; that does not mean loading the entire Entity graph. Conversely, a status change must go through a domain method, even if it could be executed quickly with a raw UPDATE statement.

## 2. Responsibility Boundaries to Design

One way to organize packages:

~~~text
com.example.orders
├── domain
│   ├── Order.java                  # Aggregate and invariants
│   ├── OrderLine.java
│   └── OrderStatus.java
├── command
│   ├── OrderRepository.java       # Load/save aggregate
│   └── OrderCommandService.java   # Coordinate write transactions
└── query
    ├── OrderSearchFilter.java     # Search criteria
    ├── OrderSummary.java          # DTO returned for screen
    ├── OrderReadRepository.java   # Read JPQL/Criteria/SQL
    └── OrderQueryService.java     # Coordinate read tasks
~~~

Main dependency flow:

~~~text
HTTP/API
  ├── Command endpoint → OrderCommandService → OrderRepository → Order (aggregate)
  └── Query endpoint   → OrderQueryService   → OrderReadRepository → OrderSummary
                                                        │
                                                  Same database
~~~

**OrderRepository** serves the aggregate lifecycle and operations that genuinely require an Entity managed by the persistence context. **OrderReadRepository** only retrieves data, returning a clear read model to the caller. Both can share the same EntityManagerFactory and datasource, yet maintain distinct interfaces and responsibilities.

Not every business class needs both types of Repositories. Separate them only when a clear divergence emerges between read requirements and domain mutation requirements.

## 3. Write Flow: Protecting Rules with the Aggregate

Consider a domain with orders and order lines. An order can only be confirmed while still pending, with at least one line item and a positive total amount.

**OrderStatus.java**

~~~java
package com.example.orders.domain;

public enum OrderStatus {
    PENDING, CONFIRMED, CANCELLED
}
~~~

**Order.java** (Java 17, Jakarta Persistence):

~~~java
package com.example.orders.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status = OrderStatus.PENDING;

    @Column(name = "total_amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected Order() { } // JPA

    public Order(Long customerId, Instant createdAt) {
        if (customerId == null || createdAt == null) {
            throw new IllegalArgumentException("Customer and time are required");
        }
        this.customerId = customerId;
        this.createdAt = createdAt;
    }

    public void addLine(Long productId, int quantity, BigDecimal unitPrice) {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Only pending orders can be edited");
        }
        if (productId == null || quantity <= 0
                || unitPrice == null || unitPrice.signum() <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        lines.add(new OrderLine(this, productId, quantity, unitPrice));
        totalAmount = totalAmount.add(
            unitPrice.multiply(BigDecimal.valueOf(quantity))
        );
    }

    public void confirm() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Invalid order transition");
        }
        if (lines.isEmpty() || totalAmount.signum() <= 0) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

**OrderLine.java**

~~~java
package com.example.orders.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() { } // JPA

    OrderLine(Order order, Long productId, int quantity, BigDecimal unitPrice) {
        this.order = order;
        this.productId = productId;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }
}
~~~

Here there is no public setter for the **status** field. Important mutations go through **confirm()** and **addLine()** so rules stay centralized in the domain. In a real system, currency rules, rounding, inventory, and access control must also be added as required by the business.

Repository serving the write flow:

**OrderRepository.java**

~~~java
package com.example.orders.command;

import com.example.orders.domain.Order;
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<Order, Long> {
    @EntityGraph(attributePaths = "lines")
    @Query("select o from Order o where o.id = :id")
    Optional<Order> findForConfirmation(@Param("id") Long id);
}
~~~

**OrderCommandService.java**

~~~java
package com.example.orders.command;

import com.example.orders.domain.Order;
import jakarta.persistence.EntityNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirm(long orderId) {
        Order order = orders.findForConfirmation(orderId)
            .orElseThrow(() -> new EntityNotFoundException("Order not found"));
        order.confirm();
        // order is managed: JPA dirty checking will persist the state on flush.
    }
}
~~~

**Why not UPDATE status directly?** A statement like UPDATE orders SET status = 'CONFIRMED' WHERE id = ? can bypass line-item checks, previous status validation, domain events, and version management logic. For state transitions with business meaning, load the aggregate, invoke domain behavior, and commit the transaction. Direct bulk updates are only appropriate when you have proven the operation does not need the corresponding rules and have accounted for persistence context synchronization.

The **@Version** annotation helps detect concurrent updates via optimistic locking: when two transactions both read the old version, one transaction can fail on flush/commit after the other finishes. The application must handle conflicts according to business rules; do not automatically retry every command, as some commands produce side effects outside the database.

The example uses **@EntityGraph** to fetch the order lines required for confirmation checks. Do not apply eager fetching to every query just because one command needs that data.

## 4. Read Flow: Returning DTOs Tailored to Usage Needs

An order management screen needs to display five fields: ID, customer, status, total amount, and creation date. It does not need an **Order** Entity with all **OrderLine** items in the persistence context.

**OrderSummary.java**

~~~java
package com.example.orders.query;

import com.example.orders.domain.OrderStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummary(
    Long id,
    Long customerId,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) { }
~~~

**OrderSearchFilter.java**

~~~java
package com.example.orders.query;

import com.example.orders.domain.OrderStatus;
import java.time.Instant;

public record OrderSearchFilter(
    Long customerId,
    OrderStatus status,
    Long productId,
    Instant fromInclusive,
    Instant toExclusive
) { }
~~~

The query below handles optional filters; specifically, the product condition uses **EXISTS** to avoid duplicating orders when an order has multiple matching lines. Both queries share the same WHERE clause: one fetches a page of DTOs, and one counts the total number of orders.

**OrderReadRepository.java**

~~~java
package com.example.orders.query;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Repository;

@Repository
public class OrderReadRepository {
    @PersistenceContext
    private EntityManager em;

    public Page<OrderSummary> search(OrderSearchFilter filter, Pageable pageable) {
        List<String> predicates = new ArrayList<>();
        Map<String, Object> params = new HashMap<>();

        if (filter.customerId() != null) {
            predicates.add("o.customerId = :customerId");
            params.put("customerId", filter.customerId());
        }
        if (filter.status() != null) {
            predicates.add("o.status = :status");
            params.put("status", filter.status());
        }
        if (filter.productId() != null) {
            predicates.add(
                "exists (select l.id from OrderLine l " +
                "where l.order = o and l.productId = :productId)"
            );
            params.put("productId", filter.productId());
        }
        if (filter.fromInclusive() != null) {
            predicates.add("o.createdAt >= :fromInclusive");
            params.put("fromInclusive", filter.fromInclusive());
        }
        if (filter.toExclusive() != null) {
            predicates.add("o.createdAt < :toExclusive");
            params.put("toExclusive", filter.toExclusive());
        }

        String where = predicates.isEmpty()
            ? ""
            : " where " + String.join(" and ", predicates);

        String select = "select new com.example.orders.query.OrderSummary(" +
            "o.id, o.customerId, o.status, o.totalAmount, o.createdAt) " +
            "from Order o";

        TypedQuery<OrderSummary> dataQuery = em.createQuery(
            select + where + " order by o.createdAt desc, o.id desc",
            OrderSummary.class
        );
        TypedQuery<Long> countQuery = em.createQuery(
            "select count(o.id) from Order o" + where,
            Long.class
        );

        params.forEach((name, value) -> {
            dataQuery.setParameter(name, value);
            countQuery.setParameter(name, value);
        });

        dataQuery.setFirstResult(Math.toIntExact(pageable.getOffset()));
        dataQuery.setMaxResults(pageable.getPageSize());

        return new PageImpl<>(
            dataQuery.getResultList(),
            pageable,
            countQuery.getSingleResult()
        );
    }
}
~~~

**OrderQueryService.java**

~~~java
package com.example.orders.query;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    private final OrderReadRepository orders;

    public OrderQueryService(OrderReadRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Page<OrderSummary> search(OrderSearchFilter filter, Pageable pageable) {
        if (pageable.getPageSize() > 100) {
            throw new IllegalArgumentException("Page size exceeds 100");
        }
        if (filter.fromInclusive() != null && filter.toExclusive() != null
                && !filter.fromInclusive().isBefore(filter.toExclusive())) {
            throw new IllegalArgumentException("Invalid date range");
        }
        return orders.search(filter, pageable);
    }
}
~~~

Notable points:

1. **DTO projection** selects only the declared columns; the caller does not hold an Entity that can be unintentionally mutated or trigger lazy loading.
2. **Parameterization** via setParameter() prevents input data from becoming JPQL fragments. The WHERE clause is assembled from fixed fragments controlled by the developer.
3. **Stable pagination** orders by createdAt and adds id as a tie-breaker. The example uses a fixed order; if the API accepts dynamic sorting, it must use an allowlist of permitted fields and directions instead of concatenating user strings directly into JPQL.
4. **@Transactional(readOnly = true)** states the read intent and may enable optimizations depending on Spring/JPA provider. It is not a database authorization mechanism that blocks writes.
5. **The count query** must reflect the exact same filter conditions and remain unaffected by joins that multiply rows. For infinite-scroll APIs, Slice or a cursor can be used to avoid counting total rows if the UI does not need a total count.

The illustrative query uses dynamic JPQL for readability. When criteria become more complex, predicate construction can move to **Criteria API**, **Specification**, **Querydsl**, or **jOOQ/JdbcTemplate** for specialized SQL queries. The choice of read tooling does not force changes to the write domain.

## 5. When Should a Query Live in a Dedicated Read Repository?

A reporting query might aggregate revenue by customer:

~~~jpql
select o.customerId, count(o.id), sum(o.totalAmount)
from Order o
where o.status = :confirmedStatus
  and o.createdAt >= :fromInclusive
  and o.createdAt < :toExclusive
group by o.customerId
order by sum(o.totalAmount) desc
~~~

This query reads aggregated metrics, not a request to edit an **Order**. It should be encapsulated in a read repository and mapped to a reporting DTO with fields customerId, orderCount, and totalRevenue. Currency units, recognition timestamps, and whether revenue deducts refunds must be explicitly defined by business policy rather than treating SUM as a default revenue definition.

Cases where a separate query class should be preferred:

- Screens with many filters, pagination, statistics, or sorting that require tuned SQL execution plans.
- Queries combining data from multiple aggregates to build a single view.
- Read outputs differing significantly from Entity structure, such as summary tables and charts.
- API endpoints needing to load large volumes of data quickly without dirty checking each Entity.

For simple aggregate lookups to execute a command, **findById()** on the write Repository remains appropriate. Do not add an extra read layer just to rename methods.

## 6. Common Mistakes

| Problematic approach | Consequence | Fix |
| --- | --- | --- |
| findAll() followed by Java Stream filtering | Pulls unnecessary data into memory, hard to paginate | Filter in the database, return paged DTOs |
| Returning Entities directly to controller/UI | Leaks domain structure, lazy loading outside transaction | Use read DTOs/projections |
| JOIN FETCH on a collection then paginating immediately | Produces multiple SQL rows per aggregate, wrong pagination or in-memory paging | Use projections; or paginate IDs first and load details in a separate step |
| Putting multi-criteria search into the write Repository | Repository bloats, obscures business boundaries | Separate read repository and search filter |
| Using @Modifying UPDATE for domain state transitions | Bypasses aggregate behavior and can desynchronize persistence context | Route commands through domain methods inside a transaction |
| Loading the entire relationship graph just to display a few fields | Wastes I/O, increases N+1 risk | Select only needed columns, use EXISTS/DTO, measure generated SQL |
| Concatenating client-sent sort/filter directly into JPQL/SQL | Injection risk or unintended queries | Bind values; whitelist column names and sort directions |

In particular, do not treat a **Repository** as the place for all system SQL and all business rules. The write Repository provides access to aggregates; behaviors such as confirming or canceling an order belong to the domain, while the service coordinates transactions, authorization, and required dependencies.

## 7. Transactions, Concurrency, and Data Consistency

**For commands:** open a transaction for an atomic business operation; read required state; invoke domain methods; let JPA flush on commit. Use **@Version** or pessimistic locking when concurrency rules demand it. Database constraints (appropriate foreign keys, unique constraints, and check constraints) remain a vital layer of protection alongside domain validation.

**For queries:** read within a clear transaction boundary and return DTOs before the transaction ends. If multiple queries must observe the same snapshot, evaluate isolation levels and database capabilities; a plain readOnly annotation does not guarantee a consistent snapshot across multiple reads.

**For multi-tenant access:** both read and write flows must restrict data to the authenticated user's tenant/permissions. Never treat client-supplied customerId/tenantId as sufficient authorization. When loading a write aggregate by ID, verify the user has permission to operate on that aggregate.

**For separate read/write databases:** if read replicas, caches, or asynchronously updated projections are introduced later, read results may lag behind write commits. In that case, explicitly design acceptable staleness, read-after-write semantics, and retry/idempotency mechanisms. In this lesson's single-database direct-query examples, distributed CQRS synchronization lag does not exist by default.

## 8. Optimizing Performance Per Flow

For the read flow, observe the actual SQL instead of looking only at JPQL:

1. Measure query count, execution time, and returned row count; check for **N+1**.
2. Use EXPLAIN/EXPLAIN ANALYZE for your DBMS to inspect execution plans and index usage.
3. Evaluate indexes matching real filters, such as on **orders(customer_id, created_at, id)** and **order_lines(product_id, order_id)**. Index choices depend on data statistics, selectivity, and the database; avoid creating every column combination.
4. For very deep offsets, consider **keyset pagination** based on the pair (createdAt, id) and corresponding cursor predicates; ensure unique ordering and safe cursor transport.
5. If GROUP BY reports become too heavy, consider summary tables or materialized views with refresh policies after measuring actual demand.

For the write flow, measure transaction duration, number of loaded entities, and number of updates. Scope transactions to a single command; avoid calling slow network services while holding database locks. Optimize association loading **per use case**, such as an EntityGraph for order confirmation without applying it broadly to all search APIs.

## 9. Testing by Responsibility

**Command tests** should verify invariants: empty orders cannot be confirmed, confirmed orders cannot accept new lines, illegal state transitions are rejected, and valid commands persist after flush/commit. Also test **@Version** conflicts across two transactions when concurrent updates are supported.

**Query tests** should seed data with multiple orders, multiple lines, and multiple statuses to verify: optional filters, time boundaries [fromInclusive, toExclusive), EXISTS not producing duplicate rows, matching total counts, and stable page ordering. Integration tests against a database matching the runtime environment help catch JPQL/SQL, datetime type, and pagination differences.

**Architecture tests** should examine conventions such as: read controllers depend only on QueryService; commands do not update status via setters from outside the domain; read DTOs do not expose JPA Entities to the API. These design conventions can be verified via code review or architecture testing tools when the project grows large enough.

## 10. Criteria for Choosing the Degree of Separation

First, keep a simple JPA Repository if the system only needs small CRUD operations and queries do not diverge significantly. When search or reporting screens begin introducing distinct filtering, projection, and performance demands, create a **read repository** with DTOs and a query service. Only consider a separate read database, event-driven projections, or full CQRS when real requirements for read load, deployment, latency, or independent scaling justify it.

The core design principle is that **state-mutating commands protect domain invariants, while read queries remain free to optimize for the required output shape**. This boundary makes JPA code easier to understand, avoids unnecessary Entity loading, and keeps business logic in its proper place.
