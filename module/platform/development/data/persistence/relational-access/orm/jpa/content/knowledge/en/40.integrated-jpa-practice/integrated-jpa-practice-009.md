# Detecting and Resolving N+1 Queries with Fetch Join or Entity Graph

When using **JPA/Hibernate** to access relational data, a query returning a list of entities can inadvertently trigger dozens, hundreds, or thousands of extra SQL queries as the program traverses associations. This is the **N+1 queries problem**: one query fetches N root records, followed by a wave of additional queries fetching associated data for each record.

This hands-on guide shows how to **reproduce N+1 behavior, locate where extra queries originate, resolve them using JPQL `JOIN FETCH` or JPA `EntityGraph`, and verify executed SQL counts**. Beyond a simple `@ManyToOne` association, it covers collection associations, pagination, and scenarios where fetch joins should not be applied blindly.

## 1. When Does N+1 Actually Occur?

Suppose an order management application tracks `PurchaseOrder` entities, each referencing a `Customer`. To display a list of order IDs and customer names, we write:

```java
List<PurchaseOrder> orders = orderRepository.findAll();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getId() + " - " + order.getCustomer().getName()
    );
}
```

With the `customer` association fetched lazily, Hibernate may execute:

```sql
-- Query 1: fetch N orders.
SELECT id, customer_id, status
FROM purchase_orders;

-- Additional queries as each customer's name is accessed.
SELECT id, name FROM customers WHERE id = ?;
SELECT id, name FROM customers WHERE id = ?;
SELECT id, name FROM customers WHERE id = ?;
-- ... potentially up to N queries if there are N distinct customers.
```

With 100 orders across 100 distinct customers, we typically observe **1 + 100 SQL SELECTs**. If multiple orders share the same customers, the persistence context reuses already loaded entities and issues fewer queries. `@BatchSize`, second-level caching, or other fetch configurations also alter the exact count. Thus **N+1 describes an access pattern capable of firing one extra query per entity**, not a guarantee that every run emits literally N+1 SQL statements.

N+1 also frequently occurs when accessing collections:

```java
List<PurchaseOrder> orders = orderRepository.findAll();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If `lines` is uninitialized, Hibernate may query `order_lines` separately for each order. This is especially insidious when the traversal happens while **mapping entities to DTOs or serializing JSON**, making repository code appear at a glance to run only a single query.

### 1.1. Why Does It Hurt Performance?

Any single SQL query may execute very quickly, yet N sequential queries pay repeated overhead for statement preparation, database network round trips, connection handling, and I/O waits. Total execution time generally scales with record count:

| Orders | Root Query | Potential Associated Queries | Illustrative Total SQL |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 10 | 1 | 10 | 11 |
| 100 | 1 | 100 | 101 |
| 1,000 | 1 | 1,000 | 1,001 |

This table assumes each order points to a distinct uncached customer with no batch fetching enabled. Even when the database executes individual queries in sub-millisecond time, hundreds of network round trips can slow an API down substantially.

## 2. Practice Data Model

We use Spring Boot 3+, Spring Data JPA, and Hibernate 6 with three tables:

- `customers`: customer details.
- `purchase_orders`: orders, with column `customer_id`.
- `order_lines`: order line items, with column `order_id`.

Relationships illustrated:

```mermaid
erDiagram
    CUSTOMERS ||--o{ PURCHASE_ORDERS : places
    PURCHASE_ORDERS ||--o{ ORDER_LINES : contains

    CUSTOMERS {
        BIGINT id PK
        VARCHAR name
    }
    PURCHASE_ORDERS {
        BIGINT id PK
        BIGINT customer_id FK
        VARCHAR status
    }
    ORDER_LINES {
        BIGINT id PK
        BIGINT order_id FK
        INT quantity
    }
```

The entity code below focuses on mappings needed for this lab. You can place each class in its own Java file; examples assume standard `java.util.*` and `jakarta.persistence.*` imports.

### 2.1. `Customer` Entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Customer() {}

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

### 2.2. `PurchaseOrder` Entity

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer, OrderStatus status) {
        this.customer = customer;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

### 2.3. `OrderLine` Entity and Enum

```java
import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(PurchaseOrder order, int quantity) {
        this.order = order;
        this.quantity = quantity;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

```java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

**Why use `FetchType.LAZY`?** For `@ManyToOne`, JPA's default is `EAGER`; declaring `LAZY` lets you decide association fetching explicitly per query. For `@OneToMany`, the default is already `LAZY`, though stating it explicitly improves readability.

Crucially, **LAZY does not solve N+1 by itself**. LAZY merely defers loading until the association is accessed; if a mapper reads `customer.name` for every order, each access still risks issuing an extra SQL statement. Switching everything to `EAGER` is no solution either: it can bloat unrelated SQL queries or still trigger secondary selects depending on query shape and provider.

## 3. Reproducing N+1 in Repository and Service

A Spring Data JPA repository method fetching orders by status:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(OrderStatus status);
}
```

Output DTO definition:

```java
public record OrderRow(
    Long orderId,
    OrderStatus status,
    String customerName
) {}
```

Initial service method:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<OrderRow> listNaive(OrderStatus status) {
        return orders.findByStatus(status).stream()
            .map(order -> new OrderRow(
                order.getId(),
                order.getStatus(),
                order.getCustomer().getName()
            ))
            .toList();
    }
}
```

Running `listNaive(OrderStatus.PAID)` can trigger an individual customer query per order via `order.getCustomer().getName()`.

**Why annotate the service with `@Transactional(readOnly = true)`?** While the mapper executes inside the transaction, entities remain managed by the persistence context and can initialize lazy associations. `readOnly = true` fits read workloads, yet does not force Hibernate to coalesce queries. If mapping ran after the transaction/persistence context closed, you would hit `LazyInitializationException` rather than just N+1. Fetch required associations proactively **inside the query scope** rather than relying on Open Session in View to mask the problem.

### 3.1. Preparing Data to Observe the Effect Clearly

Seed 20 `PAID` orders, each belonging to a **distinct** customer, with 2–3 `OrderLine` records per order. Separating customers makes lazy fetch counts easy to spot.

After seeding, perform `flush` and `clear` or start a fresh transaction/persistence context before measuring. If you `persist` customers and orders and immediately query within the same persistence context, JPA keeps those customers cached in memory, hiding secondary queries during measurement.

Illustrative fixture:

```text
Customer 1 -- Order 101 -- Line 1, Line 2
Customer 2 -- Order 102 -- Line 3, Line 4
Customer 3 -- Order 103 -- Line 5, Line 6
...
Customer 20 -- Order 120 -- Line 39, Line 40
```

Across 20 orders without caching or batching, expect roughly 21 SQL statements: 1 query for orders plus 20 queries for customers. Measure exact numbers via logs or instrumentation.

## 4. Detecting N+1 Using SQL Logs

To observe SQL in Spring Boot, temporarily enable logging in your dev profile:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE

spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
```

Meaning of each setting:

- `org.hibernate.SQL=DEBUG`: prints SQL statements prepared by Hibernate.
- `org.hibernate.orm.jdbc.bind=TRACE`: in Hibernate 6, logs bound parameter values so repeated identical SQL shapes can be distinguished.
- `hibernate.generate_statistics=true`: enables Hibernate's statistics counters for measuring statement counts.

**Enable bind tracing only in safe environments**, as parameter values may contain PII or sensitive data. Full SQL logging can also swell log volume and slow execution. In Hibernate 5, the bind-parameter logger name differs (e.g., `org.hibernate.type.descriptor.sql.BasicBinder`).

Example log output:

```text
Hibernate: select o.id,o.customer_id,o.status
           from purchase_orders o
           where o.status=?

Hibernate: select c.id,c.name from customers c where c.id=?
Hibernate: select c.id,c.name from customers c where c.id=?
Hibernate: select c.id,c.name from customers c where c.id=?
...
```

In real logs, customer `SELECT` statements often interleave with service processing. The key signature is **the exact same SQL template repeating consecutively with varying `id` values**.

Another N+1 shape involves collections:

```text
Hibernate: select o.id,o.customer_id,o.status from purchase_orders o ...
Hibernate: select l.id,l.order_id,l.quantity from order_lines l where l.order_id=?
Hibernate: select l.id,l.order_id,l.quantity from order_lines l where l.order_id=?
...
```

### 4.1. Don't Jump to Conclusions from Raw Log Line Count Alone

An endpoint may validly run multiple distinct SQL queries for legitimate reasons. N+1 is identified by the **scaling relationship between root row count and secondary query count**. A strong diagnostic test measures the same endpoint with 1, 10, 50, and 100 orders. If SQL counts climb nearly linearly with order count solely from reading an association, you have a clear signal.

Watch for confounding factors: persistence context first-level cache, second-level cache, batch fetching, Spring Data pagination count queries, callbacks, and auditing queries. Compare fetch strategies using identical datasets, identical cache modes, and identical DTO access paths.

## 5. Solution 1 — Resolving N+1 with JPQL `JOIN FETCH`

`JOIN FETCH` is **JPQL** syntax instructing the provider to load an association alongside the root entity within the same query. Instead of loading orders first and fetching customers later, you declare the needed association upfront.

Add a repository method:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("""
       select o
       from PurchaseOrder o
       join fetch o.customer
       where o.status = :status
       order by o.id
       """)
List<PurchaseOrder> findByStatusWithCustomer(
    @Param("status") OrderStatus status
);
```

This adds a method to `PurchaseOrderRepository` declared earlier. In the service, swap in the new repository method:

```java
@Transactional(readOnly = true)
public List<OrderRow> listWithFetchJoin(OrderStatus status) {
    return orders.findByStatusWithCustomer(status).stream()
        .map(order -> new OrderRow(
            order.getId(),
            order.getStatus(),
            order.getCustomer().getName()
        ))
        .toList();
}
```

Typical generated SQL:

```sql
SELECT o.id, o.status, o.customer_id,
       c.id, c.name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?
ORDER BY o.id;
```

All associated customers are hydrated upfront; reading `customer.getName()` no longer fires per-customer selects. In a straightforward `ManyToOne` case, this typically reduces the entire list to **one SQL SELECT**.

### 5.1. How `JOIN FETCH` Differs from Plain `JOIN`

This query means something quite different:

```java
@Query("""
       select o
       from PurchaseOrder o
       join o.customer c
       where c.name like concat(:prefix, '%')
       """)
List<PurchaseOrder> findByCustomerNamePrefix(
    @Param("prefix") String prefix
);
```

`join o.customer c` uses the association for **filtering**, without instructing the provider to populate `o.customer` on the returned entities. If the mapper subsequently calls `o.getCustomer().getName()`, secondary queries can still occur.

Use `join fetch o.customer` when your goal is actually loading the association; if you need both filtering and fetching, structure the query within JPQL and provider rules.

### 5.2. `INNER JOIN FETCH` vs. `LEFT JOIN FETCH`

- `join fetch o.customer` performs an inner join; orders without a customer are excluded from results.
- `left join fetch o.customer` preserves orders even when no customer is linked.

In our model, `optional = false` and a `NOT NULL` foreign key make an inner join appropriate. For optional associations, `left join fetch` preserves root records safely:

```java
@Query("""
       select o
       from PurchaseOrder o
       left join fetch o.customer
       where o.status = :status
       """)
List<PurchaseOrder> findAllWithOptionalCustomer(
    @Param("status") OrderStatus status
);
```

### 5.3. Scope of Impact

A fetch join affects **only the query where it is declared**. You do not need to change the entity's global fetch policy to EAGER. Other screens reading only `order.id` or `order.status` continue avoiding unnecessary customer loads.

Be careful **not to combine `select new SomeDto(...)` with an invalid `join fetch` on an owner entity omitted from the SELECT clause**. When an endpoint needs only a few scalar columns without entity behavior, a DTO projection with plain `join` is simpler; fetch joins fit scenarios needing managed root entities alongside associations.

## 6. Solution 2 — Resolving N+1 with JPA `EntityGraph`

Entity graphs declare **which associations to fetch for a repository call** without embedding `JOIN FETCH` inside JPQL. This keeps filtering/sorting queries clean while specifying the fetch plan separately.

With Spring Data JPA:

```java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@EntityGraph(attributePaths = {"customer"})
@Query("""
       select o
       from PurchaseOrder o
       where o.status = :status
       order by o.id
       """)
List<PurchaseOrder> findByStatusWithCustomerGraph(
    @Param("status") OrderStatus status
);
```

In the service:

```java
@Transactional(readOnly = true)
public List<OrderRow> listWithEntityGraph(OrderStatus status) {
    return orders.findByStatusWithCustomerGraph(status).stream()
        .map(order -> new OrderRow(
            order.getId(),
            order.getStatus(),
            order.getCustomer().getName()
        ))
        .toList();
}
```

With Hibernate, an entity graph for a to-one association like `customer` usually translates into a SQL JOIN. Still, **a JPA entity graph describes a fetch plan rather than mandating a specific SQL JOIN strategy**: providers may use alternate fetching mechanisms, so always verify actual SQL.

### 6.1. Declaring Graphs on the Entity

When several use cases need the same association set, declare `@NamedEntityGraph` on the entity:

```java
@Entity
@Table(name = "purchase_orders")
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
public class PurchaseOrder {
    // Fields and methods as shown earlier.
}
```

Then reference it:

```java
@EntityGraph(value = "PurchaseOrder.withCustomer")
@Query("select o from PurchaseOrder o where o.status = :status")
List<PurchaseOrder> findWithNamedGraph(
    @Param("status") OrderStatus status
);
```

Both approaches achieve the same goal: `attributePaths` is concise per query, while named graphs work well for reuse and multi-level graphs.

### 6.2. `FETCH` Graph vs. `LOAD` Graph

JPA distinguishes two graph modes:

| Graph Type | Semantics |
| --- | --- |
| **Fetch graph** (`jakarta.persistence.fetchgraph`) | Listed attributes are eagerly fetched; unlisted attributes are treated as LAZY per spec, though providers may still fetch additional ones |
| **Load graph** (`jakarta.persistence.loadgraph`) | Listed attributes are eagerly fetched; unlisted attributes retain their default mapping fetch policy |

In Spring Data JPA, configure it via:

```java
@EntityGraph(
    attributePaths = {"customer"},
    type = EntityGraph.EntityGraphType.FETCH
)
List<PurchaseOrder> findByStatusOrderByIdAsc(OrderStatus status);
```

This shows a separate method demonstrating `type`; avoid duplicating signatures alongside non-graph methods in the same repository. The FETCH vs. LOAD distinction matters most when entities already declare some EAGER associations. Since providers may optimize or eagerly load additional attributes, test actual behavior rather than assuming exact SQL counts.

### 6.3. Choosing Fetch Join vs. Entity Graph

| Criterion | JPQL `JOIN FETCH` | JPA `EntityGraph` |
| --- | --- | --- |
| Expression style | Fetch plan embedded in JPQL | Fetch plan in annotation or named graph |
| Controlling join type | Explicitly write `join fetch` / `left join fetch` | Does not specify SQL JOIN syntax directly |
| Reusability | Bound to one specific query | Reusable via named graphs |
| Readability | Immediately shows joined associations in JPQL | Separates query filtering from fetch plan |
| Requires SQL measurement | Yes | Yes |
| Typical fit | Queries needing explicit join/filter/fetch control | Repositories exposing varied association views |

Both mechanisms are valid. Pick based on query style, performance targets, and team conventions. Avoid layering both a fetch join and an entity graph onto the same association redundantly.

## 7. N+1 with `@OneToMany` Collections

Suppose an API returns order ID, customer name, and all order lines. Initial code:

```java
@Transactional(readOnly = true)
public List<OrderDetail> listDetailsNaive(OrderStatus status) {
    return orders.findByStatus(status).stream()
        .map(order -> new OrderDetail(
            order.getId(),
            order.getCustomer().getName(),
            order.getLines().stream()
                .map(line -> new LineRow(line.getQuantity()))
                .toList()
        ))
        .toList();
}

public record LineRow(int quantity) {}

public record OrderDetail(
    Long id,
    String customerName,
    List<LineRow> lines
) {}
```

This can trigger N+1 for customers **and** another N+1 for lines—a severe bottleneck at scale.

### 7.1. Collection Fetch Join

Add a repository method:

```java
@Query("""
       select distinct o
       from PurchaseOrder o
       left join fetch o.customer
       left join fetch o.lines
       where o.status = :status
       order by o.id
       """)
List<PurchaseOrder> findDetailsWithFetchJoin(
    @Param("status") OrderStatus status
);
```

Here, a single SQL query returns multiple **physical result rows** per order. An order with 3 lines produces 3 rows repeating the order columns. Hibernate reconstructs entity references and collections inside the persistence context from those rows. `distinct` in JPQL signals deduplication of root entities. In Hibernate 6, ORM-level deduplication for fetch joins is applied automatically, though exact SQL emission of `distinct` varies across providers and versions.

**Never equate "one SQL query" with "low data transfer".** Joining across large collections multiplies row counts, inflating network payloads and ORM hydration cost. Simultaneously fetch-joining two bag collections (`List` mappings without an explicit order column) can also trigger Hibernate's `MultipleBagFetchException`. Limit fetched associations strictly to what the screen requires.

### 7.2. Collection Entity Graph

You can write:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
@Query("""
       select o
       from PurchaseOrder o
       where o.status = :status
       """)
List<PurchaseOrder> findDetailsWithGraph(
    @Param("status") OrderStatus status
);
```

The graph states required data, yet **does not guarantee low SQL count or low row count**. On large collections, providers may still emit multi-row JOINs or separate selects. Always measure SQL counts, timing, heap usage, and result set cardinality.

### 7.3. Never Use Collection Fetch Joins for Direct Pagination

A frequent mistake:

```java
@Query("""
       select o
       from PurchaseOrder o
       left join fetch o.lines
       where o.status = :status
       """)
Page<PurchaseOrder> findPageWithLines(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

**Avoid this pattern.** SQL `LIMIT/OFFSET` acts on joined rows, whereas collection fetch joins multiply rows per order. Hibernate may log a warning and paginate in memory (loading vast amounts of data) or throw an exception depending on configuration. Additionally, the count query cannot fetch associations without selecting an owner entity.

In Hibernate, enable this fail-fast guard so dangerous queries fail loudly instead of silently paging in memory:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        query:
          fail_on_pagination_over_collection_fetch: true
```

This property is Hibernate-specific (`hibernate.query.fail_on_pagination_over_collection_fetch`).

## 8. Safe Pagination with Collections

The standard solution uses **two steps**: paginate strictly over root order IDs first, then fetch associations for just that page's IDs without `Pageable`.

### 8.1. Repository Method Paging IDs

```java
@Query(
    value = """
            select o.id
            from PurchaseOrder o
            where o.status = :status
            """,
    countQuery = """
                 select count(o)
                 from PurchaseOrder o
                 where o.status = :status
                 """
)
Page<Long> findPageIdsByStatus(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

Always provide a deterministic sort order, e.g.:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Direction.ASC, "id")
);
```

Ascending ID works cleanly when no other order is specified. When sorting by non-unique fields, append `id` as a tie-breaker; note that under concurrent inserts/deletes, offset pagination can still drift across pages and may call for keyset pagination.

### 8.2. Repository Method Fetching Details for Page Orders

```java
@Query("""
       select distinct o
       from PurchaseOrder o
       left join fetch o.customer
       left join fetch o.lines
       where o.id in :ids
       """)
List<PurchaseOrder> findDetailsByIds(
    @Param("ids") Collection<Long> ids
);
```

The ID list is capped by the page size, limiting details strictly to the current page (though physical SQL row count still scales with each order's lines).

### 8.3. Service Preserving Original Page Order and Metadata

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.transaction.annotation.Transactional;
import java.util.Collection;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

@Transactional(readOnly = true)
public Page<OrderDetail> pageDetails(
        OrderStatus status, Pageable pageable) {

    Page<Long> idPage = orders.findPageIdsByStatus(status, pageable);

    if (idPage.isEmpty()) {
        return idPage.map(id -> {
            throw new IllegalStateException("No IDs in an empty page");
        });
    }

    Map<Long, PurchaseOrder> byId = orders
        .findDetailsByIds(idPage.getContent())
        .stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity()
        ));

    return idPage.map(id -> {
        PurchaseOrder order = byId.get(id);
        if (order == null) {
            throw new IllegalStateException(
                "Order vanished while loading details: " + id
            );
        }
        return new OrderDetail(
            order.getId(),
            order.getCustomer().getName(),
            order.getLines().stream()
                .map(line -> new LineRow(line.getQuantity()))
                .toList()
        );
    });
}
```

`Page.map(...)` preserves page number, page size, and totals. Because `IN (:ids)` does not preserve input list ordering in SQL, we map over `idPage.getContent()` to restore exact page order while building DTOs.

Even inside one `readOnly` transaction, default isolation levels can allow concurrent commits between the two SELECTs, potentially deleting or changing an order. This snippet detects a missing ID and fails explicitly; production systems may adopt snapshot isolation, graceful omission, or retry policies per consistency needs.

For to-one associations, fetch joins are **generally** pagination-compatible because each root matches at most one associated row—still inspect generated SQL, filters, and counts. The primary hazard illustrated above is fetch-joining **to-many collections**.

## 9. Measuring Impact with Hibernate Statistics

Hibernate statistics expose prepared statement counts, entity fetches, collection fetches, and more for comparing implementations:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

// Example code inside an integration test.
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();

entityManager.flush();
entityManager.clear();     // Prevent already-loaded entities from hiding N+1.
statistics.clear();        // Reset counters for this measurement window.

List<OrderRow> rows =
    orderQueryService.listWithFetchJoin(OrderStatus.PAID);

long preparedStatements = statistics.getPrepareStatementCount();

System.out.println("Orders: " + rows.size());
System.out.println("Prepared statements: " + preparedStatements);
```

This assumes `entityManagerFactory`, `entityManager`, and `orderQueryService` are injected. `getPrepareStatementCount()` tracks JDBC prepared statements created by Hibernate in the measurement window; it differs from `getQueryExecutionCount()`, which does not count all secondary association selects the way many developers expect.

**Testing tips**:

- Enable `hibernate.generate_statistics=true` in test configuration.
- Seed fixtures before resetting counters so `INSERT`s and setup queries are excluded.
- Clear the persistence context (or use an isolated one) before measuring to avoid first-level cache masking.
- Keep DTO traversal identical across naive, fetch-join, and entity-graph variants.
- `SessionFactory` statistics are global; parallel tests contaminate counts. For strict per-request counts, use a DataSource proxy or JDBC tracing.
- If a test shares an outer transaction, call `flush()` and `clear()` after seeding—never call `clear()` between fetching entities and running a mapper that navigates lazy associations.

Illustrative expectations across 20 orders and 20 distinct customers without caching or batching:

| Access Pattern | Approximate Expected SQL SELECTs |
| --- | --- |
| `findByStatus` then read `customer.name` | Roughly 21 |
| `JOIN FETCH o.customer` | Roughly 1 |
| `@EntityGraph(attributePaths = "customer")` | Typically ~1 with Hibernate in simple cases |

These figures reflect **expectations for an illustrative setup**, not cross-provider guarantees. Verify with real logs and counters in your running environment.

### 9.1. Measure Overall Performance, Not Just SQL Count

Dropping from 101 SQL queries to 1 is encouraging, yet also measure:

- Endpoint **response latency** (p50/p95/p99).
- **Total rows** returned by the DB after JOINs.
- **Bytes transferred** between app and database.
- **Heap/memory** consumed by entities and collections.
- **Query count scaling** as page size grows.
- **DB load and connection hold duration**.

An overly wide fetch join can produce Cartesian products and fetch massive redundant payloads, making 1 SQL slower than a few well-batched queries. The real goal is fetching **exactly what the use case needs at balanced cost**, never dogmatically forcing every endpoint into 1 SQL query.

## 10. When NOT to Use Fetch Join

### 10.1. Only a Few Display Columns Are Needed

If an API returns only `orderId`, `status`, and `customerName` without needing managed entities, a DTO projection can be cleaner and leaner:

```java
@Query("""
       select new com.example.orders.OrderRow(
           o.id, o.status, c.name
       )
       from PurchaseOrder o
       join o.customer c
       where o.status = :status
       order by o.id
       """)
List<OrderRow> findOrderRows(
    @Param("status") OrderStatus status
);
```

Make sure the `com.example.orders.OrderRow` package path matches your record class. This is a JPQL constructor projection; no `fetch` keyword is needed because no entities are returned or traversed afterward.

### 10.2. Huge Collections

Orders containing thousands of lines should never blindly fetch every line merely to render a line count. Use count queries, aggregate projections, or a dedicated paginated line-items endpoint tailored to what the screen actually displays.

### 10.3. Multiple Collections Simultaneously

If an entity has `lines`, `payments`, and `shipments`, fetch-joining all three creates a multiplicative Cartesian product:

```text
1 order × 10 lines × 5 payments × 4 shipments = 200 SQL rows
```

Hibernate may also reject simultaneous bag fetches. Split loading into separate queries over selected order IDs, apply batch fetching, or structure the UI API cleanly in focused endpoints instead of transferring an enormous object graph.

### 10.4. Mutating Partially Filtered Collections

Conditional fetch joins on child elements demand extreme care: a collection may be populated partially yet appear initialized. Filtering for active lines inside a fetch join does not produce a complete collection safe for aggregate mutation. Whenever mutating an aggregate, load its collections faithfully according to domain invariants.

### 10.5. Sparsely Accessed Associations

If only 1% of orders ever inspect approver details, fetch-joining that association across 100% of orders wastes bandwidth and memory. Keep it LAZY, load via a dedicated query, or batch-fetch where N+1 actually manifests.

## 11. Complementary Alternatives and Their Limits

Beyond fetch joins and entity graphs, Hibernate provides helpful tools:

**Batch fetching.** Annotate entities or associations with `@BatchSize(size = 32)` or configure `hibernate.default_batch_fetch_size`. When multiple lazy proxies or collections initialize, Hibernate groups pending IDs into batched `IN (...)` queries instead of firing one per ID. Batching shrinks N+1 down to a handful of queries and helps when large collections or pagination rule out fetch joins. Measure on your provider to inspect actual batching behavior.

```java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 32)
public class Customer {
    // ...
}
```

**Second-level cache.** Reduces DB queries for frequently read reference data, though it does not fix an inherently chattier mapping pattern. Never cite low SQL counts caused by warm caches as proof that your fetch plan is sound.

**DTO projections.** For read-heavy screens needing few columns, projecting directly into DTOs cuts entity hydration overhead and avoids lazy traversal entirely. Verify correctness carefully when joining to-many relations.

**Secondary batch queries by ID.** Over a bounded page of IDs, a follow-up query with `WHERE id IN :ids` hydrates associations cleanly as shown in the pagination section.

These techniques complement each other; combine them based on query shape, data volume, caching semantics, and maintainability.

## 12. End-to-End Lab Walkthrough

Follow these stages in a dev environment with SQL logging enabled.

### Stage A — Observe the Baseline Problem

1. Seed 20 customers and 20 `PAID` orders, one distinct customer per order.
2. After seeding, `flush/clear` or open a new persistence context.
3. Invoke `listNaive(PAID)`.
4. Inspect logs: 1 query on `purchase_orders` followed by 20 queries on `customers`.
5. Record SQL count, latency, and DTO count.

Note that reading only `id` and `status` does not trigger lazy customer loading; adding `customer.name` in the mapper exposes the N+1 source.

### Stage B — Switch to Fetch Join

1. Add `findByStatusWithCustomer` using `join fetch o.customer`.
2. Update the service to call `listWithFetchJoin`.
3. Keep dataset, filters, and mapper unchanged.
4. Re-measure SQL count and verify DTO customer names match.
5. Scale from 20 to 100 orders and verify SQL count remains practically constant.

### Stage C — Switch to Entity Graph

1. Add `findByStatusWithCustomerGraph`.
2. Run `listWithEntityGraph`.
3. Compare SQL counts and plans against fetch join.
4. Experiment with `FETCH` vs. `LOAD` graphs on entities carrying other EAGER associations and compare SQL logs.

### Stage D — Expand to Collections

1. Add 2–3 `OrderLine` items per order.
2. Access `order.getLines()` in the DTO mapper.
3. Re-measure naive secondary query counts.
4. Add `left join fetch o.lines` or include `lines` in an entity graph.
5. Verify returned order counts and line counts per order remain accurate despite SQL JOIN row multiplication.

### Stage E — Pagination

1. Attempt paginating a collection fetch join in a test with `fail_on_pagination_over_collection_fetch` enabled and observe the warning/failure.
2. Replace with ID-page querying followed by `IN :ids` detail fetching.
3. Verify DTOs preserve the ID page's ordering alongside accurate `totalElements` and `pageNumber`.
4. Test first, middle, final, and empty pages.

### Stage F — Performance Evaluation

Record your observations in the table below:

| Run | Orders | SQL Count | p95 Latency | Notes |
| --- | ---: | ---: | ---: | --- |
| Naive | 20 | Measure & fill | Measure & fill | Lazy customer |
| Fetch join | 20 | Measure & fill | Measure & fill | To-one `JOIN FETCH` |
| Entity graph | 20 | Measure & fill | Measure & fill | `customer` graph |
| Naive + lines | 20 | Measure & fill | Measure & fill | Lazy collection |
| Fetch collection | 20 | Measure & fill | Measure & fill | Check JOIN row count |
| Page ID + fetch details | 20/page | Measure & fill | Measure & fill | ID page + detail query |

Don't chase "1 SQL" blindly everywhere. True success means query counts **do not grow uncontrollably with root row counts** and endpoints hit latency goals on realistic data.

## 13. Common Points of Confusion

**"I declared LAZY—why am I still hitting N+1?"** LAZY only postpones fetching until access time. Mappers, serializers, or views still fire one query per item unless associations are fetched upfront for that read use case.

**"Does switching to EAGER fix everything?"** No guarantee. EAGER bloats unrelated queries and, depending on query type and provider, may still trigger secondary selects. Keep mappings representative of lifecycle defaults, and apply fetch joins or graphs per query.

**"My query already has a JOIN—why is N+1 still happening?"** Plain `JOIN` filters without initializing the association; distinguish `join o.customer c` from `join fetch o.customer`. Check the exact association your DTO reads.

**"Does EntityGraph guarantee a single SQL JOIN?"** No. A graph states which attributes must be loaded; the provider picks the SQL execution strategy. Complex graphs or collections can emit different query shapes or row counts than assumed.

**"Does DISTINCT cure all JOIN issues?"** `DISTINCT` deduplicates root entities in JPQL results, yet **never removes SQL wire-transfer overhead** from to-many row multiplication. Do not use it to mask over-fetching.

**"Why couldn't dev reproduce N+1 before production hit it?"** Tiny dev data, shared customers, warm first-level caches, or second-level caching masked it. Seed diverse fixtures and clear contexts when measuring.

**"My mapper worked with OSIV enabled, then failed once OSIV was turned off—why?"** OSIV keeps the persistence context open during web/JSON serialization, letting lazy loads fire silently late and hiding N+1. Map DTOs inside transactional services and fetch needed associations before leaving the data layer.

**"Why did collection fetch-joining make the endpoint slower?"** A single query returning tens of thousands of multiplied rows burns bandwidth and memory. Lowering query count is only half the picture; payload size and heap usage matter equally.

**"Can `@EntityGraph` be used with `Page`?"** Yes—especially cleanly for to-one associations. With to-many collections, however, graphs carry the exact same in-memory pagination or error risks as collection fetch joins. Two-step ID pagination is far safer.

## 14. Technical Conclusion

N+1 happens when **code loads root entities and then sequentially fetches an association per entity**. The most reliable way to catch it is reproducing with diverse fixtures, inspecting SQL logs, counting prepared statements/executions, and tracing where mappers or serializers touch associations.

**JPQL `JOIN FETCH`** eagerly loads associations right inside a specific query and makes joins explicit. **JPA `EntityGraph`** decouples reusable fetch plans from query predicates. Both must be verified with real SQL measurements and used carefully around **to-many collections, high row counts, and pagination**.

For everyday read paths, identify which fields the DTO needs, load strictly those associations within the transaction, measure the actual SQL and payloads, and choose the balanced strategy. Done consistently, solving N+1 does far more than trim SQL counts—it stabilizes latency and throughput across your entire persistence layer.
