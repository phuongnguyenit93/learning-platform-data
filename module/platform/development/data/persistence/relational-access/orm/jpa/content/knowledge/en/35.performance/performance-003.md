# Reducing N+1 with Use-Case-Driven Read Plans in JPA

A Java application using JPA can invoke a single repository method yet generate dozens or hundreds of SQL queries. The most common phenomenon is the **N+1 query**: one query loads a list of `N` entities, and then each entity or association triggers another query when the application accesses related data.

Suppose an admin page displays **50 orders**, each line showing the customer's name:

```java
List<SalesOrder> orders =
    em.createQuery(
        "select o from SalesOrder o order by o.createdAt desc",
        SalesOrder.class
    ).getResultList();

for (SalesOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If `SalesOrder.customer` is a lazy association and each order has a different customer, the behavior can look like:

```sql
-- Query 1: fetch 50 orders.
SELECT ... FROM sales_order ORDER BY created_at DESC;

-- Queries 2 to 51: fetch each customer.
SELECT ... FROM customer WHERE id = ?;
SELECT ... FROM customer WHERE id = ?;
-- ...
```

Reading only 50 rows can require **51 round-trips** to the database. If the code also reads `order.getLines()` and then `line.getProduct().getName()`, the problem can nest across multiple levels.

One commonly cited fix is `JOIN FETCH`. However, blindly applying `JOIN FETCH` to every relationship everywhere creates new problems:

- Joining multiple collections causes **row duplication** and inflates data transferred over JDBC.
- Fetch-joining a collection with pagination can break paging or cause the provider to paginate in memory.
- Fetching too many associations increases memory consumption, entity mapping time, and transaction duration.
- Unneeded data still gets read, even when the screen uses only a few columns.
- Different relationships have different cardinalities and lifecycles, so there should not be one universal strategy.

Therefore, the critical skill is not "whenever you see N+1, add `fetch join`", but rather:

> **Designing a read plan per use case:** identify which fields the response needs, how many records are required, whether pagination applies, whether the data will be modified in the transaction, which associations have high cardinality, and then choose fetch join, entity graph, DTO projection, batch fetching, or multiple controlled queries.

This lesson belongs to the **Performance** chapter of the *Data Persistence Relational Access ORM JPA* module. The examples use Jakarta Persistence, JPQL, Spring Data JPA, and several explicitly marked Hibernate extensions. The focus is on **avoiding N+1 while keeping SQL, pagination, memory, and business correctness under control**.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain N+1 queries and how to detect them from SQL logs, statistics, and traces.
2. Distinguish N+1 caused by `@ManyToOne`, `@OneToOne`, `@OneToMany`, and nested associations.
3. Understand that `LAZY`/`EAGER` are mapping fetch behaviors, not a complete read plan for every use case.
4. Use JPQL `JOIN FETCH` properly for single-entity details, to-one relationships, and bounded collections.
5. Understand why collection fetch joins combined with `setFirstResult`/`setMaxResults` are dangerous.
6. Design **two-step pagination: fetch IDs → fetch the graph for those exact IDs**.
7. Use `EntityGraph` with `fetchgraph`/`loadgraph` or Spring Data `@EntityGraph`.
8. Use DTO/record projections to avoid hydrating full entities when only a list table is needed.
9. Understand batch fetching / `@BatchSize` / `FetchMode.SUBSELECT` as provider-specific strategies.
10. Analyze row multiplication, Cartesian products, and multiple collection fetches.
11. Resolve N+1 across nested collections, entity-to-DTO mapping, and JSON serialization.
12. Design dedicated plans for list, detail, search, export, background job, and write workflows.
13. Evaluate the impact of caching, transactions, isolation, tenant filtering, and authorization.
14. Measure SQL statement count, round-trips, actual row count, latency, memory, and query plans.
15. Write regression tests preventing N+1 from returning when a new field is added to an API.

## 2. What Is N+1 Actually?

A simple count:

```text
1 query:       SELECT list of 40 orders
40 queries:    SELECT customer for each order
---------------------------------------------
41 SQL queries
```

N+1 is **a data access pattern**, not a specific SQL statement. The exact same entity model can suffer N+1 on one endpoint and be completely free of it on another.

### 2.1. N Does Not Necessarily Equal the Number of Entity Rows

Suppose 40 orders belong to 5 customers. If customers are already managed in the same persistence context, the provider may load only 5 customers instead of 40. If the L2 cache holds those customers, even fewer SQL statements may run.

Thus, the actual query count depends on **distinct association keys, L1/L2 caches, mappings, the provider, and code paths**.

### 2.2. N+1 Can Be Nested (N+M+1)

```text
Order list:         1 query
Order.customer:    40 queries
Order.lines:       40 queries
Each Line.product: 100 queries
--------------------------------
Possible total:    181 queries
```

These counts are illustrative only; the provider can reuse managed Products, apply batch fetching, or hit caches. Still, the loop structure exposes **the point that risks scaling with the number of orders/lines**.

### 2.3. N+1 Does Not Live Only in Repository Code

It can appear in:

- Mappers converting entities to response DTOs.
- JSON serializers invoking getters.
- Template engines rendering views.
- GraphQL resolvers reading associations per object.
- Loggers / `toString()` or debug inspections.
- Authorization logic accessing relationships.
- Business rules looping over collections.
- Background exports generating CSV/PDF files.

### 2.4. Is N+1 Always Severe?

Not every extra association load is a critical performance bug. If a detail screen reads only one Order and one Customer, 2 queries can be acceptable.

The issue is when **the number of round-trips scales proportionally with the number of rows** the use case allows loading, especially when network latency, connection pool contention, and database load are high.

---

## 3. Data Model Used Throughout

A sales application has:

```text
Customer (1) -------- (N) SalesOrder
                            |
                            | (1)
                            |
                            v
                      (N) OrderLine
                            |
                            | (N) -------- (1) Product
```

An Order:

- Belongs to one Customer.
- Has many OrderLines.
- Each OrderLine references one Product.
- Contains summary fields such as total amount and status.

### 3.1. Illustrative SQL Schema

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_name VARCHAR(200) NOT NULL
);

CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL
);

CREATE TABLE sales_order (
    order_id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    total_amount DECIMAL(16, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer(customer_id)
);

CREATE TABLE order_line (
    line_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(16, 2) NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES sales_order(order_id),
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id)
        REFERENCES product(product_id)
);

CREATE INDEX idx_order_tenant_created
ON sales_order(tenant_id, created_at, order_id);

CREATE INDEX idx_line_order
ON order_line(order_id);
```

This SQL only illustrates the example model. Syntax/precision/index strategy must fit the real target database; do not copy this DDL into a production migration without review.

### 3.2. Entities: Customer and Product

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "customer_name", nullable = false)
    private String name;

    protected Customer() {
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

```java
@Entity
@Table(name = "product")
public class Product {

    @Id
    @Column(name = "product_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "product_name", nullable = false)
    private String name;

    protected Product() {
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

### 3.3. SalesOrder

```java
@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false
    )
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public List<OrderLine> getLines() { return lines; }
}
```

### 3.4. OrderLine

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @Column(name = "line_id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

Example enum:

```java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

The snippets use `java.time.Instant`, `java.math.BigDecimal`, and `java.util.List`/`ArrayList` imports accordingly. The demo focuses on querying; entity creation, transactions, and migrations in a real application must be fleshed out completely.

### 3.5. Why Proactively Use LAZY for To-One?

`@ManyToOne` defaults to `EAGER` in JPA. If `LAZY` is not specified, loading a list of Orders can pull in Customers in multiple ways, including secondary `SELECT`s, generating a large SQL count. Setting `LAZY` expresses that **loading Customer is not forced in every use case**, leaving each specific query to decide whether to read it.

`LAZY` is a deferral/recommendation strategy for certain mappings; provider and runtime enhancement can affect actual lazy-loading behavior. Do not infer that simply adding `LAZY` automatically eliminates N+1.

---

## 4. Three Use Cases, Three Different Read Plans

Consider three screens all using `SalesOrder`:

| Use Case | Data Actually Needed | Scale | Suitable Direction |
|---|---|---|---|
| **Order list** | Order ID, status, total, createdAt, customer name | 20–100 orders per page | DTO projection with to-one join |
| **Order detail** | Order, Customer, all Lines and Product names | 1 Order, bounded line count | Fetch join / EntityGraph or 2 queries |
| **Report export** | Tens of thousands of rows and a few columns | Large volume | DTO/stream/chunks, do not hydrate full entity graphs |

Forcing all three to call repository `findAll()` and map entities easily causes N+1 or over-fetching.

### 4.1. Clarify the Response Contract

Before choosing a query, write down:

```text
GET /orders:
  id, customerName, status, total, createdAt

GET /orders/{id}:
  id, customer details, status, total,
  lines[].{productId, sku, productName, qty, unitPrice}

POST /orders/{id}/ship:
  current status, version, authorization, transition rules
```

The list page **does not need the Lines collection**. The detail page needs Lines, but only for one Order. The write workflow needs a managed entity to mutate state and handle concurrency; it should not use the same DTO projection as a read-only list.

### 4.2. The Design Unit Is Not Just the Entity Class

One entity can participate in many flows with different data requirements. Therefore, "the fetch strategy of `SalesOrder`" has no single universal optimal answer.

---

## 5. N+1 Often Hides in Mappers Rather Than Repositories

Repository:

```java
public List<SalesOrder> findRecentOrders(String tenant) {
    return em.createQuery(
        """
        select o
        from SalesOrder o
        where o.tenantId = :tenant
        order by o.createdAt desc, o.id desc
        """,
        SalesOrder.class
    )
    .setParameter("tenant", tenant)
    .setMaxResults(50)
    .getResultList();
}
```

Mapper:

```java
List<OrderListRow> rows = orders.stream()
    .map(o -> new OrderListRow(
        o.getId(),
        o.getCustomer().getName(),
        o.getStatus(),
        o.getTotalAmount(),
        o.getCreatedAt()
    ))
    .toList();
```

It is `o.getCustomer().getName()` that creates the risk of secondary queries. When the mapper runs inside a transaction, lazy loading "succeeds" while burning extra SQL. When the mapper runs after the `EntityManager` closes, a provider lazy initialization exception can occur.

### 5.1. Why Do Small Tests Miss It?

If the fixture has only 2 Orders and 1 Customer, it may emit only 2 `SELECT`s. In production, 100 Orders with 100 Customers exposes 101 `SELECT`s.

### 5.2. Keeping the Persistence Context Open Across the Web View Does Not Solve N+1

A configuration like Open Session/EntityManager in View (OSIV) may allow lazy loads during serialization; it does not make the loop efficient. In fact, it can trigger many SQL queries outside clear service transactions.

### 5.3. Log Statements Can Also Trigger Lazy Loading

Avoid `toString()` methods that automatically print the whole graph. `log.debug("Order: {}", order)` can cause a Lombok-generated `toString` to access `customer`/`lines` depending on the code, triggering unintended SQL.

---

## 6. How to Detect N+1 Using SQL Logs

In development environments, enable provider-appropriate logging to inspect generated SQL queries.

Illustrative Hibernate/Spring configuration:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
```

Bind-parameter logging category names depend on the Hibernate version and may contain sensitive data. Enable only in controlled dev/test environments.

### 6.1. Suspicious SQL Pattern

```text
SELECT ... FROM sales_order WHERE tenant_id = ?
SELECT ... FROM customer WHERE customer_id = ?
SELECT ... FROM customer WHERE customer_id = ?
SELECT ... FROM customer WHERE customer_id = ?
...
```

If the number of customer `SELECT`s grows alongside the number of Orders returned, it is highly suspicious.

### 6.2. Counting Queries Is Not Enough

An overly large join query can be worse than 5 small queries. Measure:

- Query count and DB round-trips.
- Data read from DB (rows, bytes).
- p50/p95/p99 latency.
- Java CPU and memory for hydrating entities.
- Database CPU/I/O and execution plans.
- Connection pool time/waits.
- Object allocations/GC.

### 6.3. Test with a Sufficiently Large Dataset

A test with 1 Order / 1 Line will not catch a 1+N explosion. Seed 30–100 Orders, multiple Customers, multiple Lines, and some repeated Products to observe cache effects.

### 6.4. Do Not Draw Conclusions from Logs on a Warm Context

L1/L2 caches can mask SQL counts. When measuring query behavior, control persistence context and cache configuration. You do not necessarily disable every cache in production, but you must know under what conditions measurements were taken.

---

## 7. Solution 1: JPQL JOIN FETCH for To-One

When you need managed Orders and always use Customer in the same use case:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    join fetch o.customer
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id desc
    """,
    SalesOrder.class
)
.setParameter("tenant", authorizedTenant)
.setMaxResults(50)
.getResultList();
```

For a required `customer` association, `join fetch` can produce an SQL join to load both Order and Customer in the same query, avoiding individual `SELECT customer WHERE id=?` calls when later reading `getCustomer().getName()`.

### 7.1. Join Fetch Differs from Regular Join

```jpql
select o
from SalesOrder o
join o.customer c
where c.name like :prefix
```

`join o.customer c` serves predicate/query paths; **it does not automatically guarantee the `Customer` entity is fully fetched** for the use case.

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.tenantId = :tenant
```

`join fetch` directs that the association be loaded alongside its owner according to fetch-join semantics.

### 7.2. Inner vs. Left Fetch Join

If the relation is optional and you want to retain Orders without a Customer:

```jpql
select o
from SalesOrder o
left join fetch o.customer
where o.tenantId = :tenant
```

`join fetch` is an inner join, which can exclude owners lacking the relationship. In the demo, `customer` is required, so an inner join is appropriate.

### 7.3. To-One Joins Normally Do Not Multiply Parent Rows

A `SalesOrder` has at most one `Customer`; joining a to-one relation normally does not multiply each Order into multiple rows. Therefore, **pagination with only to-one fetch joins** is usually safer than fetch-joining to-many collections.

Still check specific inheritance/join/filter cases and query execution plans.

### 7.4. When Should It Be Used?

- Service logic needs managed `Order` and `Customer`.
- A page list needs Entities as input for domain processing.
- Order detail or a small batch with a few to-one associations.

If the list page only needs DTOs, projection can be even more efficient since it avoids hydrating two managed entities.

---

## 8. Solution 2: DTO Projection for Lists

An Order list only needs 5 fields. Instead of fetching `SalesOrder` and then fetching `Customer` from a lazy association, you can **select only the columns needed for display**.

DTO:

```java
package com.example.shop.api;

public record OrderListRow(
    Long id,
    String customerName,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {
}
```

JPQL:

```java
List<OrderListRow> rows = em.createQuery(
    """
    select new com.example.shop.api.OrderListRow(
        o.id,
        c.name,
        o.status,
        o.totalAmount,
        o.createdAt
    )
    from SalesOrder o
    join o.customer c
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id desc
    """,
    OrderListRow.class
)
.setParameter("tenant", authorizedTenant)
.setMaxResults(50)
.getResultList();
```

### 8.1. Avoids Hydrating the Full Entity Graph

The query can read selected scalar fields directly through the join; it does not instantiate managed Order+Customer objects the way an entity result query does. Use DTOs for read-only responses.

### 8.2. Still Needs a Join, Not a Fetch Join

`join o.customer c` suffices when only `c.name` is needed in the projection. Writing `join fetch` in a DTO query is generally inappropriate because fetch join targets an association of a returned entity.

### 8.3. Record Constructor Must Match

A JPQL constructor expression requires a fully qualified type and a constructor signature matching the select expressions. With a Java record, the canonical constructor usually matches if the types align.

### 8.4. When Are DTOs Better Than Entity Graphs?

- Search results.
- Admin lists.
- Read-only dashboards.
- APIs returning a subset of fields.
- Fixed-structure exports.
- Screens needing data from multiple entities without modifying them.

### 8.5. When Not to Use DTOs?

If the service must mutate aggregate state within a transaction and rely on dirty checking, a managed entity may be more suitable. Do not use a DTO and expect JPA to automatically detect changes on it.

---

## 9. Does DTO Projection Help Pagination?

Yes. When a query only joins to-one relationships and selects scalar fields per Order, pagination can happen at the database:

```java
List<OrderListRow> page = em.createQuery(
    """
    select new com.example.shop.api.OrderListRow(
        o.id,
        c.name,
        o.status,
        o.totalAmount,
        o.createdAt
    )
    from SalesOrder o
    join o.customer c
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id desc
    """,
    OrderListRow.class
)
.setParameter("tenant", tenant)
.setFirstResult(pageIndex * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

### 9.1. Stable Ordering

`order by createdAt desc` is insufficient if multiple Orders share the same `createdAt`. Adding `id desc` as a tie-breaker makes ordering deterministic:

```jpql
order by o.createdAt desc, o.id desc
```

### 9.2. Offset Pagination Has a Cost on Deep Pages

Large `OFFSET` values can require the DB to scan/sort many rows before returning the page. For long feeds, consider keyset/cursor pagination.

### 9.3. Separate Count Query

To return `totalElements`:

```java
Long count = em.createQuery(
    """
    select count(o)
    from SalesOrder o
    where o.tenantId = :tenant
    """,
    Long.class
)
.setParameter("tenant", tenant)
.getSingleResult();
```

The count query should not fetch-join Customer/Lines just to count. If search uses filters, the count query must apply the exact same filter semantics.

### 9.4. Do Not "Optimize Count" by Counting Rows After a Collection Join

To-many joins can multiply rows, causing `count(o)` to no longer equal the number of distinct orders. Use `count(distinct ...)` or query at the parent predicate level when joins are required.

---

## 10. Solution 3: Fetch Join Collection for Single-Order Detail

When an endpoint loads only **one Order** and needs all Lines:

```java
SalesOrder order = em.createQuery(
    """
    select distinct o
    from SalesOrder o
    left join fetch o.customer
    left join fetch o.lines
    where o.id = :id
      and o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("id", orderId)
.setParameter("tenant", authorizedTenant)
.getSingleResult();
```

A single SQL join might return:

```text
order_id | customer_name | line_id | product_id
------------------------------------------------
42       | Alice         | 1001    | 501
42       | Alice         | 1002    | 502
42       | Alice         | 1003    | 503
```

The database returns **3 rows**, while JPQL returns **one `SalesOrder` entity** with a collection of 3 Lines.

### 10.1. Why Use `distinct`?

A to-many join causes the parent to repeat across the row set. `select distinct o` expresses the desire for one root entity in the JPQL result. How providers deduplicate in memory/SQL and whether explicit `distinct` is needed across Hibernate versions can vary; for portable JPQL, understanding cardinality remains important.

### 10.2. Did This Query Solve Product Name?

Not necessarily. `OrderLine.product` is still `LAZY`. If the DTO mapper proceeds to call:

```java
line.getProduct().getName()
```

additional queries may fire.

### 10.3. Fetching Nested To-One If Needed

```java
SalesOrder order = em.createQuery(
    """
    select distinct o
    from SalesOrder o
    left join fetch o.customer
    left join fetch o.lines
    left join fetch o.lines.product
    where o.id = :id
      and o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("id", orderId)
.setParameter("tenant", authorizedTenant)
.getSingleResult();
```

*Portability note:* Under strict JPQL grammar, navigating nested fetch joins typically requires an identification variable/alias for the fetched association, yet fetch-join aliases are not portable across all JPQL versions; providers such as Hibernate support extensions. Therefore, the nested query above is conceptual and should not be assumed portable JPQL by default. More portable/safer alternatives are **EntityGraph subgraphs** or **two controlled queries** detailed in later sections.

### 10.4. Do Not Load Huge Collections Just for a Detail View

If an Order has 100,000 Lines, the detail endpoint needs **paged Lines**, not fetching the entire collection. Fetch-joining a collection only makes sense when cardinality is bounded by business rules or data.

---

## 11. Loading Detail with Two Controlled Queries

If you want to avoid provider-specific nested fetch-join syntax, a clear alternative:

**Query 1:** Order + Customer.

```java
SalesOrder order = em.createQuery(
    """
    select o
    from SalesOrder o
    join fetch o.customer
    where o.id = :id
      and o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("id", orderId)
.setParameter("tenant", authorizedTenant)
.getSingleResult();
```

**Query 2:** OrderLines + Product, returning rows directly.

```java
List<OrderLine> lines = em.createQuery(
    """
    select l
    from OrderLine l
    join fetch l.product
    where l.order.id = :orderId
      and l.order.tenantId = :tenant
    order by l.id
    """,
    OrderLine.class
)
.setParameter("orderId", orderId)
.setParameter("tenant", authorizedTenant)
.getResultList();
```

Then map the DTO using `order` and `lines`, **without calling `order.getLines()` again if doing so would trigger another lazy-load query**.

### 11.1. Why Can 2 Queries Be Better Than 1?

- Query 1 does not multiply the root Order by the number of Lines.
- Query 2 reads exact Line rows and to-one Product data.
- Easy to paginate Lines if the count is very large.
- Does not rely on collection initialization semantics from a large fetch join.
- Easy to profile each SQL statement.

### 11.2. Transaction Consistency Still Needs Consideration

Two queries under `READ COMMITTED` can see data at two different points in time if another writer commits between them. If the business requires a consistent snapshot, use an appropriate isolation level or read model. N+1 optimization does not replace transaction semantics.

### 11.3. Do Not Populate Collections by Guessing

If the response DTO only needs `lines` from Query 2, you do not have to attach them onto `order.lines`. Manually mutating a managed collection to "mark it loaded" can trigger unintended dirty-checking/cascade effects.

---

## 12. Collection Fetch Join and the Pagination Problem

A dangerous query:

```java
List<SalesOrder> page = em.createQuery(
    """
    select distinct o
    from SalesOrder o
    left join fetch o.lines
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id desc
    """,
    SalesOrder.class
)
.setParameter("tenant", tenant)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

### 12.1. Why Cannot SQL Rows Be `LIMIT`ed Directly?

If Order#1 has 15 Lines and Order#2 has 10 Lines, the join result has 25 rows for **two Orders**. Applying `LIMIT 20` on SQL rows could slice right through the middle of Order#2's Lines.

JPA needs to return consistent collections per fetched owner; applying a database `LIMIT` to joined rows does not equal "20 complete Orders".

### 12.2. Provider-Dependent Consequences

Providers may:

- Warn and paginate in memory after loading many rows.
- Reject combining pagination with collection fetching.
- Apply special handling depending on version/dialect.
- Exhibit unpredictable behavior if the query is not controlled.

**Do not build correctness on the assumption that collection fetch join + `setMaxResults` always paginates in the DB as intended.**

### 12.3. Useful Hibernate Fail-Fast Setting

Hibernate supports a provider-specific configuration (check exact name by version):

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

The goal is to turn a design mistake that might only log a warning into a failure easily caught in dev/test. This is not a standard Jakarta Persistence property.

### 12.4. A Different Strategy Is Needed

For an Orders page with pagination that also needs Lines, see **two-step ID pagination** in the next section.

---

## 13. Two-Step Pagination: Fetch Root IDs First, Fetch Associations After

This is a very important pattern when you want **accurate paging over root entities** while still avoiding collection N+1.

### 13.1. Step 1: Page IDs

```java
List<Long> pageIds = em.createQuery(
    """
    select o.id
    from SalesOrder o
    where o.tenantId = :tenant
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("tenant", tenant)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(pageIndex * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

This query selects only root Order IDs without joining collections, so database pagination applies to **Orders** rather than duplicated join rows.

### 13.2. Step 2: Fetch the Graph for Those IDs

```java
List<SalesOrder> fetched = pageIds.isEmpty()
    ? List.of()
    : em.createQuery(
        """
        select distinct o
        from SalesOrder o
        left join fetch o.customer
        left join fetch o.lines
        where o.id in :ids
          and o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("ids", pageIds)
    .setParameter("tenant", tenant)
    .getResultList();
```

This is **a single SQL query scoped to at most one page of Orders**, avoiding loading Lines for the entire table.

### 13.3. Step 3: Restore Page Order

SQL `IN (:ids)` **does not guarantee preserving the order of `pageIds`**. Sort in Java:

```java
Map<Long, SalesOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        SalesOrder::getId,
        Function.identity()
    ));

List<SalesOrder> ordered = pageIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

Example imports: `java.util.*`, `java.util.function.Function`, `java.util.stream.Collectors`.

### 13.4. Why Could an ID Be Missing in Step 2?

Between the two queries, an Order might be deleted, move tenants/statuses, or change due to a concurrent transaction. If you need an exact snapshot, use an appropriate transaction isolation level or explicit read model / consistency strategy. Do not silently assume "two queries form an atomic snapshot" under every DB isolation level.

### 13.5. With Nested Product Relations

Step 2 can use an entity graph with a `Product` subgraph, or a Query 3 loading Products by distinct IDs in batch. You do not have to join a massive graph if Lines are numerous.

### 13.6. Count Query Remains Separate

To return `Page` metadata:

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
  and o.status = :status
```

Use the same filters as the page-IDs step, without fetch joins in the count query.

---

## 14. Keyset/Cursor Pagination for Large Lists

Offset pagination:

```sql
OFFSET 100000 ROWS FETCH NEXT 50 ROWS ONLY
```

can be inefficient at deep pages. When sorting by `createdAt desc, id desc`, you can use a keyset predicate:

```java
List<Long> nextIds = em.createQuery(
    """
    select o.id
    from SalesOrder o
    where o.tenantId = :tenant
      and (
          o.createdAt < :cursorTime
          or (
              o.createdAt = :cursorTime
              and o.id < :cursorId
          )
      )
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("tenant", tenant)
.setParameter("cursorTime", lastCreatedAt)
.setParameter("cursorId", lastId)
.setMaxResults(pageSize)
.getResultList();
```

For the first page, the query omits the cursor predicate. Then fetch associations for `nextIds` just like `two-step`.

### 14.1. Tie-Breaker ID Is Mandatory for Stable Ordering

If you sort only by `createdAt` and multiple orders share the same timestamp, the cursor can skip or duplicate rows.

### 14.2. Matching Index

A composite index on `(tenant_id, created_at, order_id)` can help the DB filter/sort. Actual speedup depends on dialect, selectivity, and actual plan.

### 14.3. Keyset Does Not Make Transactions Consistent Automatically

New orders or modified timestamps/statuses between requests can affect the feed. Business logic must define cursor snapshots/cutoffs and how to handle concurrent writes.

### 14.4. Do Not Use Unbounded IN Lists

Step two of two-step pagination uses a bounded page of IDs (e.g., 50–100 IDs). When exporting hundreds of thousands of Orders, chunk them rather than building an `IN` clause with hundreds of thousands of placeholders.

---

## 15. Multiple Collection Fetch Joins and Cartesian Explosion

Suppose an Order has:

- 20 Lines.
- 15 Payments.
- 10 Comments.

If all three collections are fetch-joined together:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
left join fetch o.payments
left join fetch o.comments
where o.id = :id
```

relationally, this risks producing:

```text
20 × 15 × 10 = 3,000 SQL joined rows
```

just to assemble **one Order** with 45 child objects.

### 15.1. DISTINCT Does Not Eliminate All Data Multiplication

`DISTINCT` can prevent root objects from repeating in the result list; it **does not necessarily stop the DB from generating/processing massive joined rows**. Do not call `select distinct o` a complete solution to Cartesian products.

### 15.2. Hibernate MultipleBagFetchException

Some Hibernate versions/configurations reject simultaneously fetching multiple bag collections (such as multiple unordered `List`s) and throw `MultipleBagFetchException`. This is **Hibernate-specific** behavior, not a standard JPA exception.

### 15.3. Changing List to Set Does Not Fix Everything

Using `Set` changes collection semantics and avoids certain bag-handling restrictions, yet Cartesian row multiplication still occurs. Do not alter the domain model merely to hide a query issue.

### 15.4. Right Direction

- Fetch one primary collection.
- Load the second collection via a bounded separate query.
- Use batch/subselect fetching.
- Use DTO projections per section.
- Split the detail endpoint if collections are very large.

### 15.5. Quick Estimation Rule

If each root has `a` lines and `b` payments, joining both creates up to roughly `a × b` rows per root. Two separate SQL queries typically process roughly `a + b` rows plus the root, which is often much cheaper.

---

## 16. EntityGraph: Defining Fetch Plans per Use Case

Entity Graph is the standard JPA API for specifying attributes/associations to fetch per operation.

### 16.1. Placing @NamedEntityGraph on an Entity

```java
@NamedEntityGraph(
    name = "SalesOrder.withCustomer",
    attributeNodes = {
        @NamedAttributeNode("customer")
    }
)
@Entity
@Table(name = "sales_order")
public class SalesOrder {
    // ...
}
```

Then:

```java
EntityGraph<?> graph =
    em.getEntityGraph("SalesOrder.withCustomer");

SalesOrder order = em.find(
    SalesOrder.class,
    orderId,
    Map.of(
        "jakarta.persistence.fetchgraph",
        graph
    )
);
```

### 16.2. A Graph Is an Attribute Plan, Not a Fixed SQL Statement

The provider retains the right to choose a join, secondary `SELECT`, or other loading mechanism suited to the graph and mapping. A graph declares which associations must be fetched; **it does not promise a single SQL statement**.

### 16.3. Query-Scoped Graph

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("tenant", tenant)
.setHint(
    "jakarta.persistence.fetchgraph",
    graph
)
.getResultList();
```

### 16.4. Advantage Over Turning `@ManyToOne` into `EAGER`

With the same `SalesOrder` class, one query can load only the root Order, another can load Customer, and a detail query can load Lines. Not every use case is forced onto the same `EAGER` graph.

---

## 17. `fetchgraph` vs. `loadgraph`: Understanding the Difference

Jakarta Persistence supports two graph hint modes:

| Hint | Primary Meaning |
|---|---|
| `jakarta.persistence.fetchgraph` | Attributes specified in the graph are treated per fetch graph rules; attributes absent from the graph are treated with lazy semantics in the applied graph, subject to spec/provider exceptions/details |
| `jakarta.persistence.loadgraph` | Attributes in the graph are requested to be fetched; attributes absent from the graph retain their mapping/default fetch behavior |

### 17.1. `fetchgraph` Is Not "Forbid All Extra SQL"

Providers may load additional state as required by internal/implementation needs and mappings. A JPA graph is not a network filter forbidding every field/relationship outside the graph in every situation.

### 17.2. `loadgraph` Helps Add Fetching for a Use Case

If an association mapping is already `EAGER`, `loadgraph` is generally not intended to downgrade it to `LAZY`. It adds the graph attributes, while the rest follows mapping semantics.

### 17.3. If You Want Optimal Control from the Start

A pragmatic convention:

- To-one not always needed: `LAZY`.
- To-many: `LAZY`.
- Each repository method defines its own fetch plan.
- Use `fetchgraph`/DTO when limiting over-fetch.
- Test SQL because the provider may still issue secondary selects.

### 17.4. Do Not Confuse Graphs with Query Projections

`EntityGraph` still returns entities and may hydrate many columns/relations. DTO projection returns the exact shape desired for a read-only use case. Do not use a graph for a dashboard needing only 3 scalars if a DTO is simpler.

---

## 18. EntityGraph with Subgraphs for Nested Associations

An Order detail needs:

```text
SalesOrder
  -> Customer
  -> Lines[]
       -> Product
```

Named graph:

```java
@NamedEntityGraph(
    name = "SalesOrder.details",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "line-product"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "line-product",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
@Entity
public class SalesOrder {
    // ...
}
```

### 18.1. A Subgraph Is a Nested Fetch Plan

The graph expresses that when loading `lines`, the provider should account for each line's `product` according to graph semantics.

### 18.2. No Single-SQL Guarantee

Providers can choose different fetch strategies, especially with collections. Measure actual query count and rows.

### 18.3. Do Not Apply Large Graphs to Every List Endpoint

A detail graph is fine for Order#42, yet may be far too heavy for 100 Orders. Use graph names and repository methods clearly tied to specific use cases.

### 18.4. Named Graphs Are Entity Metadata

Named graphs are registered at JPA bootstrap. For more flexibility, build a dynamic `EntityGraph` at runtime rather than adding annotations for every field combination.

---

## 19. Dynamic EntityGraph

Example:

```java
EntityGraph<SalesOrder> graph =
    em.createEntityGraph(SalesOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");

SalesOrder result = em.find(
    SalesOrder.class,
    orderId,
    Map.of(
        "jakarta.persistence.fetchgraph",
        graph
    )
);
```

### 19.1. When to Use a Dynamic Graph?

- Rarely used graph combinations.
- Services building fetch plans per use case (without letting clients request unbounded graphs arbitrarily).
- Tests comparing with/without fetching an association.

### 19.2. Limit Depth and Breadth

Do not translate raw JSON `include=customer,lines,lines.product,payments,...` directly into an unbounded `EntityGraph`. Callers could request massive graphs, causing overload.

### 19.3. Graphs Do Not Replace Authorization

Do not use graphs as access control. Entities carry their own permission boundaries. Nested associations can hold PII; the service must return only fields the user is authorized to view.

---

## 20. Spring Data JPA `@EntityGraph`

A repository method using Spring Data:

```java
public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    List<SalesOrder> findByTenantIdAndStatus(
        String tenantId,
        OrderStatus status
    );
}
```

### 20.1. Place Graphs on Specific Methods

A list method only needs Customer; do not include Lines/Products in its graph unless the response actually requires them.

### 20.2. Graph Type

Spring Data JPA `@EntityGraph` allows defining `FETCH`/`LOAD` semantics depending on annotation attributes and version. Check the syntax for your project's Spring Data version; this is a framework annotation, whereas `jakarta.persistence.EntityGraph` is the standard API.

### 20.3. `@EntityGraph` and `Page`

If the graph contains a **to-many collection** and the repository returns `Page<SalesOrder>`, pagination-over-fetch issues can occur. `@EntityGraph` does not automatically guarantee accurate root pagination alongside a joined collection.

### 20.4. Query Methods and Filters

`@EntityGraph` adjusts only the fetch plan; it does not automatically add tenant/authorization predicates. Do not call `findById(id)` hoping the graph protects tenant isolation.

### 20.5. Named Queries and `@EntityGraph`

You can combine Spring Data query methods, `@Query`, and graphs; what matters is knowing which entity query executes and whether the count query includes a fetch join.

---

## 21. Batch Fetching: Solution When You Do Not Want One Giant Join

If many Orders have lazy `customer` or `lines`, the provider can **load multiple associations in batches**, reducing N+1.

Hibernate extension:

```java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 32)
public class Customer {
    // ...
}
```

On a collection:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

### 21.1. What Idea Does Batch Fetching Use?

Instead of:

```sql
SELECT ... FROM customer WHERE id = ?;
SELECT ... FROM customer WHERE id = ?;
SELECT ... FROM customer WHERE id = ?;
```

the provider can batch:

```sql
SELECT ...
FROM customer
WHERE customer_id IN (?, ?, ?, ...);
```

For a collection:

```sql
SELECT ...
FROM order_line
WHERE order_id IN (?, ?, ?, ...);
```

### 21.2. Estimation Formula

With 100 Orders and batch size 25, loading collections may take roughly `ceil(100/25)=4` queries instead of 100. This is an **idealized estimate**; actual query count depends on context state, provider, and caches.

### 21.3. BatchSize Is Not Part of the Jakarta Persistence Standard

`@BatchSize` is Hibernate-specific. EclipseLink and other providers have equivalent mechanisms with different APIs/settings. Do not write documentation as if every JPA provider recognizes `org.hibernate.annotations.BatchSize`.

### 21.4. Larger Batch Size Is Not Always Better

Too large can produce long SQL `IN` clauses, increase bind parameter count, exceed dialect limits, and raise memory and plan cost. Test workload-appropriate values like 16/32/64 instead of assuming "1000 is best".

### 21.5. What Is Batch Fetching Good For?

- Many lazy to-one entities accessed after a root query.
- A few collections across many parents.
- Graphs needing multiple collections where joining them all causes row explosion.
- Use cases with a bounded number of parents that do not require a single SQL statement.

---

## 22. Hibernate `default_batch_fetch_size`

You can set a default batch fetch size in Hibernate:

```properties
hibernate.default_batch_fetch_size=32
```

### 22.1. Benefit

Reduces the need to annotate `@BatchSize` on every mapping when many lazy associations benefit from it.

### 22.2. Does Not Replace Query Fetch Plans

It reduces secondary queries when associations are accessed, yet still does not mean the application sends only 1 SQL or reads only the exact columns needed.

### 22.3. Measure the Difference

Benchmark before/after with:

- 100 Orders / 100 Customers.
- 100 Orders / 500 Lines.
- Repeated Products and distinct Product keys.
- L1/L2 cache on/off depending on scenario.

### 22.4. Provider/Version Assumptions

This property and its behavior belong to Hibernate. Check your target version, dialect, batching strategy, and statistics.

---

## 23. SUBSELECT Fetching for Collections

Hibernate offers `@Fetch(FetchMode.SUBSELECT)` (a provider extension) for certain collection mappings.

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
```

### 23.1. Idea

When initializing a collection on one parent, the provider can load collections for a group of previously loaded parents using a query containing a subselect matching how the owners were retrieved.

### 23.2. Why Can It Reduce N+1?

A single secondary query can load Lines for many Orders instead of one query per Order.

### 23.3. Risks

- May load Lines for more Orders than the use case displays.
- How owner scope is determined depends on context/query/provider.
- Can cause memory spikes if the context holds very many parents.
- Does not automatically solve pagination or cross-collection fetch issues.

### 23.4. When to Consider It?

When the collection access pattern is clear, parent batches are moderate, and benchmarks show subselect performs well. Do not enable globally just because logs show N+1 without inspecting query scope.

---

## 24. JOIN FETCH, EntityGraph, Batch Fetch, and DTO: How to Choose?

| Technique | Strengths | Primary Risks | Best Suited For |
|---|---|---|---|
| JPQL to-one `JOIN FETCH` | Loads association with root query | Over-fetch if unneeded | Small lists, managed write/detail |
| Collection `JOIN FETCH` | Loads one collection in query | Root row multiplication, pagination | Bounded single aggregate |
| `EntityGraph` | Declares fetch plan per use case | Provider chooses SQL; large graphs | Reusable entity read plans |
| DTO projection | Loads only needed fields | Unmanaged; requires DTO mapping | Read-only lists/search/exports |
| Batch fetching | Reduces many secondary queries | Vendor-specific, still multiple SQLs | Several lazy associations/collections |
| `SUBSELECT` fetching | Can group collection loads | Overly broad fetch / memory | Bounded parent groups |
| Two-step ID paging | Pages roots accurately then fetches graph | 2+ SQLs, ordering/snapshot | Paginated roots + collections |
| Explicit multiple queries | Controls each dataset | Requires DTO assembly, consistency | Multi-collection details, exports |
| L2 cache | Reduces DB loads for repeats | Staleness/invalidation | Stable reference data |
| Read model / denormalization | Tailored to specific query shape | Data sync/ETL | Analytics / high-volume UI |

### 24.1. Do Not Optimize Solely by Statement Count

A giant join returning 500,000 duplicated rows can be costlier than 4 bounded queries returning 5,000 rows total.

### 24.2. Do Not Turn Off `LAZY` to "Cure" Every N+1

`EAGER` can issue joins or secondary selects even when users do not need the association. Use-case-driven fetch plans are generally more flexible.

### 24.3. Do Not Use `EntityGraph` to Describe Unbounded Response Shapes

A graph can still load full entities; for read-only APIs needing only a few fields, DTOs typically save more memory and data transfer.

---

## 25. Problems with Global `EAGER` Settings

A mapping:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

does not mean every root `Order` `SELECT` automatically turns into a single SQL `JOIN`. The provider may still use secondary `SELECT`s to satisfy `EAGER` fetching, so N+1 can still occur.

### 25.1. `EAGER` Is a Loading Obligation, Not a Specific Query Plan

When returning entity results, `EAGER` associations must be fetched per mapping semantics, yet the provider decides the appropriate mechanism. Adding `EAGER` does not guarantee fewer round-trips.

### 25.2. `EAGER` Can Be Very Expensive in Lists

If Order has `EAGER` Lines and each Order has 20 Lines, a list of 100 Orders can load 2,000 child entities even when the UI does not use them.

### 25.3. Limited Ability to Override `EAGER` Down to `LAZY`

Even though `fetchgraph` has its own semantics, providers can still fetch extra state. An architecture relying on `EAGER` at the mapping level is harder to tune per use case.

### 25.4. Recommended Convention

Use `LAZY` for associations that are not always needed, design query-specific fetch plans, and verify SQL with integration tests. Still understand your provider's `LAZY` support, especially for to-one, inheritance, and bytecode enhancement.

---

## 26. Problems with Returning JPA Entities Directly via REST

Controller:

```java
@GetMapping("/orders")
public List<SalesOrder> getOrders() {
    return orderRepository.findRecent();
}
```

The JSON serializer may invoke:

```text
getCustomer()
getLines()
line.getProduct()
...
```

Consequences:

- N+1.
- Lazy initialization exceptions.
- Cyclic serialization with bidirectional relationships.
- Exposing fields not meant to be returned.
- Uncontrolled response size.
- SQL firing outside the service layer.

### 26.1. Use Explicit Response DTOs

```java
public record OrderDetailResponse(
    Long id,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount,
    List<OrderLineRow> lines
) {
}
```

```java
public record OrderLineRow(
    Long id,
    String sku,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {
}
```

### 26.2. Map Inside the Transaction with the Right Read Plan

```text
Service transaction
  -> execute query/query pair
  -> map DTO from fetched state
  -> return DTO
Commit/close context
Controller serializes DTO, no entity lazy-loading.
```

### 26.3. Do Not Enable Open Session In View as a Performance Solution

OSIV can mask `LazyInitializationException` by allowing late SQL, yet does not cut round-trips and can make latency/connection usage hard to control.

### 26.4. DTO Mapper Loops Also Need Profiling

If a mapper invokes nested getters for each line, even though the controller returns a DTO, N+1 still occurs **during mapping** if the fetch plan is insufficient.

---

## 27. Spring Data Projections

Spring Data JPA can support interface-based projections and DTO projections.

Example interface projection:

```java
public interface OrderSummaryView {
    Long getId();
    OrderStatus getStatus();
    BigDecimal getTotalAmount();
}
```

Depending on the query/repository method, the framework can return projections instead of full entities.

### 27.1. Projections Are Not a Magic No-Join Guarantee

Nested interface projections can cause the framework to join or hydrate more related data than expected, depending on version/query method. Inspect generated SQL.

### 27.2. Explicit JPQL Constructors Are Easy to Control

When performance matters, a `select new ...` with explicit selected columns lets reviewers see a shape close to SQL.

### 27.3. Dynamic Projections

Spring Data supports dynamic projections for the same method based on a passed type, yet you must control query shape and avoid opening too many response combinations that become hard to test.

### 27.4. Reading Entities to Update Differs from Projecting for Display

Do not try to mutate fields on a projection interface/DTO and expect JPA to flush them. To write domain state, load a managed entity and manage transactions/concurrency.

---

## 28. Nested DTOs: Two Queries and Data Assembly

A dashboard displays 30 Orders and a few Lines per Order. There is no need to hydrate full entity graphs.

**Query 1:** order headers:

```java
List<OrderHeaderRow> headers = em.createQuery(
    """
    select new com.example.shop.api.OrderHeaderRow(
        o.id, o.status, o.totalAmount
    )
    from SalesOrder o
    where o.id in :ids
      and o.tenantId = :tenant
    """,
    OrderHeaderRow.class
)
.setParameter("ids", pageIds)
.setParameter("tenant", tenant)
.getResultList();
```

**Query 2:** flattened line DTO rows:

```java
List<OrderLineFlatRow> lines = em.createQuery(
    """
    select new com.example.shop.api.OrderLineFlatRow(
        o.id,
        l.id,
        p.sku,
        p.name,
        l.quantity,
        l.unitPrice
    )
    from OrderLine l
    join l.order o
    join l.product p
    where o.id in :ids
      and o.tenantId = :tenant
    order by o.id, l.id
    """,
    OrderLineFlatRow.class
)
.setParameter("ids", pageIds)
.setParameter("tenant", tenant)
.getResultList();
```

Then group:

```java
Map<Long, List<OrderLineFlatRow>> linesByOrder =
    lines.stream().collect(
        Collectors.groupingBy(
            OrderLineFlatRow::orderId
        )
    );
```

### 28.1. Why Is This Approach Strong?

- No managed collection proxies to initialize.
- Queries select only the fields needed in the response.
- Two SQL queries for the whole page instead of 1+N per Order.
- Easy to control line ordering and grouping.

### 28.2. Still Must Bound Total Lines

If 30 Orders each have 50,000 Lines, query 2 is still too large. Paginate Lines separately or return only a summary/preview.

### 28.3. Watch Out for Duplicate Rows from Joining More Associations

If a DTO query joins multiple to-many relationships simultaneously, Cartesian multiplication still happens. Projection does not rescue a join with bad cardinality.

### 28.4. Records/Classes Need Matching Constructors

`OrderHeaderRow` and `OrderLineFlatRow` are application-defined DTO types with constructor signatures matching the query, such as Java records.

---

## 29. Only Need COUNT/SUM: Do Not Load the Entire Collection

Wrong:

```java
int lineCount = order.getLines().size();
```

If the collection is unloaded, the provider may initialize many entities just to obtain the size; extra-lazy optimizations have provider-specific, non-portable behavior.

If you only need line counts for 50 Orders, use an aggregate query:

```java
List<Object[]> counts = em.createQuery(
    """
    select l.order.id, count(l)
    from OrderLine l
    where l.order.id in :ids
    group by l.order.id
    """,
    Object[].class
)
.setParameter("ids", pageIds)
.getResultList();
```

### 29.1. Avoid Counting Each Order in a Loop

Wrong:

```java
for (Long id : pageIds) {
    long count = countLinesForOrder(id);
}
```

That is also a form of N+1, even without lazy associations.

### 29.2. Grouped Aggregate Query

One `GROUP BY l.order.id` query can return counts for the entire page. Map to `Map<Long, Long>`; Orders without Lines default to 0.

### 29.3. Tenant Filtering

If IDs are not guaranteed to come from an authorized scope or risk tampering, join/filter by `order.tenantId` in the aggregate query. Do not rely purely on client-supplied IDs.

### 29.4. Counter Cache / Denormalization

If the count is hot data, you can maintain `lineCount` on Order/read model, though it requires atomic updates and reconciliation; do not adopt it just because a group query is slightly slow.

---

## 30. Filtering by Children: Avoid Fetching Whole Collections to Check One Condition

A poor approach:

```java
for (SalesOrder order : orders) {
    boolean hasExpensiveLine = order.getLines().stream()
        .anyMatch(
            l -> l.getUnitPrice().compareTo(
                new BigDecimal("1000")
            ) > 0
        );
}
```

If you only need Orders containing at least one high-priced Line, use a query predicate:

```jpql
select o
from SalesOrder o
where o.tenantId = :tenant
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.unitPrice > :minPrice
  )
order by o.id
```

### 30.1. Why Is `EXISTS` Usually Beneficial?

The DB can apply predicates/indexes without loading every child entity into Java. It keeps the root query's cardinality at the Order level.

### 30.2. Do Not Fetch-Join a Filtered Collection and Treat It as Complete

A query joining children with a filter condition may represent only a subset. If you map that subset as an initialized full collection, business code may wrongly assume "this Order only has these Lines".

### 30.3. Separate Predicate Joins from Fetch Plans

Filter root Orders using `EXISTS`, then select a DTO/entity graph for the data that truly needs display. Do not make one fetch join with collection-filtering predicates serve both roles when semantics are unclear.

---

## 31. Sorting by a Related Field

A list page needs ordering by `Customer.name`. You can join the to-one association:

```jpql
select new com.example.shop.api.OrderListRow(
    o.id, c.name, o.status, o.totalAmount, o.createdAt
)
from SalesOrder o
join o.customer c
where o.tenantId = :tenant
order by c.name asc, o.id desc
```

### 31.1. Joining to Sort Does Not Require Fetching the Whole Entity

A projection selecting `c.name` is enough. If loading entity roots only, a query joining `Customer` for sorting does not necessarily initialize the `Customer` association.

### 31.2. Sorting by a Collection Field Is a Different Matter

Sorting Orders by `OrderLine.product.name` when each Order has many Lines raises a question: use `MIN`/`MAX`, first line, or an aggregate? Without defining a root-level sort key, joining can multiply rows and break pagination.

### 31.3. Count Query Must Keep Filters, Not Ordering

A count query does not need `ORDER BY`; omit sorting and irrelevant joins when they do not affect filter semantics.

### 31.4. Matching Indexes

For to-one joins/`ORDER BY`, the database may need indexes on FK and sort fields depending on the plan. The right fetch strategy without indexes is still slow.

---

## 32. Transaction Boundaries and N+1

When the mapper runs inside a transaction:

```java
@Transactional(readOnly = true)
public List<OrderListRow> listOrders(String tenant) {
    // Load entities, map DTO.
}
```

A clear transaction helps manage `EntityManager` scope, yet **does not automatically reduce query count**. If the mapper traverses lazy associations, N+1 still occurs.

### 32.1. `@Transactional(readOnly=true)` Does Not Optimize Query Shapes

It can act as a hint/optimization for the transaction manager/provider. The SQL access pattern still must be designed.

### 32.2. Isolation Affects Multi-Query Plan Consistency

Two-step pagination / explicit multi-query DTOs under `READ COMMITTED` can see different commits between statements. If the response needs a consistent snapshot, consider suitable isolation / read models / versions.

### 32.3. Longer Transactions Mean Higher Contention Risk

Do not keep a transaction open while rendering templates, calling remote APIs, or streaming responses for a long time unintentionally. Separate the read phase from serialization/streaming properly.

### 32.4. A Single Query Does Not Guarantee Every Business Invariant

A `SELECT JOIN FETCH` returning a graph is only a snapshot read under database isolation. If you later update inventory or order status, optimistic/pessimistic locking and DB constraints are still required.

---

## 33. Does the First-Level Cache Eliminate N+1?

The persistence context (L1) holds managed instances by identity. If 100 Orders reference the same Customer, that Customer may only need to be loaded once.

### 33.1. That Is an Accidental Improvement from Data Distribution

If next week has 100 distinct Customers, query count jumps. Do not design a hot-path endpoint assuming customers always share IDs.

### 33.2. `EntityManager` Scope Matters

Each request/transaction with a fresh persistence context starts with a "cold" L1. Benchmarks reusing one long-lived EM with all Customers pre-loaded can give overly optimistic results.

### 33.3. L2 Cache Can Hide N+1 in Warm Runs

A shared L2 cache can reduce to-one SQL fetches, yet still incurs cache lookup / object hydration overhead; invalidation/staleness strategies must be understood.

### 33.4. Do Not Enable L2 Merely to Fix N+1

If the query plan is flawed, L2 does not guarantee stable query counts/latency during cold starts, cache misses, or rapid updates. Fix the access pattern before layering on caching as an additional optimization.

---

## 34. Does the Fetch Plan Affect Domain Correctness?

Yes, if code accidentally treats "fetched" as "the complete relationship".

### 34.1. Partially Loaded Collections

If a query selects only `ACTIVE` Lines and attaches them to `Order.lines`, a domain method like `order.totalLineCount()` may return a wrong result because the collection does not represent all DB rows.

### 34.2. Entity Graphs Do Not Replace Authorization

If `Customer` holds private fields and a graph loads `Customer`, the response DTO must still whitelist attributes. Do not serialize the entire `Customer` entity just because it was already fetched.

### 34.3. Soft-Delete / Tenant Filters

If a use case wants only active Lines, clear filter semantics are needed. Do not assume `JOIN FETCH` understands soft-delete/status by default unless mapping/provider filters are configured and tested.

### 34.4. Versioning and Locking

An `EntityGraph` can load versioned entities; it does not automatically validate a response's business version or lock rows against concurrent writes. Fetch plans and concurrency plans are separate designs.

---

## 35. Designing a Repository Around Use Cases

Instead of just:

```java
interface SalesOrderRepository {
    List<SalesOrder> findAll();
}
```

define clearer methods:

```java
interface SalesOrderReadRepository {

    List<OrderListRow> findListRows(
        String tenant,
        OrderStatus status,
        int pageSize
    );

    Optional<OrderDetailResponse> findDetail(
        String tenant,
        long orderId
    );

    List<Long> findPageIds(
        String tenant,
        OrderStatus status,
        int offset,
        int limit
    );

    List<SalesOrder> fetchPageGraph(
        String tenant,
        List<Long> orderIds
    );
}
```

### 35.1. Method Names Reflect the Expected Fetch Plan

`findListRows` implies DTO-only, `findDetail` implies a complete detail response, and `fetchPageGraph` explicitly indicates fetching a graph for a bounded set of IDs.

### 35.2. Repositories Do Not Have to Return Entities

Read repositories can return DTO projections. Write repositories can focus on managed aggregates. This is a helpful separation when use cases diverge.

### 35.3. Do Not Expose Unbounded Graph Fetches

`fetchPageGraph(ids)` should enforce maximum ID counts and tenant scope rather than accepting an arbitrary 100,000 IDs from users.

### 35.4. Pair Tests with Method-Level Contracts

Each read method needs regression tests: returned data, filters/authorization, SQL budget, and pagination ordering.

---

## 36. A Complete List Service Flow Using DTO Projection

```java
@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<OrderListRow> listRecent(
            String authorizedTenant,
            int pageSize
    ) {
        int safeSize = Math.min(
            Math.max(pageSize, 1),
            100
        );

        return em.createQuery(
            """
            select new com.example.shop.api.OrderListRow(
                o.id,
                c.name,
                o.status,
                o.totalAmount,
                o.createdAt
            )
            from SalesOrder o
            join o.customer c
            where o.tenantId = :tenant
            order by o.createdAt desc, o.id desc
            """,
            OrderListRow.class
        )
        .setParameter("tenant", authorizedTenant)
        .setMaxResults(safeSize)
        .getResultList();
    }
}
```

### 36.1. No Lazy-Loading Loops

DTOs are constructed from query results; code never traverses `order.getCustomer()` for each Order.

### 36.2. Bound Page Size

If a client sends `pageSize=1000000`, the API still returns at most 100. Performance needs budgets on both UI and backend.

### 36.3. Server-Side Authorized Tenant

`authorizedTenant` must come from the security context / validated scope, never trusting an arbitrary header. A good query plan must never trade away data isolation.

### 36.4. What If the List Needs Customer Email Added?

Update the DTO/query to include `c.email` and check authorization. Do not put the entire `Customer` entity into the response just to add one field.

---

## 37. A Detail Service Reading a Controlled Graph

```java
@Service
public class OrderDetailService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public OrderDetailResponse getDetail(
            String authorizedTenant,
            long orderId
    ) {
        SalesOrder order = em.createQuery(
            """
            select o
            from SalesOrder o
            join fetch o.customer
            where o.id = :id
              and o.tenantId = :tenant
            """,
            SalesOrder.class
        )
        .setParameter("id", orderId)
        .setParameter("tenant", authorizedTenant)
        .getSingleResult();

        List<OrderLine> lines = em.createQuery(
            """
            select l
            from OrderLine l
            join fetch l.product
            where l.order.id = :id
              and l.order.tenantId = :tenant
            order by l.id
            """,
            OrderLine.class
        )
        .setParameter("id", orderId)
        .setParameter("tenant", authorizedTenant)
        .getResultList();

        List<OrderLineRow> lineRows = lines.stream()
            .map(l -> new OrderLineRow(
                l.getId(),
                l.getProduct().getSku(),
                l.getProduct().getName(),
                l.getQuantity(),
                l.getUnitPrice()
            ))
            .toList();

        return new OrderDetailResponse(
            order.getId(),
            order.getCustomer().getName(),
            order.getStatus(),
            order.getTotalAmount(),
            lineRows
        );
    }
}
```

### 37.1. Fixed Two Queries

One query for Order+Customer, one query for Lines+Products: no extra Product query per line when fetch join operates properly on the target provider.

### 37.2. If the Detail Is Very Large

Replace `List<OrderLineRow>` with a paginated Lines endpoint; Order detail returns a summary/count instead of the entire collection.

### 37.3. Do Not Return Managed Entities

The service returns a DTO after mapping inside the transaction, avoiding serializer lazy loading.

### 37.4. Exception When Order Is Not Found

`getSingleResult()` can throw `NoResultException`; the service/controller must map it to 404 per policy rather than returning 500. Crucially, authorization filters must not be omitted.

---

## 38. A Service Using Two-Step Pagination

Conceptual code:

```java
@Transactional(readOnly = true)
public List<SalesOrder> pageWithLines(
        String tenant,
        int pageIndex,
        int pageSize
) {
    int limit = Math.min(Math.max(pageSize, 1), 100);
    int offset = Math.multiplyExact(
        Math.max(pageIndex, 0),
        limit
    );

    List<Long> ids = em.createQuery(
        """
        select o.id
        from SalesOrder o
        where o.tenantId = :tenant
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setParameter("tenant", tenant)
    .setFirstResult(offset)
    .setMaxResults(limit)
    .getResultList();

    if (ids.isEmpty()) {
        return List.of();
    }

    List<SalesOrder> fetched = em.createQuery(
        """
        select distinct o
        from SalesOrder o
        left join fetch o.customer
        left join fetch o.lines
        where o.id in :ids
          and o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("ids", ids)
    .setParameter("tenant", tenant)
    .getResultList();

    Map<Long, SalesOrder> byId = fetched.stream()
        .collect(Collectors.toMap(
            SalesOrder::getId,
            Function.identity()
        ));

    return ids.stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();
}
```

### 38.1. This Code Loads Only Order+Customer+Lines

If the response needs Product names, add a fetch strategy for `Product` via a subgraph, a separate query, or batching. Do not assume fetching `Lines` automatically fetches `Products`.

### 38.2. Need Long for Offset?

JPA `setFirstResult` takes an `int`. For very deep pagination, switch to keyset/cursor rather than unbounded offset arithmetic. `Math.multiplyExact` detects overflow rather than silently wrapping.

### 38.3. Do Not Return Entities Publicly to REST

The example returns entities to illustrate fetching. Production services can map DTOs right inside the transaction.

### 38.4. Same Transaction Does Not Guarantee Same Snapshot

`READ COMMITTED` can see concurrent changes between the page-IDs query and the fetch-graph query. Define consistency requirements and choose appropriate isolation/locks/read models.

---

## 39. Query Count Budgets per Use Case

One way to turn N+1 into a regression test is to define **SQL budgets**:

| Use Case | Fixture Data | Suggested Budget | Notes |
|---|---|---|---|
| List 50 Orders + Customer names via DTO | 50 Orders, 50 Customers | ~1 `SELECT` + count if any | Should not grow linearly with N |
| Detail 1 Order + 30 Lines + Products | 1 Order, 30 Lines | 1–3 controlled `SELECT`s | Depends on fetch strategy |
| Paginated Orders + Lines, 50 roots | 50 Orders, 200 Lines | 2–4 `SELECT`s + count | Use two-step, batch, or graph |
| Summary counts for 50 Orders | 50 Orders | 1 aggregate query | Never query count in a loop |
| Export 20,000 Orders | 20,000 Orders | Queries in chunks | No single massive `EntityManager` graph |

These numbers are **illustrative design targets**, not standard JPA limits. When caching/flushing/query execution differs, tests must measure the exact operation scope.

### 39.1. Do Not Only Test "Query Count <= 1"

With 2-phase pagination, 2 `SELECT`s can beat 1 massive join. Budgets should stem from shape and business targets.

### 39.2. Consider Fetch Strategy for Nested References

If detail Query 2 fetches `Line.product`, Product load count should not scale with Line count. Without fetching, batch size might yield 2–4 queries depending on N and distinct Products.

### 39.3. Do Not Write Overly Brittle Performance Assertions

Exact SQL count can shift across Hibernate minor versions, schema checks, or extra flushes. Bounding by operation scope and regression trend can be more resilient.

---

## 40. Testing with Hibernate Statistics

A Hibernate-specific example:

```java
SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
statistics.clear();

List<OrderListRow> rows =
    orderQueryService.listRecent("shop-a", 50);

long sqlCount =
    statistics.getPrepareStatementCount();

assertTrue(sqlCount <= 2);
```

Imports:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
```

### 40.1. This Is Not a Portable Jakarta Persistence API

`SessionFactory` and `Statistics` belong to Hibernate. Other providers require their respective metrics/interceptors/test tooling.

### 40.2. Factory-Wide Statistics Can Mix SQL from Other Threads

In parallel tests, `SessionFactory` statistics typically aggregate across the entire factory. If multiple test threads run concurrently, asserting global counts can be flaky. Use isolated test scopes or per-request SQL interceptors / datasource proxies when needed.

### 40.3. Clear Persistence Context When Testing Cold Loads

`em.clear()` helps evict L1 managed instances, though if L2 remains warm, query behavior can differ. Explicitly set cache state before testing.

### 40.4. Reset Statistics Only After Fixture/Setup

Do not count fixture-creation SQL against the budget of the method being measured.

### 40.5. Verify Data, Not Just Statement Counts

A query might execute only 1 `SELECT` yet drop Lines or duplicate Orders. Tests must assert exact IDs, ordering, Line counts, Customer/Product fields, and tenant filtering.

---

## 41. Measuring SQL via Datasource Proxy and Tracing

Another approach is instrumenting the JDBC `DataSource` to count queries per request/test.

### 41.1. Advantages

- Does not depend directly on Hibernate Statistics.
- Can categorize SQL by request/span/transaction.
- Measures JDBC duration and DB round-trips.
- Integrates with tracing.

### 41.2. Limitations

- Proxies add overhead.
- SQL executed outside request scope might be misattributed.
- Prepared statements can be reused/executed multiple times.
- Connection pooling and batching affect execution vs. statement preparation counts.

### 41.3. Useful Trace Information

```text
HTTP GET /orders
  DB SELECT orders + customers        12 ms
  DB SELECT lines for order #1         3 ms
  DB SELECT lines for order #2         3 ms
  ...
```

The trace reveals one web request issuing many identical DB spans.

### 41.4. Security

Do not send raw SQL bind parameters containing PII/payment/tokens into uncontrolled tracing. Logs/telemetry must have retention and access policies.

---

## 42. Regression Testing as Page Size Grows

A good test checks more than page size 2. Use data sizes:

```text
N=1
N=10
N=50
N=100
```

Measure `queryCount(N)`.

### 42.1. N+1 Pattern

```text
N=1    -> 2 queries
N=10   -> 11 queries
N=50   -> 51 queries
N=100  -> 101 queries
```

### 42.2. Pattern with a Suitable Read Plan

```text
N=1    -> 1–3 queries
N=10   -> 1–3 queries
N=50   -> 1–3 queries
N=100  -> 1–5 queries
```

Exact numbers depend on batch size/fetch plan. The key is **not growing nearly linearly at one SELECT per entity**.

### 42.3. Dataset Must Be Diverse

- One Customer with multiple Orders.
- Many distinct Customers.
- An Order with zero Lines.
- An Order with 50 Lines.
- Multiple Lines referencing the same Product.
- Many distinct Products.
- One or more optional relationships if mappings allow.

### 42.4. Do Not Let L2 Cache Hide Regressions

Run cold-cache and warm-cache scenarios separately. Production sees mixed traffic; a warm-only test can miss N+1 on cache misses.

---

## 43. Indexing and Query Plans Still Matter

A query:

```sql
SELECT ...
FROM sales_order o
JOIN customer c ON c.customer_id = o.customer_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 50;
```

can be fast or slow depending on database statistics/indexes.

### 43.1. Indexes Often Worth Considering

- `sales_order(tenant_id, created_at, order_id)`.
- `sales_order(customer_id)` if querying by Customer.
- `order_line(order_id)` for loading Lines of an Order/page.
- `order_line(product_id)` if querying by Product.
- PK indexes on Customer/Product IDs.

### 43.2. Do Not Create Every Index "Just to Be Safe"

Indexes increase write overhead, disk usage, and maintenance cost. Inspect actual `EXPLAIN`/`ANALYZE` or execution plans on the target database.

### 43.3. Low Query Count Can Still Be Slow

A to-many fetch join of 100,000 rows can consume more bytes/CPU than 3 small well-indexed queries.

### 43.4. Sorting and DISTINCT Have Costs

`DISTINCT` + `ORDER BY` + joins can force large DB sorts/hashes. Observe the execution plan rather than looking only at statement counts.

---

## 44. N+1 and Pagination in Spring Data `Page`

A repository:

```java
Page<SalesOrder> findByTenantId(
    String tenantId,
    Pageable pageable
);
```

can return root Orders for the right page. Yet when a mapper calls `order.getLines()` for each Order, N+1 still occurs.

### 44.1. Do Not Mechanically Fix by Fetch-Joining a Collection in `Page`

`Page<SalesOrder>` normally requires page results plus a count query. Collection fetch joins can trigger in-memory pagination fallbacks/exceptions, duplicate root complications, and invalid count queries.

### 44.2. For Simple List Rows

Use a projection query with `Pageable` or an explicit custom query, without collection fetches.

### 44.3. For Pages Needing Nested Children

Fetch page IDs and then query Lines/Products for the whole page via batch projection or two-phase graph fetching. Assemble into DTOs and preserve order.

### 44.4. Total Count Can Be Expensive

If the UI only needs "is there a next page?", `Slice` or cursor pagination can avoid expensive full counts. Choice depends on UX/API contracts.

---

## 45. Do Not Serialize Entity Graphs to "Save Writing DTOs"

A common issue:

```java
@Entity
public class SalesOrder {
    @ManyToOne(fetch = LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

If Jackson sees bidirectional fields, it can keep traversing:

```text
Order -> Lines -> Order -> Lines -> ...
```

Beyond N+1, cyclic serialization or oversized payloads can occur.

### 45.1. `@JsonIgnore` Does Not Replace Fetch Planning

Excluding a field from JSON stops Jackson from traversing it, yet does not fix lazy loads performed by mappers or other business code. Domain entities are also used outside HTTP.

### 45.2. DTO Contracts Are Clearer

An `OrderDetailResponse` contains only allowed, pre-fetched fields, keeping the API stable even if entity mappings change.

### 45.3. Do Not Let Clients Dictate Arbitrary Nested Depth

An unbounded GraphQL/REST `include` parameter can cause "unbounded graph fetch". Enforce query cost/depth budgets and normalized resolvers/batching.

---

## 46. GraphQL DataLoader and N+1

N+1 is not exclusive to REST. GraphQL resolvers can do:

```text
orders resolver:
  load 50 Orders

customer resolver for each Order:
  repository.findById(customerId)
  repeated 50 times
```

### 46.1. Batch-by-IDs

The DataLoader pattern collects customer IDs:

```text
customer IDs = [1, 2, 3, ..., 50]
SELECT ... FROM customer WHERE id IN (...)
```

Map results back to the corresponding request keys.

### 46.2. Watch Authorization/Tenancy

Batch resolvers must preserve tenant scope / security context. Never share a global DataLoader cache across requests/users if it risks leaking customers from another tenant.

### 46.3. GraphQL Nested Depth

If a client asks for `Orders → Lines → Products → Categories`, multiple batch layers may be needed; control complexity and query budgets.

### 46.4. `EntityGraph` Is Not Mandatory for GraphQL

You can use DataLoader + DTO projections / explicit queries if the graph depends on query shape and cost is easier to manage that way.

---

## 47. Background Exports: Avoiding N+1 and Memory Explosion

A batch export:

```java
List<SalesOrder> orders =
    repository.findAll();

for (SalesOrder order : orders) {
    writeCsvLine(
        order.getCustomer().getName(),
        order.getTotalAmount()
    );
}
```

can:

- Load the entire table into memory.
- Trigger N+1 when reading `Customer`.
- Retain a huge persistence context.
- Cause GC pauses and out-of-memory errors.
- Hold a long-running transaction open.

### 47.1. Better: Chunked DTO Query

Read in chunks of 500–2,000 rows depending on workload, selecting columns directly:

```jpql
select new com.example.shop.api.OrderExportRow(
    o.id, c.name, o.totalAmount, o.createdAt
)
from SalesOrder o
join o.customer c
where o.tenantId = :tenant
order by o.id
```

### 47.2. Keyset/Cursor for Large Exports

Use `where o.id > :lastId order by o.id` (if IDs are suitably monotonic) instead of deep `OFFSET`.

### 47.3. Do Not Hold All Results

Write each chunk to the output/sink under a streaming contract. Handle backpressure, retries, security, and transaction consistency.

### 47.4. If a Snapshot Report Is Needed

Define a cutoff/snapshot ID and isolation/read model, rather than just "read to end of table". Concurrent writes can cause records to appear/disappear between chunks.

### 47.5. External Output Does Not Roll Back with the DB

If an export writes to a file/cloud storage mid-transaction and fails, a resumable/idempotent export flow is required. Query planning solves only the data-access performance part.

---

## 48. Write Workflows Differ from Read-Only Projections

An Order state-transition service:

```java
@Transactional
public void shipOrder(
        long orderId,
        String tenant
) {
    SalesOrder order = em.createQuery(
        """
        select o
        from SalesOrder o
        where o.id = :id
          and o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("id", orderId)
    .setParameter("tenant", tenant)
    .getSingleResult();

    order.ship(); // Assumed domain method with state checks.
}
```

If the domain method only needs `status` and `version`, do not fetch `lines`/`customer` merely because the detail view also uses `SalesOrder`.

### 48.1. N+1 in Write Workflows

If processing a batch of 100 Orders and `ship()` reads Products/Lines for each Order, use a corresponding batch query/fetch plan. Still weigh transaction size, locks, and optimistic conflicts.

### 48.2. Fetch Join Does Not Replace Locking

A `join fetch` loads data; it does not mean acquiring `PESSIMISTIC_WRITE` on all related rows. When updating inventory, protect invariants properly inside the transaction.

### 48.3. Do Not Use DTOs to Write Directly

Projections can verify status, yet are not managed. Updates must load managed entities or execute atomic DML according to the business contract.

### 48.4. Read Less to Keep Transactions Shorter

Reducing over-fetch in write operations can lower latency and DB resource hold time. Still, never skip reading data required to enforce invariants.

---

## 49. N+1 Triggered by Entity Callbacks or Validators

A custom entity listener / `@PreUpdate` accessing a relation:

```java
@PreUpdate
void audit() {
    String customerName = customer.getName();
    // ...
}
```

If batch-updating 100 Orders and each callback lazy-loads `Customer`, N+1 can occur **during flush**.

### 49.1. Avoid Database-Heavy Callbacks

Lifecycle callbacks should do local, predictable work. Do not query associations or call external services inside a flush callback.

### 49.2. Cascading Bean Validation

`@Valid` on associations can trigger object graph traversal depending on state/lazy rules. Do not assume every cascade validation always fetches all DB relations; verify provider-specific behavior.

### 49.3. Entity Listeners Are Hard to Spot in Service Code

When SQL logs show queries firing on flush/commit without an obvious service loop, inspect listeners, converters, validation, and provider callbacks.

### 49.4. Fix in the Design

Decouple audit payloads from lazy relationships; store already-available IDs/values or prepare required data explicitly before flush per transaction policy.

---

## 50. Controlling Caches When Measuring N+1

### 50.1. L1 Cache

Within one `EntityManager`, an already-loaded Customer ID may not need another SQL query.

### 50.2. L2 Cache

If the provider's shared cache holds `Product`, lazy access may make fewer DB round-trips. Yet cold starts / cache misses still exhibit the N+1 structure.

### 50.3. Query Cache

Some providers cache query results (not part of a common portable JPA API). Query caching can affect root SQL query counts, but does not automatically eliminate secondary lazy loads.

### 50.4. Benchmark Across Multiple Scenarios

- Cold L1 / cold L2.
- Fresh EM per request / long-lived EM.
- Warm L2 reference data.
- High-cardinality unique customers/products.
- Large and small collections.

### 50.5. Caching Does Not Fix Cardinality Explosion

An L2 hit does not turn an SQL join of 1,000,000 duplicated rows into a small join. Query design still needs row-multiplication evaluation.

---

## 51. Multi-Tenancy and Security When Fetching

A to-one fetch join query:

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.tenantId = :authorizedTenant
```

applies the tenant filter only to `Order`. If data was mapped or authorized improperly, a foreign key could still point to a Customer from another tenant.

### 51.1. Domain/DB Constraints Must Be Consistent

In a shared-schema multi-tenant design, you may need tenant-scoped composite FKs, validation/service rules, or provider tenant-isolation support. Do not rely on fetch join to prevent cross-tenant references on its own.

### 51.2. DTOs Returning Fewer Fields Reduce Data-Leak Risk

If the API only needs `Customer.name`, a DTO projection does not hydrate or expose email/address.

### 51.3. DataLoader/Cache Keys Must Include Tenant Scope

For GraphQL / application-level caches, a key like `Customer#42` may be insufficient if IDs are tenant-scoped. Include namespaces and authorization.

### 51.4. Query Budgets Do Not Replace Security Checks

Never drop a tenant predicate just so SQL uses an index better. Improve indexes/schemas appropriately to preserve both access control and performance.

---

## 52. Anti-Patterns: "Simple" Fixes That Cost Heavily

### 52.1. Switching Every Relation to `EAGER`

Can shift N+1 into over-fetch / secondary queries. Unsuitable for every use case.

### 52.2. Fetch-Joining All To-Many Collections

Easily causes Cartesian multiplication, memory spikes, and multiple-bag limitations.

### 52.3. Collection Fetch Join with `Pageable`

Can paginate in memory or fail; use ID paging / two-step.

### 52.4. Just Adding `DISTINCT`

Does not magically make DB join rows disappear.

### 52.5. Using DTOs While the Mapper Still Calls Lazy Getters

DTOs do not prevent N+1 if built by looping over entity associations.

### 52.6. Letting the JSON Serializer Touch the Entity Graph

Risks late SQL, N+1, cyclic graphs, and data leakage.

### 52.7. Enabling OSIV to "Fix" `LazyInitializationException`

Can cause N+1 to run silently outside service transactions.

### 52.8. Enabling L2 to Hide N+1

Cold-cache behavior stays bad; adds consistency costs.

### 52.9. Setting an Enormous `BatchSize`

Prone to overly long `IN` lists, parameter limits, and memory overhead.

### 52.10. Using Subselect Collection Fetching for Unbounded Contexts

Can pull in far more collections than the screen needs to display.

### 52.11. Running Count Queries in a Loop

`countLines(orderId)` for 100 Orders equals 100 round-trips; grouped aggregation is better.

### 52.12. Loading an Entire Collection Just to Call `size()`

Can hydrate thousands of children; consider a `COUNT` query.

### 52.13. Filtering a Fetch-Joined Collection and Treating It as Complete

Risks business logic operating on partial collection state.

### 52.14. Pagination Without a Tie-Breaker

Can return duplicate or missing rows when sort values tie.

### 52.15. Trusting an `IN` Query to Preserve ID Order

SQL does not guarantee it; reorder in memory or use an appropriate `ORDER BY` expression.

### 52.16. Measuring Only One Fixture

1 Order / 1 Customer will not catch N+1 at scale.

### 52.17. Measuring Only SQL Count

One giant join can be worse than a few well-scoped queries.

### 52.18. Putting All Associations into One Global `EntityGraph`

The graph becomes too broad and unsuited to individual endpoints.

### 52.19. Using Entity Queries When Only Scalars Are Needed

Unnecessary over-fetch and managed object allocation.

### 52.20. Changing Domain `List` to `Set` Just to Avoid `MultipleBagFetchException`

Can silence a provider error while leaving row explosion unresolved.

### 52.21. Mixing Persistence Contexts When Mapping DTOs

Passing entities outside a transaction and then accessing lazy associations can fail or trigger unplanned SQL.

### 52.22. Sharing One EM Across Multiple Threads

Not thread-safe and risks state/transaction errors, not an optimization.

### 52.23. Using Fetch Join as a Lock

Fetch plans do not replace optimistic/pessimistic concurrency control.

### 52.24. Forgetting Indexes for FK / `ORDER BY`

A query with a clean N+1 fix is still slow if it table-scans/sorts.

### 52.25. Ignoring Database Row Count / Transfer Size

10,000 duplicated joined rows for one Order burn network and hydration time.

### 52.26. Graph Queries Omitting Tenant Filters

Can cross authorized scopes and leak data.

### 52.27. Modifying Repository Methods Without Updating SQL Regression Tests

An endpoint can slip back into N+1 when a new field is added.

### 52.28. Keeping an `EntityManager` Open Throughout a Long Export

Memory/persistence context grows large, and transaction duration/resources become hard to control.

### 52.29. Adding an API Field by Enabling `EAGER` on the Entity

One new endpoint can slow down all existing endpoints.

### 52.30. Thinking `@BatchSize` Is a Jakarta Persistence Standard

It is a Hibernate extension and needs version-specific configuration/testing.

---

## 53. Roadmap for Investigating a Slow Endpoint

A pragmatic sequence:

**Step 1 — Write down the use case.** What does the endpoint return, what is the page size, and what filters and permissions apply?

**Step 2 — Capture traces/SQL for a single request.** Count `SELECT`s per table and round-trips; look for repeating `WHERE child_id=?` patterns.

**Step 3 — Locate the Java line triggering lazy access.** It could be in a mapper, serializer, listener, or GraphQL resolver.

**Step 4 — Measure cardinality.** How many root Orders, distinct Customers, Lines/order, and Products/line?

**Step 5 — Choose the query plan matching the shape.**
- List with few fields → DTO projection.
- Small detail → fetch join / `EntityGraph`.
- Page roots + collection → two-step IDs.
- Multiple collections → a few queries / batch fetch.
- Large export → chunked projections / keyset.

**Step 6 — Verify correctness.** No missing Lines, no duplicate roots, proper ordering/paging, and proper tenant scope.

**Step 7 — Re-measure on a sufficiently large dataset.** Query count, rows, bytes, latency, memory, and plan.

**Step 8 — Add a regression test.** Assert an appropriate SQL budget with diverse data shapes.

**Step 9 — Monitor production.** P95/P99, DB load, cache hit/miss, pool waits, and post-deploy anomalies.

**Step 10 — Fine-tune.** Indexes, batch size, graph depth, page size, and DB execution plans.

---

## 54. Practice: Designing Fetch Plans for Six Use Cases

### Use Case A — Admin List of 20 Orders

**Needed:** ID, status, customer name, total.

**Proposal:** DTO projection joining Customer, without Lines. Paginate at DB by `createdAt`/`id`.

**Why:** Read cost stays close to displayed row count; no collection hydration.

### Use Case B — Detail of One Order with at Most 20 Lines

**Needed:** Order, Customer, Lines, Product names.

**Proposal:** A controlled fetch graph or two queries: Order+Customer and Lines+Product.

**Why:** Small cardinality, easy to avoid nested N+1.

### Use Case C — List 100 Orders with a 5-Line Preview Each

**Needed:** Paged root Orders, at most 5 Lines per Order.

**Proposal:** Page Order IDs; query preview Lines via DB window function / native SQL or a suitable read model. Do not fetch all Lines and slice in Java if Lines are numerous.

**Why:** "5 Lines per Order" is **top-N per group**, not a simple collection join fetch.

### Use Case D — Export 100,000 Order Headers

**Needed:** A few scalars per Order.

**Proposal:** Chunked/keyset DTO projections, not full entities.

**Why:** Reduces memory and avoids N+1 on Customer.

### Use Case E — Transition 1 Order to SHIPPED

**Needed:** `status`, `version`, and rule checks; possibly `ShippingInfo`.

**Proposal:** Managed `Order` with only required to-one/embedded state; transaction/optimistic version.

**Why:** Do not fetch Lines if they do not participate in invariants.

### Use Case F — GraphQL Orders → Customer → Product Recommendations

**Needed:** Shape depends on client query.

**Proposal:** DataLoader / batch-by-IDs and query complexity budget; do not let clients request unbounded graphs.

**Why:** Query shape varies and multiple resolver layers can cause nested N+1.

---

## 55. Guided Practice Exercises

### Exercise 1 — Identifying 1+N

A query fetches 40 Orders, then reads 40 Customers via lazy access.

**Hint:** With distinct customers and cold cache, roughly 41 `SELECT`s may run.

### Exercise 2 — N Does Not Equal Order Count

40 Orders share one Customer. Are 41 queries guaranteed?

**Answer:** No; L1 identity map / L2 cache can reduce Customer loads.

### Exercise 3 — LAZY Mapping

Is `@ManyToOne` `LAZY` by default?

**Answer:** No; `@ManyToOne` defaults to `EAGER`.

### Exercise 4 — EAGER and SQL

Does changing `customer` to `EAGER` guarantee loading Orders+Customers in one `JOIN`?

**Answer:** No. The provider may use secondary queries.

### Exercise 5 — N+1 in Mapper

The repository runs only one query, while the mapper calls `o.getCustomer().getName()` in a loop.

**Hint:** N+1 can live in the mapper instead of the repository.

### Exercise 6 — N+1 in Serializer

A controller returns Entities directly.

**Hint:** JSON getters can lazy-load; prefer DTOs.

### Exercise 7 — JOIN vs. JOIN FETCH

Does `join o.customer c` necessarily initialize the `Customer` association?

**Answer:** No; `join` serves query semantics, whereas `fetch join` requests fetching.

### Exercise 8 — INNER and LEFT

Orders may have no Customer. Use `join fetch` or `left join fetch` to keep owners?

**Hint:** `LEFT` fits optional associations.

### Exercise 9 — Projection

Write a DTO containing id, customer name, and total without loading the full entity graph.

**Hint:** `select new ... from SalesOrder o join o.customer c`.

### Exercise 10 — DTO Record

Why might a constructor expression report that no matching constructor was found?

**Hint:** Check FQCN and constructor parameter types/order.

### Exercise 11 — Root Pagination

Page 20 Orders needing Customers but not Lines.

**Hint:** To-one fetch join or DTO projection usually works well with DB pagination.

### Exercise 12 — One-to-Many Multiplication

One Order has 10 Lines. How many rows can a to-many fetch-join SQL query return?

**Answer:** Potentially 10 joined rows for that Order.

### Exercise 13 — DISTINCT

Does `select distinct o` prevent SQL from producing many joined rows?

**Answer:** Not guaranteed; root deduplication differs from row multiplication.

### Exercise 14 — Collection Fetch Join + Limit

Why does `LIMIT 20` rows not equal 20 Orders?

**Hint:** One Order with multiple Lines occupies multiple SQL rows.

### Exercise 15 — Hibernate Fail-on-Pagination

Which property helps catch collection fetch pagination misuse?

**Hint:** `hibernate.query.fail_on_pagination_over_collection_fetch=true` (Hibernate-specific).

### Exercise 16 — Two-Step Page

What does the first step of two-step pagination select?

**Answer:** Root Order IDs matching the filter/order/page.

### Exercise 17 — Second Step

What does step 2 select?

**Hint:** Fetch associations for those exact page IDs, with tenant predicates.

### Exercise 18 — IN Ordering

Why must results be reordered by page ID order?

**Hint:** SQL `IN` does not guarantee input ordering.

### Exercise 19 — Count

Should a count query fetch-join Lines?

**Answer:** No; count according to root/filter semantics.

### Exercise 20 — Keyset

Sorting `createdAt desc` requires what tie-breaker?

**Hint:** `id desc` and a cursor predicate over both fields.

### Exercise 21 — Many Collections

An Order has 20 Lines and 15 Payments; joining both can produce how many rows?

**Answer:** Around 300 rows for one Order before filters.

### Exercise 22 — MultipleBagFetchException

Is this a standard JPA API or Hibernate-specific?

**Answer:** Hibernate-specific.

### Exercise 23 — List vs. Set

Does switching `List` to `Set` eliminate Cartesian multiplication?

**Answer:** No.

### Exercise 24 — EntityGraph

How is a graph needing only `Customer` declared?

**Hint:** `@NamedEntityGraph` with `@NamedAttributeNode("customer")`.

### Exercise 25 — Query Hint

What is the Jakarta fetch-graph hint name?

**Answer:** `jakarta.persistence.fetchgraph`.

### Exercise 26 — loadgraph

`Lines` is omitted from a `loadgraph`. What behavior does it follow?

**Hint:** Mapping/default fetch semantics for attributes outside the graph.

### Exercise 27 — Graph SQL Count

Does `EntityGraph` guarantee a single SQL statement?

**Answer:** No; the provider chooses the loading plan.

### Exercise 28 — Subgraph

Order detail needs `Line.product`.

**Hint:** Use `@NamedSubgraph` on the `lines` attribute or dynamic `addSubgraph("lines")`.

### Exercise 29 — Spring Data `@EntityGraph`

Is using `@EntityGraph` with a collection on a `Page` repository always safe?

**Answer:** No, collection pagination must be accounted for.

### Exercise 30 — BatchSize

Which namespace does `@BatchSize` belong to?

**Hint:** `org.hibernate.annotations.BatchSize`, a provider extension.

### Exercise 31 — Batch Query Count

100 Orders, batch size 25. Ideally, roughly how many collection queries?

**Answer:** Around 4, depending on provider/context state.

### Exercise 32 — Huge Batch Size

Why not set batch size to 10,000?

**Hint:** `IN` list / parameter limits, memory, and plan cost.

### Exercise 33 — SUBSELECT

What risk can `SUBSELECT` fetching carry?

**Hint:** Loading more owners/collections than the use case actually needs.

### Exercise 34 — Counting Lines

Need Line counts for 50 Orders without loading collections.

**Hint:** `GROUP BY l.order.id` for the whole page.

### Exercise 35 — Filtering Lines

Need Orders having `Line.unitPrice > 1000`.

**Hint:** `EXISTS` subquery against root Order.

### Exercise 36 — Filtering a Fetched Collection

Why not filter fetch-joined Lines and treat `order.lines` as all Lines?

**Hint:** A partial collection can be misinterpreted in domain logic.

### Exercise 37 — Sorting by Customer

Sort Orders by `Customer.name`.

**Hint:** Join to-one and `order by c.name`; no need to fetch the full Customer if using DTOs.

### Exercise 38 — Sorting by Lines

Why is sorting an Order by `Product.name` of "a Line" ambiguous?

**Hint:** Define `MIN`/`MAX`/first line or an aggregate sort key first.

### Exercise 39 — Transaction

Does `@Transactional(readOnly=true)` automatically reduce N+1?

**Answer:** No.

### Exercise 40 — Isolation

Does two-step pagination under `READ COMMITTED` default to the same snapshot?

**Answer:** No; define consistency explicitly.

### Exercise 41 — L2 Cache

Warm L2 reduces SQL; does that prove the query plan has no N+1?

**Hint:** No; cold-cache scenarios can expose it.

### Exercise 42 — Hibernate Statistics

Which API retrieves prepared statement count?

**Hint:** `SessionFactory.getStatistics().getPrepareStatementCount()`.

### Exercise 43 — Parallel Test Metrics

Are global `SessionFactory` statistics stable for parallel integration tests?

**Answer:** Not necessarily; metrics can mix across threads.

### Exercise 44 — Regression Data Sizes

Should you test N=1 or N=100 to catch N+1?

**Hint:** Both, and compare `queryCount(N)`.

### Exercise 45 — Index

OrderLines are loaded by `order_id`. Which index to consider?

**Hint:** `order_line(order_id)`, verified with the query plan.

### Exercise 46 — DTO API Security

A DTO contains only `Customer.name`. Should you return the whole `Customer` entity since it was fetched?

**Hint:** No; that can leak email/PII/other fields.

### Exercise 47 — GraphQL

A GraphQL resolver loads Customer per Order causing N+1.

**Hint:** DataLoader / batch fetch by IDs, scoped by request/tenant.

### Exercise 48 — Export

Exporting 100,000 Orders using `findAll` on full entities.

**Hint:** Chunked DTO projections / keyset / cursor and appropriate output streaming.

### Exercise 49 — Domain Write

A service shipping an Order needs only status/version.

**Hint:** Do not fetch Lines/Products if domain invariants do not use them.

### Exercise 50 — Production Incident

SQL statements dropped from 100 to 1, yet p95 latency increased.

**Hint:** Check row multiplication, bytes, sorting, execution plan, and Java hydration cost.

---

## 56. Implementation Checklist

When building a JPA query for an endpoint/repository method, verify:

- [ ] Identified the use case: list / detail / search / export / write.
- [ ] Listed the exact fields and associations the response needs.
- [ ] Bounded page size / row count.
- [ ] Checked to-one `LAZY`/`EAGER` mappings affecting the query.
- [ ] Checked to-many collections and estimated children/parent.
- [ ] Verified whether mappers/serializers access lazy getters in loops.
- [ ] Evaluated to-one `JOIN FETCH` when managed entity queries fit.
- [ ] Evaluated DTO projection when only read-only scalars are needed.
- [ ] Verified bounded cardinality if detail needs Lines.
- [ ] Checked nested `Line.product` and its corresponding fetch plan.
- [ ] Checked risk of Cartesian multiplication when fetching multiple collections.
- [ ] Avoided combining collection fetch joins directly with pagination.
- [ ] Used two-step ID paging or an alternative when needing paged roots + Lines.
- [ ] Retained tenant/authorization predicates in step 2.
- [ ] Restored ID order since `IN` does not preserve order.
- [ ] Kept filters and avoided over-fetching in the count query.
- [ ] Added a deterministic tie-breaker to sorting.
- [ ] Considered keyset/cursor for deep pages.
- [ ] Verified `EntityGraph` matches the use case and depth.
- [ ] Distinguished `fetchgraph` from `loadgraph`.
- [ ] Clearly marked `@BatchSize`/`SUBSELECT` as Hibernate-specific if used.
- [ ] Checked batch size against dialect / `IN` parameter limits.
- [ ] Checked that filtering child collections does not create dangerous partial state.
- [ ] Checked aggregate/group queries to avoid per-row `COUNT`.
- [ ] Verified transaction scope and isolation fit multi-query plans.
- [ ] Checked whether caches or replicas affect benchmarks/consistency.
- [ ] Added SQL query-count tests with 20–100 roots.
- [ ] Asserted correctness, tenant scope, and ordering.
- [ ] Measured rows/bytes/latency/memory, not just SQL count.
- [ ] Verified database FK/order/filter indexes are appropriate.
- [ ] Monitored p95/p99, connection pool, and database tracing in production.
- [ ] Re-tested after adding fields or associations to response DTOs.
- [ ] Avoided serializing JPA entities directly to APIs.

## 57. Quick Reference Table

| Need | Approach |
|---|---|
| 1 + N customer `SELECT`s | To-one `JOIN FETCH` or DTO projection |
| To-one used only in list field | JPQL `select new DTO(..., c.name, ...)` |
| Need managed Order + Customer | `join fetch o.customer` |
| Need one Order + bounded Lines | Collection `join fetch o.lines` or `EntityGraph` |
| Need Lines + Product | Subgraph, fetch `Line.product`, or explicit query |
| Root page + collection | Page IDs then fetch associations for page IDs |
| Preserve page order | Reorder fetched roots by ordered IDs |
| Avoid collection pagination issue | Do not apply limit directly to collection fetch join |
| Deep cursor list | Keyset pagination with stable tie-breaker |
| Two to-many collections | Split queries/batch, avoid Cartesian product |
| Lazy to-ones in batches | Hibernate batch fetching or provider equivalent |
| Batch collections | `@BatchSize` / `default_batch_fetch_size` (Hibernate) |
| Fetch collections by owner group | `@Fetch(FetchMode.SUBSELECT)` (Hibernate) |
| Declarative per-use-case fetch | `EntityGraph` / `@NamedEntityGraph` |
| Spring repository fetch plan | Spring Data `@EntityGraph` |
| Query result only a few scalars | DTO/record projection |
| `COUNT` children for many roots | Group aggregate query |
| Filter parents by child condition | JPQL `EXISTS` |
| Measure SQL in Hibernate | `SessionFactory.getStatistics()` |
| Measure JDBC per request | Datasource proxy / tracing |
| Prevent N+1 regressions | Query budget tests at N=10, 50, 100 |
| Avoid serializer lazy loads | Map DTO inside transaction |
| Reduce export memory | Chunked projection / keyset |
| Preserve tenant isolation | Authorized predicates and scoped caches |
| Diagnose one giant slow query | Count joined rows, bytes, `EXPLAIN`, memory |
| Fetching vs. locking | Fetch plan does not replace transaction/lock rules |

## 58. Summary

Key points:

1. **N+1 is an access pattern**, usually starting from one root query and firing extra SQL for each entity/association accessed.
2. **Not all N+1s appear in repository code**: mappers, serializers, listeners, GraphQL resolvers, and exports can all trigger them.
3. **`LAZY` does not solve N+1 by itself**, and `EAGER` does not guarantee a single SQL `JOIN` and can cause over-fetch.
4. **To-one `JOIN FETCH`** is often effective when managed entities and related to-one data are needed in the same use case.
5. **DTO projection** is often suitable for lists/searches/reports needing only a few fields, avoiding full entity-graph hydration.
6. **Collection fetch join** fits a single aggregate with bounded cardinality, yet carries row multiplication.
7. **Do not rely on direct pagination over a to-many fetch join as a safe default**; use two-step ID paging or an equivalent strategy.
8. **Fetching multiple to-many collections simultaneously can cause Cartesian explosion**, even with `DISTINCT`.
9. **`EntityGraph` defines a fetch plan per use case**, yet does not promise a specific single SQL statement; measure on the real provider/database.
10. **Batch fetching / `SUBSELECT`** can reduce secondary queries when large joins do not fit, though they are typically provider-specific.
11. **`COUNT`/`GROUP`/`EXISTS` queries** avoid loading collections or querying per parent just to compute a condition/aggregate.
12. **L2 cache, OSIV, and `readOnly` transactions do not replace a sound read plan**; they have distinct responsibilities.
13. **Query count is not the sole metric**. Also examine SQL rows, network bytes, latency, memory, execution plans, and the DB connection pool.
14. **Fetch plans do not replace authorization or concurrency control**; tenant predicates, transaction isolation, and locking remain necessary.
15. **Regression tests must use sufficiently large and diverse datasets**, checking both SQL budgets and correctness/pagination/ordering.

**Conclusion:** Reducing N+1 in JPA is the process of **designing the right read path for each use case**, not enabling `EAGER` or `JOIN FETCH` on every entity. List pages should favor selected columns/DTOs; detail pages can use bounded graphs; paginated pages with collections need two-step or batching; exports should chunk and stream. When SQL is measured under realistic conditions, fetch plans are bounded, and transactions and authorization are preserved, applications can cut round-trips without turning N+1 into bigger problems of memory, pagination, or data consistency.
