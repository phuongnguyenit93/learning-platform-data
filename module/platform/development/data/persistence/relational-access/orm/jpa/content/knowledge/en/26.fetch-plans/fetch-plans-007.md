# Purposeful Association Loading with JOIN FETCH in JPA

In an application using Jakarta Persistence (JPA), an entity typically has relationships such as `@ManyToOne`, `@OneToOne`, `@OneToMany`, or `@ManyToMany`. Querying the root entity does not mean all of its relationships are loaded in the same SQL statement. When the program accesses an uninitialized association, the provider can send extra queries to the database. If this repeats inside a loop, the application can encounter **N+1 queries**: one query fetching the initial list plus many queries fetching each element's relationships.

**`JOIN FETCH`** in JPQL is a way to declare a **purposeful fetch plan per query**: in addition to the root entity, instruct JPA to load the specified association right inside that query.

Example:

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.status = :status
```

This statement returns `SalesOrder` entities while requesting to load the `o.customer` association. When a service needs to display each order's customer name, choosing an appropriate fetch plan can avoid a series of extra queries.

However, **`JOIN FETCH` is not an always-correct optimization trick**. It can increase transferred data volume, duplicate SQL rows with collections, break or slow down pagination, and cause issues when loading multiple collections simultaneously. Choosing `JOIN FETCH` should depend on **which relationships will actually be used**, entity counts, collection sizes, transaction boundaries, and measured results.

This lesson belongs to the **Fetch Plans** chapter of the *Data Persistence Relational Access ORM JPA* module. The content explains how to use `JOIN FETCH` for single-valued and collection relationships, distinguishes regular `JOIN`, `INNER JOIN FETCH`, and `LEFT JOIN FETCH`, analyzes N+1, `DISTINCT`, two-step pagination, portable JPQL limits, the Criteria API, `EntityGraph`, and how to test queries in practice.

---

## 1. What is a fetch plan?

A **fetch plan** is a decision about **which entity data and associations must be ready in a read operation**. For example, an API returning an order list page needs only:

- Order code.
- Total amount.
- Status.
- Customer name.

If the screen does not display individual order lines, there is no need to load every `OrderLine` of every order. Conversely, when opening an **order detail** page, the application may need both Customer and OrderLines.

Two use cases require two different fetch plans:

```text
Use case A: Order list
  SalesOrder
    ├── id
    ├── status
    ├── totalAmount
    └── customer.name       ← needed
        lines               ← not needed yet

Use case B: Order details
  SalesOrder
    ├── id
    ├── status
    ├── totalAmount
    ├── customer            ← needed
    └── lines               ← needed
         ├── productSku
         ├── quantity
         └── unitPrice
```

Using one "load everything" fetch plan for both use cases is usually inefficient.

### 1.1. Two levels of loading decisions

JPA has at least two places affecting the fetch plan:

1. **Mapping-level fetch strategy**: e.g., `@OneToMany(fetch = FetchType.LAZY)` or `@ManyToOne(fetch = FetchType.EAGER)`.
2. **Query-level fetch plan**: e.g., JPQL `JOIN FETCH` or `EntityGraph` to choose associations to load in a specific read operation.

`FetchType.EAGER` indicates an eager-loading obligation under the mapping contract, yet **does not guarantee the provider always uses an SQL JOIN**; the provider may load using additional SELECTs. `FetchType.LAZY` requests deferred loading, with feasibility depending on mapping/provider, especially for certain to-one relationships.

**`JOIN FETCH` is an explicit choice at the query level**, allowing the query author to directly express which associations the use case needs.

### 1.2. Fetch plan differs from SELECT result

The query:

```jpql
select o
from SalesOrder o
join fetch o.customer
```

still has **result type `SalesOrder`**. It **does not return an `Object[]` element containing Order and Customer**. `customer` is loaded to be used through Order's association.

This is an important difference from:

```jpql
select o, c
from SalesOrder o
join o.customer c
```

The latter selects two expressions: a typical result row contains `SalesOrder` and `Customer`, and the JOIN does not carry a fetch contract like `JOIN FETCH`.

## 2. Example model: Customer, SalesOrder, and OrderLine

Suppose a shop has three entities.

```text
          Customer                      SalesOrder
       +----------------+           +-----------------------+
       | id : Long      | 1       N | id : Long             |
       | name : String  |<----------| customer : Customer   |
       | email : String |           | status : OrderStatus  |
       | orders : List  |           | totalAmount : Decimal |
       +----------------+           | createdAt : Instant   |
                                    | lines : List          |
                                    +-----------+-----------+
                                                | 1
                                                |
                                                | N
                                    +-----------v-----------+
                                    | OrderLine             |
                                    | id : Long             |
                                    | lineNumber : int      |
                                    | productSku : String   |
                                    | quantity : int        |
                                    | unitPrice : Decimal   |
                                    +-----------------------+
```

### 2.1. Customer

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "crm_customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String name;

    @Column(name = "email_address", nullable = false)
    private String email;

    @OneToMany(
        mappedBy = "customer",
        fetch = FetchType.LAZY
    )
    private List<SalesOrder> orders = new ArrayList<>();

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

### 2.2. SalesOrder

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity(name = "SalesOrder")
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY
    )
    @OrderBy("lineNumber ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

Enum:

```java
package com.example.shop.persistence;

public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

### 2.3. OrderLine

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {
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
```

Relationships to understand:

| Relationship | Cardinality | Strategy declared in example |
|---|---|---|
| `SalesOrder.customer` | N:1, one customer per order | `LAZY` |
| `SalesOrder.lines` | 1:N, many lines per order | `LAZY` |
| `Customer.orders` | 1:N, many orders per customer | `LAZY` |
| `OrderLine.order` | N:1, one order per line | `LAZY` |

`@OrderBy("lineNumber ASC")` specifies collection ordering by the `lineNumber` attribute when loading the collection; it is **not the same** as `@OrderColumn` and does not turn a `List` into an indexed collection backed by a position-management column.

### 2.4. Sample data

Suppose:

**Customer**

| ID | Name |
|---:|---|
| 1 | An |
| 2 | Bình |

**SalesOrder**

| ID | Customer | Status | OrderLine count |
|---:|---|---|---:|
| 101 | An | PAID | 2 |
| 102 | An | NEW | 0 |
| 103 | Bình | PAID | 3 |

The dataset includes:

- A to-one association that always exists in the model.
- Collections with multiple elements.
- An empty collection (Order#102).
- Two orders pointing to the same Customer.
- Different statuses.

Such data highlights the difference between INNER/LEFT fetching and SQL row duplication.

## 3. How does the N+1 problem occur?

A query loading orders:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.tenantId = :tenantId
    order by o.id
    """,
    SalesOrder.class
)
.setParameter("tenantId", "shop-a")
.getResultList();
```

Afterward:

```java
for (SalesOrder order : orders) {
    System.out.println(
        order.getId() + " - " +
        order.getCustomer().getName()
    );
}
```

If `customer` is uninitialized and the provider needs a separate query for each Customer not yet in the persistence context, this can appear:

```text
SQL #1: SELECT ... FROM sales_order WHERE tenant_id = ?
SQL #2: SELECT ... FROM crm_customer WHERE id = ?
SQL #3: SELECT ... FROM crm_customer WHERE id = ?
SQL #4: SELECT ... FROM crm_customer WHERE id = ?
...
```

When N orders point to N distinct Customers without caching/batching, total SELECTs approach **1 + N**.

That is N+1.

### 3.1. Not always strictly equal to 1 + N

Actual SQL counts depend on:

- How many **distinct** Customers are there?
- Which Customers are already in the first-level persistence context?
- Is the second-level cache enabled/hit?
- Does the provider have batch fetching?
- EAGER/LAZY mappings and bytecode enhancement.
- Whether other queries already loaded the association earlier.

Therefore **N+1 is a query-risk pattern**, not a formula asserting an exact count every time.

### 3.2. N+1 with collections

```java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o",
    SalesOrder.class
).getResultList();

for (SalesOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If each `lines` is an uninitialized lazy collection, the provider can send an extra SELECT per Order. N+1 happens not only on `@ManyToOne`; `@OneToMany` relationships are often heavier because each child query returns multiple rows.

### 3.3. The goal is not "reduce every query to one SQL statement"

One SQL statement with too many JOINs can return hundreds of thousands of rows and many duplicated columns. Sometimes **two or three SQL statements with a sensible fetch plan** outperform one massive SQL statement.

The practical goal is **reducing total data-reading and entity-management cost** for the use case, not minimizing statement count at all costs.

## 4. What is JOIN FETCH?

Common JPQL syntax:

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.status = :status
```

`JOIN FETCH` requests fetching the `customer` association along with the returned Orders. This is a **fetch join**: it behaves like a JOIN for source data while also controlling how the association is loaded.

In SQL, the provider may generate a conceptual query such as:

```sql
SELECT
    o.id,
    o.tenant_id,
    o.order_status,
    o.total_amount,
    o.created_at,
    o.customer_id,
    c.id,
    c.display_name,
    c.email_address
FROM sales_order o
JOIN crm_customer c
  ON c.id = o.customer_id
WHERE o.order_status = ?;
```

This is **illustrative SQL**, not exact SQL every provider must emit column-for-column or alias-for-alias. JPQL `JOIN FETCH` is a fetch-semantics requirement; exact SQL depends on mapping, provider, and dialect.

### 4.1. Return value is still the root entity

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    join fetch o.customer
    where o.status = :status
    """,
    SalesOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

Each element of the List is **`SalesOrder`**, not `Object[]`. The association is accessed via:

```java
for (SalesOrder order : orders) {
    String customerName = order.getCustomer().getName();
}
```

When the query and fetch plan execute properly, the `Customer` needed by the loop is already loaded, so this loop no longer triggers a separate query per Customer just to read the name in that use case.

### 4.2. JOIN FETCH does not permanently alter metadata

Using:

```jpql
join fetch o.customer
```

in query A **does not change** the entity's annotation to `FetchType.EAGER` for all other queries. Query B without a fetch join still runs under its own fetch plan, mapping, and provider.

That is a major benefit: **loading per operation's needs** instead of turning EAGER on across the entire application's mappings.

## 5. How do regular JOIN and JOIN FETCH differ?

Compare:

**Regular JOIN for filtering:**

```jpql
select o
from SalesOrder o
join o.customer c
where c.email = :email
```

**JOIN FETCH for loading the association:**

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.status = :status
```

| Characteristic | `JOIN` | `JOIN FETCH` |
|---|---|---|
| Primary purpose | Link data to filter/select/sort | Request loading the association with the owner entity |
| Has an alias variable for the relation? | Yes, e.g., `c` | **No alias declared in portable JPQL** |
| Can reference fields of the alias? | Yes: `c.email` | Not via a standard fetch-join alias |
| Automatically guarantees association is loaded? | No | Fetches the specified association |
| Can change the set of roots? | Yes, depending on INNER/LEFT and WHERE | Yes, similar cardinality impact |
| Used in SELECT count/DTO? | Yes, when query is valid | Do not use fetch join if the owner is not returned |
| Can duplicate rows from collections? | Yes | Yes, and also hydrates the collection |

Regular JOIN example:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    join o.customer c
    where c.name = :name
    """,
    SalesOrder.class
)
.setParameter("name", "An")
.getResultList();
```

The query uses Customer in `WHERE` yet **does not request fetching Customer**. If the service later accesses `order.getCustomer().getName()`, the association may still need extra loading.

### 5.1. The same query can need both filtering and fetching

For a single-valued association, you can write a query using a path in the predicate and fetch-joining the association:

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.customer.email = :email
```

This expresses "get Orders of the Customer with this email and load Customer" without attaching an alias to the fetch join.

Providers may emit optimized SQL or an extra join depending on how they handle implicit paths, so still observe actual SQL when the query sits on a hot path.

If an alias is needed for complex conditions, a separate `JOIN` with an alias plus a `JOIN FETCH` can express the semantics, though it risks redundant joins; consider DTOs/EntityGraphs or alternative query designs.

## 6. INNER JOIN FETCH: keeping only roots with matching associations

Syntax:

```jpql
select o
from SalesOrder o
join fetch o.customer
```

`JOIN FETCH` without specifying join kind normally means **INNER JOIN FETCH**.

Written explicitly:

```jpql
select o
from SalesOrder o
inner join fetch o.customer
```

With `SalesOrder.customer` declared `optional = false` and valid data, every Order has a Customer. INNER FETCH fits when business logic definitely wants only Orders with a matching relation.

If the relation **can be NULL**, INNER FETCH drops roots that have no match.

For example, in an optional `Ticket.assignee` model:

```jpql
select t
from Ticket t
join fetch t.assignee
```

If Ticket#50 is unassigned, it does not appear in this query's results. That is a consequence of INNER JOIN, **not a JPA bug**.

### 6.1. When to choose INNER FETCH?

- The association is mandatory by schema and business rules.
- Only roots that truly have the relation are wanted.
- You want to exclude childless roots in a collection fetch (if intended).
- Evidence shows INNER yields a better query plan and satisfies semantics.

Do not use INNER FETCH merely because it is shorter to type than LEFT. With optional associations or empty collections, it can silently drop data the API needs to return.

## 7. LEFT JOIN FETCH: keeping roots even when the association is empty/missing

Syntax:

```jpql
select o
from SalesOrder o
left join fetch o.lines
```

`LEFT JOIN FETCH` retains SalesOrder even when `o.lines` is empty. With our sample data, Order#102 remains in the result, and its `lines` collection is loaded as empty.

Compare:

```jpql
-- Only Orders with at least one Line:
select distinct o
from SalesOrder o
join fetch o.lines
```

```jpql
-- All Orders, including those with zero Lines:
select distinct o
from SalesOrder o
left join fetch o.lines
```

### 7.1. Different root counts

Per the fixture:

| SalesOrder | Line count | INNER JOIN FETCH | LEFT JOIN FETCH |
|---:|---:|---|---|
| 101 | 2 | Yes | Yes |
| 102 | 0 | No | Yes |
| 103 | 3 | Yes | Yes |

After accounting for distinct entity roots:

- INNER: **2 SalesOrders** (101, 103).
- LEFT: **3 SalesOrders** (101, 102, 103).

### 7.2. LEFT does not guarantee every root survives WHERE

If WHERE has a condition on children:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.lines is not empty
```

roots with empty collections are still excluded by the predicate. With conditions on a child JOIN alias, filtering children can also turn a LEFT JOIN effectively into an INNER join. The section on **filtering collections while fetching** explains why queries producing partially loaded collections must be avoided.

### 7.3. LEFT OUTER JOIN FETCH

JPQL allows writing:

```jpql
select o
from SalesOrder o
left outer join fetch o.lines
```

The word `OUTER` states the join type explicitly without changing semantics compared to `LEFT JOIN FETCH`.

## 8. Purposeful loading of @ManyToOne relationships

Using `JOIN FETCH` for to-one is usually the simplest and most effective case.

```java
public List<SalesOrder> findPaidOrdersWithCustomer(
        EntityManager em,
        String authorizedTenantId
) {
    return em.createQuery(
        """
        select o
        from SalesOrder o
        join fetch o.customer
        where o.tenantId = :tenant
          and o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        SalesOrder.class
    )
    .setParameter("tenant", authorizedTenantId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
}
```

After the query, the service can process:

```java
for (SalesOrder order : orders) {
    String name = order.getCustomer().getName();

    // Use order ID, status, total, and name for response.
}
```

### 8.1. Why does to-one usually carry low risk of duplicating roots?

With `@ManyToOne`, each Order references at most one Customer, so JOINing Customer does not turn one Order into multiple rows because of **this relationship itself**. Of course, if the query also JOINs collections, row multiplication can still occur.

With `@OneToOne`, it is similar: joining a relation with at most one target object normally does not duplicate the parent on its own.

### 8.2. Should you use INNER or LEFT for to-one?

- `@ManyToOne(optional = false)` with valid FK: INNER usually matches semantics.
- Optional relationship: LEFT if you want to keep parents with NULL associations.
- Want only parents having the association: intentional INNER.
- Want data regardless of whether the association exists: LEFT.

For example, an order with an optional `coupon` (assuming the entity adds a `coupon` attribute):

```jpql
select o
from SalesOrder o
left join fetch o.coupon
where o.tenantId = :tenant
```

Do not use regular JOIN if the use case needs `coupon` loaded, and do not use INNER when the API must also return orders without coupons.

### 8.3. Multiple distinct to-one relationships in the same query

If an entity has multiple to-one associations to display:

```jpql
select o
from SalesOrder o
join fetch o.customer
left join fetch o.shippingAddressEntity
left join fetch o.paymentMethod
where o.tenantId = :tenant
```

This is a conceptual example **applicable only if those attributes actually exist in the entity model**. Fetching multiple to-one relations usually creates far less row multiplication than fetching multiple to-many collections, though it still increases ResultSet width, JOIN cost, and hydrated data.

Fetch only associations actually used.

## 9. Loading @OneToMany with JOIN FETCH

An order detail query needing OrderLines:

```java
SalesOrder order = em.createQuery(
    """
    select distinct o
    from SalesOrder o
    left join fetch o.lines
    where o.id = :orderId
      and o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("orderId", orderId)
.setParameter("tenant", authorizedTenantId)
.getSingleResult();
```

For Order#101 with two OrderLines, the SQL join typically produces **two physical rows** carrying Order#101's data, each paired with a different OrderLine.

JPA uses mapping and identity to build one managed SalesOrder and its corresponding OrderLine collection. `DISTINCT` in JPQL expresses the requirement to **return non-duplicate root entities**.

### 9.1. Illustrative SQL

```sql
SELECT
    o.id AS order_id,
    o.order_status,
    o.total_amount,
    l.id AS line_id,
    l.product_sku,
    l.quantity,
    l.unit_price
FROM sales_order o
LEFT JOIN order_line l
  ON l.order_id = o.id
WHERE o.id = ?;
```

Hypothetical ResultSet:

```text
order_id | status | line_id | product_sku
---------+--------+---------+------------
101      | PAID   | 7001    | BOOK-01
101      | PAID   | 7002    | PEN-02
```

From **two SQL rows**, the provider hydrates one Order entity holding two Line entities in its collection. Exact column/alias mechanics of SQL generated by a provider from JPQL do not necessarily match this illustrative snippet.

### 9.2. Right data, yet potentially expensive

An Order with 1,000 lines causes a collection fetch join to return roughly 1,000 SQL rows for that Order alone (when joining only this collection). Order columns repeat on every row, increasing:

- Network bytes.
- ResultSet processing time.
- Memory holding OrderLine instances.
- Deduplication overhead.
- Lock/transaction duration if the query is heavy.
- API latency if the UI needs only the first 10 lines.

**JOIN FETCH can cut round-trips while enlarging ResultSet size.** Choose based on actual data volume.

## 10. DISTINCT and duplicate roots when fetching collections

Example:

```jpql
select o
from SalesOrder o
left join fetch o.lines
```

If Order#101 has two lines and Order#103 has three lines, joined SQL rows contain the same root Order multiple times.

Depending on version/provider, the result list of a collection fetch query may contain duplicate references to the same root, or the provider may have an automatic deduplication mechanism.

To express **non-repeating root entity semantics** clearly in portable JPQL, usually write:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
```

### 10.1. DISTINCT does not drop valid OrderLine rows

JPQL `DISTINCT` targets eliminating **duplicate root results** per the SELECT expression. The provider still needs the corresponding SQL rows to hydrate the complete collection. Do not think DISTINCT magically drops valid OrderLine rows while still building the full collection.

Details of how providers push DISTINCT to SQL vs. deduplicate in Java can vary. Certain modern Hibernate versions deduplicate roots in fetch-join results automatically, yet **do not treat that implementation detail as a rule imposed on every JPA provider/version**.

### 10.2. DISTINCT does not eliminate multi-collection row products

If a query joins two collections of 10 and 5 elements respectively, SQL can produce up to **10 × 5 = 50** rows for one root. `DISTINCT` can keep the root List deduplicated, yet does not eliminate the DB/network cost of those 50 combinations.

### 10.3. Do not deduce SQL row counts from `result.size()`

`List<SalesOrder>.size()` after DISTINCT reflects the number of returned roots, **not the number of SQL rows transferred** and not the total entity instances of all types hydrated.

To assess cost, inspect SQL/row counts/execution plans or appropriate metrics, not just `orders.size()`.

## 11. ResultSet size: how to estimate risk

Suppose loading 100 SalesOrders:

- Each Order averages 8 OrderLines.
- The query fetches only `o.lines`.
- Each Order holds many columns of substantial total width.

Joined rows will be around **800** if every Order has 8 lines. SalesOrder columns repeat 8 times per Order. This may be acceptable or too large depending on size and use case.

Compare two plans:

**Plan A — single collection JOIN FETCH:**

```text
1 SQL
~800 joined rows
Order columns repeated many times
Hydrate 100 Orders + 800 Lines
```

**Plan B — two batched queries:**

```text
SQL #1: 100 Order rows
SQL #2: 800 OrderLine rows with order_id IN (...)
Order columns not repeated on every Line row
Additional assembly/association handling
```

Two SQL statements are not necessarily slower than one. The decision depends on:

- RTT to the database.
- Row width.
- Average and maximum child counts.
- Heap memory and persistence context.
- Database filtering/sorting.
- Indexes and execution plans.
- Provider batch-fetch capabilities.

That is why **fetch planning** matters more than slogans like "the fewer SQL statements, the better."

## 12. Loading multiple collections at once: Cartesian explosion

Suppose SalesOrder has:

- `lines` with 10 elements.
- `comments` with 5 elements.

Hypothetical query:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
left join fetch o.comments
where o.id = :id
```

If both associations exist on the entity, two LEFT JOINed collections can generate **10 × 5 = 50** SQL rows for a single Order.

Even though the two collections end up with exactly 10 and 5 elements, the provider must read many row combinations, deduplicate, and assemble the object graph.

### 12.1. Not just a Java duplicate issue

`DISTINCT` does not remove the cost:

```text
SalesOrder
   |
   +-- 10 OrderLines
   |
   +-- 5 Comments

JOIN both collections
   |
   v
50 combined joined rows
   |
   v
Hydrate collections + deduplicate
```

When counts are 1,000 lines and 200 comments, the product becomes huge. This is an **architectural cost**, not merely a result-list formatting issue.

### 12.2. Hibernate MultipleBagFetchException

In certain situations, Hibernate disallows concurrently fetching multiple **bag-valued associations** and can throw `MultipleBagFetchException`.

This is **Hibernate behavior/exception**, not a general exception required across all JPA providers. It stems from bag collection semantics and the ability to reconstruct collections accurately from joined rows.

Do not mechanically fix it by changing `List` to `Set` just to make the exception vanish; that can alter domain semantics and **does not solve the Cartesian product cost**.

### 12.3. Better alternatives

- Fetch the single most important collection with JOIN FETCH.
- Load the other collection via a separate query.
- Use batch fetching or `@Fetch(FetchMode.SUBSELECT)` if supported by the provider and measured.
- Use DTOs with tailored queries for the screen instead of always constructing the entire entity graph.
- Re-evaluate whether the UI truly needs all collections at the same time.

If an API wants to display the **total comment count**, there is no need to fetch all Comment entities; SELECT an aggregate `COUNT` into a DTO.

## 13. Pagination and collection JOIN FETCH: a critical trap

A list API returning 20 orders per page:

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
.setParameter("tenant", authorizedTenantId)
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
```

This query **is high risk**.

### 13.1. Why?

The SQL JOIN generates multiple rows per Order. If the database applies `LIMIT 20` directly to the joined rows:

- One Order with 30 lines could consume most of the page.
- An Order's collection might be fetched only partially.
- The number of distinct Orders on the page could be fewer than 20.

A JPA provider must not treat a partially loaded collection as a valid complete fetch result as intended. Some providers may **paginate in memory** after reading many rows, log a warning, or reject it depending on configuration.

**Do not assume `setMaxResults(20)` + collection JOIN FETCH means 20 root entities with full graphs are efficiently limited at the database.**

### 13.2. Practical consequences

- Queries pull massive data into the app.
- Performance degrades rapidly as OrderLine counts grow.
- Pagination yields unexpected results or gets blocked.
- Sorting/pagination becomes unpredictable when JOINing multiple collections.
- Framework count queries can fail if `FETCH` is accidentally carried over.

### 13.3. Common solution: two steps

**Step 1:** Fetch a page of **root entity IDs** using stable filters and sorting, without fetching collections.

**Step 2:** Fetch those selected root entities and their collection with JOIN FETCH, strictly for the page's ID set.

Details follow in the next section.

## 14. Two-step pagination: IDs first, fetch afterward

A complete example:

```java
public List<SalesOrder> findOrderPageWithLines(
        EntityManager em,
        String authorizedTenantId,
        OrderStatus status,
        int offset,
        int pageSize
) {
    int safeOffset = Math.max(offset, 0);
    int safeSize = Math.min(Math.max(pageSize, 1), 100);

    // Step 1: Paginate root IDs without fetching collections.
    List<Long> ids = em.createQuery(
        """
        select o.id
        from SalesOrder o
        where o.tenantId = :tenant
          and o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setParameter("tenant", authorizedTenantId)
    .setParameter("status", status)
    .setFirstResult(safeOffset)
    .setMaxResults(safeSize)
    .getResultList();

    if (ids.isEmpty()) {
        return List.of();
    }

    // Step 2: Fetch full collection for roots on the page.
    List<SalesOrder> fetched = em.createQuery(
        """
        select distinct o
        from SalesOrder o
        left join fetch o.lines
        where o.id in :ids
          and o.tenantId = :tenant
          and o.status = :status
        """,
        SalesOrder.class
    )
    .setParameter("ids", ids)
    .setParameter("tenant", authorizedTenantId)
    .setParameter("status", status)
    .getResultList();

    // IN (...) does not guarantee the same order as the ids List.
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

Java imports beyond JPA:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;
```

This pattern paginates by **root entity**, not by joined SQL rows.

### 14.1. Why can step 2 return a different order?

`WHERE o.id IN :ids` only restricts the set of Orders; it does not promise ordering matching the input ID list. Even if `ids` is `[103, 101, 102]`, the database may return `[101, 102, 103]`.

Using a `Map` and re-sorting by `ids` preserves the exact page order determined in step 1.

### 14.2. Handling state changes between the two steps

If an Order changes status or is deleted after step 1 but before step 2, `fetched` may have fewer elements. The pattern above filters by both tenant and status in step 2, protecting scope yet potentially returning an incomplete page.

If a **consistent snapshot** across both queries is required, specify suitable transaction isolation/locking. Do not assume two consecutive queries see the exact same snapshot by default across every database.

### 14.3. Adding Customer if the use case needs it

You can combine fetching one to-one and one collection:

```jpql
select distinct o
from SalesOrder o
join fetch o.customer
left join fetch o.lines
where o.id in :ids
  and o.tenantId = :tenant
```

This still multiplies rows by `lines`, yet only for the page's root IDs. Test on data with large collections because a small `pageSize` does not guarantee small joined rows if each Order has huge numbers of Lines.

### 14.4. Besides the page query, you also need a total count query

A `Page<SalesOrder>` API usually needs the total count of matching Orders:

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
  and o.status = :status
```

The count query **must not contain JOIN FETCH**. Putting `JOIN FETCH` into a count query is a common error because the owner entity is not selected.

## 15. COUNT queries must not use JOIN FETCH

Incorrect intent:

```jpql
select count(o)
from SalesOrder o
left join fetch o.lines
```

`COUNT(o)` returns a scalar `Long`, not the `SalesOrder` owner of the fetched association. Under portable JPQL, fetch joins cannot be used when **the owner entity does not appear in the result**.

Correct:

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
```

If the query has child conditions:

```jpql
select count(distinct o)
from SalesOrder o
join o.lines l
where l.productSku = :sku
  and o.tenantId = :tenant
```

or using EXISTS:

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.productSku = :sku
  )
```

`EXISTS` avoids duplicating the root in the COUNT input when an Order has multiple lines with the same SKU.

### 15.1. Do not compute page counts from joined row counts

`COUNT(o)` after `JOIN o.lines l` can count each Order multiple times if it has multiple lines. To count unique Orders, use `COUNT(DISTINCT o)` or `EXISTS` per semantics.

### 15.2. With Spring Data Pageable

Spring Data JPA can automatically derive a count query from a repository `@Query`. If the main query contains `JOIN FETCH`, auto-generating the count query may be inappropriate or fail.

You can declare a separate `countQuery`:

```java
@Query(
    value = """
        select o
        from SalesOrder o
        join fetch o.customer
        where o.tenantId = :tenant
        order by o.id
        """,
    countQuery = """
        select count(o)
        from SalesOrder o
        where o.tenantId = :tenant
        """
)
Page<SalesOrder> findOrdersWithCustomer(
    @Param("tenant") String tenant,
    Pageable pageable
);
```

This pattern uses a **to-one fetch** (`customer`), not a collection fetch; it combines cleanly with pagination. `@Query`, `Page`, and `Pageable` belong to Spring Data, not the standard Jakarta Persistence API.

**Do not blindly apply this pageable repository pattern to a collection JOIN FETCH** without solving the joined-rows/pagination issues analyzed earlier.

## 16. The owner must be selected: a key JPQL fetch-join limit

In portable JPQL, the fetched association must belong to an entity present in the SELECT result.

Valid example:

```jpql
select o
from SalesOrder o
join fetch o.customer
```

Invalid/unsuitable example:

```jpql
select o.id
from SalesOrder o
join fetch o.customer
```

In the latter example, SELECT returns only the `Long` ID, **not the Order owner entity**. There is no Order instance in the result to hold the fetched association meaningfully.

Similarly, avoid:

```jpql
select new com.example.shop.dto.OrderRow(
    o.id, o.totalAmount
)
from SalesOrder o
join fetch o.lines
```

because SELECT returns a DTO, not the `SalesOrder` owner.

### 16.1. For DTOs, use regular JOIN, not JOIN FETCH

If the DTO needs Customer name:

```java
public record OrderRow(
    Long id,
    String customerName,
    BigDecimal totalAmount
) { }
```

JPQL:

```jpql
select new com.example.shop.dto.OrderRow(
    o.id,
    c.name,
    o.totalAmount
)
from SalesOrder o
join o.customer c
where o.tenantId = :tenant
```

DTO projections select the exact fields needed without requiring JPA to hydrate the Customer association into a managed Order. This is often an ideal fit for read-only list tables.

### 16.2. Do not use fetch join to turn an entity into a tuple

`JOIN FETCH` is not meant to return `[Order, Customer]` rows. If you need a tuple/DTO containing two objects or fields, write a normal SELECT and regular JOIN with the corresponding return type.

## 17. Fetch joins have no alias in standard JPQL

Regular JOINs have aliases:

```jpql
select o
from SalesOrder o
join o.lines l
where l.productSku = :sku
```

Yet with portable fetch joins:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
```

**Do not assign an identification variable to the fetched association** under standard JPQL grammar. Some providers (such as Hibernate in certain contexts/versions) allow variants like:

```jpql
-- Provider extension; do not treat as portable JPQL.
select distinct o
from SalesOrder o
left join fetch o.lines l
where l.productSku = :sku
```

Even when the parser permits an alias, this query still has the **filtering a fetched collection** problem explained next.

### 17.1. Why does restricting aliases make sense?

A fetch join's purpose is **loading the association**, not creating an arbitrarily addressable data source to filter down to a subset and attach that subset to a managed collection. Using an alias in `WHERE` can make the collection look fully loaded when in fact only children matching the filter were fetched.

### 17.2. Do not use ON with fetch joins in portable JPQL

Example:

```jpql
-- Do not treat this as portable JPQL:
select distinct o
from SalesOrder o
left join fetch o.lines l on l.productSku = :sku
```

Standard fetch joins do not declare identification variables or arbitrary join conditions like regular JOINs. Some providers offer extension syntax, which easily leads to **partial collections** or behavior unguaranteed by JPA.

If you only need to load children matching a predicate, use a separate projection/association query instead of trying to "filter-fetch" with non-standard syntax.

## 18. Do not unwittingly fetch a partial collection with WHERE

Suppose Order#101 has two lines:

```text
Order#101
  ├── BOOK-01
  └── PEN-02
```

Business logic wants to **find Orders containing at least one line with SKU BOOK-01**, and still display **all lines** of each Order.

A dangerous query (relying on a fetch-join alias extension):

```jpql
select distinct o
from SalesOrder o
join fetch o.lines l
where l.productSku = :sku
```

If the provider accepts it, the ResultSet may contain only BOOK-01. Then `o.lines` risks being treated as an initialized collection that is **missing PEN-02**.

Consequences can be severe:

- UI displays missing order lines.
- Totals of quantities/amounts computed from the collection are wrong.
- Business code assumes the collection is complete.
- The persistence context holds collection state that does not reflect the full association.
- Subsequent mutations to the collection can cause unintended side effects depending on mapping/provider.

**Do not use a fetched association as a filtered collection** when the goal is managing the full entity graph.

### 18.1. Solution: EXISTS filters the root, FETCH loads the full collection

Portable JPQL:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.tenantId = :tenant
  and exists (
      select l.id
      from OrderLine l
      where l.order = o
        and l.productSku = :sku
  )
```

Meaning:

1. The `EXISTS` subquery decides **which Orders qualify**.
2. `LEFT JOIN FETCH o.lines` loads the **complete OrderLine association** for each selected Order.
3. No `productSku` filter is applied directly to the fetched rows.

If an Order has three lines where two share SKU BOOK-01, `EXISTS` still only checks whether the Order matches, without multiplying roots by matching lines inside the subquery.

### 18.2. If only the lines matching the SKU are needed

When the use case genuinely needs the **list of matching OrderLines**, query `OrderLine` directly:

```jpql
select l
from OrderLine l
join fetch l.order
where l.productSku = :sku
```

Or use a DTO projection from `OrderLine` with the fields to display.

Do not force a managed `SalesOrder.lines` collection to become a "fully fetched" subset just to serve a search screen.

### 18.3. If you only need to know whether that SKU exists

No collection fetch is needed at all:

```jpql
select o
from SalesOrder o
where exists (
    select l.id
    from OrderLine l
    where l.order = o
      and l.productSku = :sku
)
```

If the use case never reads `lines`, fetching all lines only adds cost.

## 19. N+1 and when lazy associations are accessed

Service example:

```java
@Transactional(readOnly = true)
public List<OrderDetailDto> getOrderDetails(String tenantId) {
    List<SalesOrder> orders = em.createQuery(
        """
        select distinct o
        from SalesOrder o
        join fetch o.customer
        left join fetch o.lines
        where o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("tenant", tenantId)
    .getResultList();

    return orders.stream()
        .map(OrderDetailDto::fromEntity)
        .toList();
}
```

Here `@Transactional(readOnly = true)` is a Spring annotation; it keeps an appropriate transaction/persistence context for the read use case and DTO mapping inside the service. Class `OrderDetailDto` is a project-defined DTO.

### 19.1. Why is converting to a DTO inside the service usually beneficial?

If the service returns entities directly to a REST controller and the JSON serializer automatically traverses associations:

- The serializer may access lazy collections outside the transaction.
- You may hit `LazyInitializationException` in Hibernate or detached association access errors depending on provider.
- If the session stays open, the serializer can accidentally trigger N+1.
- Deep entity graphs can cause recursive/cyclic serialization.
- There is no control over which fields leak outside the API.

Converting to a DTO containing allowed fields, constructed inside the transaction, clarifies what data must be fetched and enforces the serialization boundary.

### 19.2. JOIN FETCH is not a reason to keep sessions open across requests

Some applications use Open Session in View (OSIV) to lazy-load in the view layer. OSIV can hide N+1 because extra queries fire when the serializer/view renderer touches associations.

Design **per-use-case fetch plans in the service/repository** instead of relying on OSIV to "load whatever gets touched." If a project uses OSIV, measure queries during view serialization too.

### 19.3. Loading associations before detaching

Once the EntityManager closes, a detached entity cannot be expected to lazy-load uninitialized associations. `JOIN FETCH` ensures associations **requested to be fetched and actually loaded** have data available for appropriate reads, yet does not guarantee deeper relationships are loaded.

For example, fetching `o.customer` does not automatically make `o.customer.orders` ready.

## 20. Persistence context and identity map with JOIN FETCH

`JOIN FETCH` still operates inside JPA's entity management system.

Example:

```java
SalesOrder first = em.find(SalesOrder.class, orderId);

SalesOrder second = em.createQuery(
    """
    select o
    from SalesOrder o
    join fetch o.customer
    where o.id = :id
    """,
    SalesOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
```

If the same EntityManager/persistence context manages the same persistent identity, `first` and `second` normally reference the **exact same managed `SalesOrder` instance**. `JOIN FETCH` does not create an independent detached snapshot just because the query has a JOIN.

### 20.1. JOIN FETCH does not automatically refresh already-loaded state

If `SalesOrder`/`Customer` is already managed in the context with older state, a new query does not by default overwrite already-loaded attributes like `EntityManager.refresh` does.

When strictly fresh data per transaction semantics is required:

- Check isolation level.
- Check whether pending local changes exist.
- Consider `refresh` if you truly want to overwrite state with database data.
- Or use a fresh context/transaction when appropriate.
- Do not call `clear` casually when unflushed changes exist.

**Fetch plans and data freshness are two separate concerns.**

### 20.2. Fetch joins do not make entities automatically read-only

An entity loaded by a JPQL fetch join remains a managed entity in the persistence context. If persistent attributes are modified in a write transaction, JPA can dirty-check and flush as usual.

If the use case is display-only, DTO projections or clear read-only/transaction policies help limit side effects.

### 20.3. First-level and second-level caches

A `JOIN FETCH` query typically involves SQL to load associations, yet exact query counts can be influenced by caching, provider, and context. Do not deduce that having `JOIN FETCH` guarantees **strictly one SQL statement** in all cases, especially when the graph has other EAGER relations or the provider runs extra queries.

Observe actual SQL against live data/systems.

## 21. FetchType.LAZY/EAGER and JOIN FETCH: not opposing concepts

A common misconception:

> Once `fetch = FetchType.LAZY` is set, you cannot use JOIN FETCH.

**False.** A LAZY mapping is the default strategy for the association; a `JOIN FETCH` query declares that **in this specific use case**, loading the association is needed.

For example:

```java
@OneToMany(fetch = FetchType.LAZY, mappedBy = "order")
private List<OrderLine> lines;
```

and:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.id = :id
```

form a sound combination.

### 21.1. Why not enable EAGER everywhere?

If configured as:

```java
@OneToMany(fetch = FetchType.EAGER, mappedBy = "order")
private List<OrderLine> lines;
```

every operation loading SalesOrder may have to ensure `lines` are loaded per eager semantics, even when the use case needs only ID/status. The provider may use JOINs or additional SELECTs.

Potential consequences:

- Over-fetching unused data.
- More SQL statements or wider rows.
- N+1 on eager to-one/to-many handled by the provider via secondary selects in certain queries.
- Hard to optimize queries per screen.
- Complex pagination/filtering.

Putting LAZY on appropriate associations and using query-specific fetch plans generally gives much better control.

### 21.2. Default EAGER on to-one

JPA defaults `@ManyToOne` and `@OneToOne` to `FetchType.EAGER` when omitted. Thus, to design to-one relationships to load on demand, consider explicitly configuring LAZY if the model and provider support your needs.

`FetchType.LAZY` may only be a hint in some contexts/providers, especially with certain `@OneToOne` structures. Precise laziness on every to-one cannot be guaranteed by annotations alone across every stack; verify empirically.

## 22. EntityGraph as an alternative for query-specific fetch plans

JPA provides **`EntityGraph`** to declare associations needing loading without necessarily writing `JOIN FETCH` inside JPQL.

Dynamic graph example:

```java
EntityGraph<SalesOrder> graph =
    em.createEntityGraph(SalesOrder.class);

graph.addAttributeNodes("customer", "lines");

List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.tenantId = :tenant
    """,
    SalesOrder.class
)
.setParameter("tenant", authorizedTenantId)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

`EntityGraph` lets you separate part of the **fetch shape** from the JPQL predicate.

### 22.1. EntityGraph does not equal SQL JOIN

**Important:** `EntityGraph` is a directive on which attributes need loading; the provider can use:

- SQL joins.
- Secondary selects.
- Batch fetching.
- Other proprietary strategies satisfying fetch semantics.

Do not state that "`@EntityGraph` is always equivalent to an SQL `JOIN FETCH`."

### 22.2. When is EntityGraph useful?

- One JPQL query has multiple fetch-plan variants.
- A service needs to fetch associations per use case without rewriting JPQL syntax.
- You need reusable graphs declared as named entity graphs.
- Repository frameworks provide convenient EntityGraph support.
- You want to fetch structured subgraphs cleanly.

### 22.3. Named entity graph

Can be declared on the entity:

```java
@NamedEntityGraph(
    name = "SalesOrder.withCustomer",
    attributeNodes = {
        @NamedAttributeNode("customer")
    }
)
@Entity(name = "SalesOrder")
public class SalesOrder {
    // ...
}
```

Then:

```java
EntityGraph<?> graph =
    em.getEntityGraph("SalesOrder.withCustomer");

List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.status = :status
    """,
    SalesOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

The annotation snippet illustrates **adding to the existing `SalesOrder` entity**, not creating a second identically named class in real source code.

### 22.4. fetchgraph and loadgraph

JPA has two common hints:

- `jakarta.persistence.fetchgraph`.
- `jakarta.persistence.loadgraph`.

They affect how the provider interprets the graph and unspecified attributes per Jakarta Persistence and provider semantics. However, **do not assume a small graph eliminates every other query**: EAGER mappings, provider behavior, entity inheritance, and subsequent association accesses still need observation.

### 22.5. EntityGraph does not solve collection pagination on its own

If a graph requests fetching a collection on a pageable query, the provider can still hit row multiplication and pagination issues. Do not use `EntityGraph` to "work around" collection `JOIN FETCH` pagination problems without measuring on the target provider/dialect.

## 23. Criteria API: Root.fetch instead of JPQL JOIN FETCH

The Criteria API also has fetch joins:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<SalesOrder> cq =
    cb.createQuery(SalesOrder.class);

Root<SalesOrder> order = cq.from(SalesOrder.class);

order.fetch("customer", JoinType.INNER);

cq.select(order)
  .where(
      cb.equal(
          order.get("status"),
          OrderStatus.PAID
      )
  );

List<SalesOrder> orders =
    em.createQuery(cq).getResultList();
```

Imports:

```java
import jakarta.persistence.criteria.*;
```

### 23.1. Fetch and Join have different roles

In Criteria:

```java
Join<SalesOrder, Customer> join =
    order.join("customer", JoinType.INNER);
```

and:

```java
Fetch<SalesOrder, Customer> fetch =
    order.fetch("customer", JoinType.INNER);
```

do not return the same interface type:

- `Join` is used to navigate/place predicates or control query JOINs.
- `Fetch` describes association fetching.
- `Fetch` does not have a `get(...)` contract like `Path`/`Join`.

**Do not cast `Fetch` to `Join`** just to filter related attributes; casting can be a non-portable provider extension.

### 23.2. Fetching collections with Criteria

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<SalesOrder> cq =
    cb.createQuery(SalesOrder.class);

Root<SalesOrder> o = cq.from(SalesOrder.class);

o.fetch("lines", JoinType.LEFT);

cq.select(o)
  .distinct(true)
  .where(cb.equal(o.get("tenantId"), authorizedTenantId));

List<SalesOrder> result =
    em.createQuery(cq).getResultList();
```

Here `distinct(true)` expresses the desire not to duplicate roots in the result. Limits around collection size, multiple collections, filtering, and pagination **remain the same as JPQL JOIN FETCH**.

### 23.3. Static metamodel

If an annotation processor generated `SalesOrder_`:

```java
o.fetch(SalesOrder_.lines, JoinType.LEFT);
o.fetch(SalesOrder_.customer, JoinType.INNER);

cq.where(
    cb.equal(o.get(SalesOrder_.tenantId), authorizedTenantId)
);
```

Typed metadata reduces attribute-name typos during refactoring, yet **does not reduce SQL rows** or prevent N+1 on unfetched associations.

### 23.4. Criteria COUNT needs a separate query without fetch

Do not reuse the same root/fetch structure to build a count query merely replacing SELECT with `cb.count(o)`. Create a separate `CriteriaQuery<Long>` and Root with equivalent predicates **without adding collection fetches**.

## 24. Spring Data JPA and @EntityGraph

In Spring Data JPA, you can declare:

```java
public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    @Query("""
        select o
        from SalesOrder o
        where o.tenantId = :tenant
        order by o.id
        """)
    List<SalesOrder> findWithCustomer(
        @Param("tenant") String tenant
    );
}
```

`@EntityGraph` and `@Query` here belong to Spring Data, **not standard JPA annotations**. Fetch semantics are passed to the provider, while exact SQL still needs verification.

### 24.1. Using JOIN FETCH directly in @Query

```java
@Query("""
    select o
    from SalesOrder o
    join fetch o.customer
    where o.tenantId = :tenant
    """)
List<SalesOrder> findOrdersWithCustomer(
    @Param("tenant") String tenant
);
```

For to-one associations, both `@EntityGraph` and JPQL JOIN FETCH can fit. Pick whichever is easier to maintain across your repository and evolving use cases.

### 24.2. Beware collection fetch with Pageable

```java
// Likely to cause performance/pagination issues:
@Query("""
    select distinct o
    from SalesOrder o
    left join fetch o.lines
    where o.tenantId = :tenant
    """)
Page<SalesOrder> findOrdersWithLines(
    @Param("tenant") String tenant,
    Pageable pageable
);
```

Do not assume the framework can paginate roots accurately and cheaply. Prefer **querying IDs per Page**, then fetching associations for the page's ID set, or returning DTOs.

### 24.3. Do not let repositories decide instead of domain use cases

A repository can expose methods such as:

- `findOrderSummaryPage(...)`: DTO, does not fetch lines.
- `findDetailByIdWithCustomerAndLines(...)`: fetches to-one + one collection.
- `findOrdersForExport(...)`: processes in batches, avoiding loading the full graph.
- `findOrdersForBackgroundJob(...)`: selects needed fields/IDs.

Use method names that communicate the **fetch contract** so callers do not accidentally invoke a heavy query for a lightweight use case.

## 25. Batch fetching and subselect fetching: when JOIN FETCH is too heavy

When reading many parents and frequently accessing collections, yet JOIN FETCH produces too many SQL rows, consider **batch fetching**.

Instead of:

```text
SELECT Orders
SELECT Lines WHERE order_id = 101
SELECT Lines WHERE order_id = 102
SELECT Lines WHERE order_id = 103
...
```

the provider can bundle multiple order IDs:

```sql
SELECT ...
FROM order_line
WHERE order_id IN (?, ?, ?, ...);
```

### 25.1. Hibernate @BatchSize is an extension

Hibernate-specific example:

```java
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

This is a Hibernate annotation, **not part of standard Jakarta Persistence**. Depending on provider/version, corresponding batch fetch settings like `hibernate.default_batch_fetch_size` may be used.

Batch fetching can reduce N+1 without repeating Order columns across every Line in the same SQL ResultSet.

### 25.2. Hibernate SUBSELECT fetching

Some Hibernate versions have the strategy:

```java
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

When triggered, the provider can load collections for the parent set using a subselect based on the original query/managed state. This is a **provider-specific optimization**; inspect actual SQL and memory impact.

### 25.3. Batch fetching is not automatically better than JOIN FETCH

If a use case has only one SalesOrder and five lines, a single `LEFT JOIN FETCH` can be very sensible. If there are 5,000 SalesOrders each with many lines, batch fetching or two-step queries may fit better.

Choose based on cardinality and measured metrics.

## 26. DTO projection: no need to fetch an entity graph when only reading data

Suppose a list table needs only:

- Order ID.
- Status.
- Total amount.
- Customer name.

DTO:

```java
package com.example.shop.readmodel;

import java.math.BigDecimal;

public record OrderSummaryDto(
    Long id,
    String customerName,
    BigDecimal totalAmount,
    OrderStatus status
) { }
```

JPQL:

```java
List<OrderSummaryDto> rows = em.createQuery(
    """
    select new com.example.shop.readmodel.OrderSummaryDto(
        o.id,
        c.name,
        o.totalAmount,
        o.status
    )
    from SalesOrder o
    join o.customer c
    where o.tenantId = :tenant
    order by o.createdAt desc, o.id desc
    """,
    OrderSummaryDto.class
)
.setParameter("tenant", authorizedTenantId)
.setMaxResults(50)
.getResultList();
```

Do not use `JOIN FETCH` because the result is a DTO, not a `SalesOrder` owner entity. Regular `JOIN` suffices to select Customer attributes.

### 26.1. Benefits

- Avoids constructing an entire entity graph just to read a few fields.
- Shrinks each result row.
- Avoids lazy loading during DTO serialization.
- Easy control over exposed fields.
- Root/scalar pagination is usually simpler.
- Avoids adding managed entities to the persistence context when projecting scalars.

### 26.2. When to keep entities + JOIN FETCH?

- The use case actually operates on the entity graph.
- Domain logic needs to traverse/validate relations.
- The service needs to modify managed entities in a transaction.
- Details of a single Order with a reasonable collection size.
- ORM association mappings provide identity/lifecycle benefits.

Choosing DTOs is not a call to abolish entities; it is a **read model matched to each need**.

## 27. Should every relationship level be fetched?

A graph can be deep:

```text
SalesOrder
  ├── customer
  │    └── addresses
  └── lines
       └── product
            └── category
```

Do not load everything by default just because the API needs an Order.

Each level:

- May add JOINs.
- May add collections and multiply rows.
- May trigger additional loads via EAGER mappings.
- May increase serialization cycle risks.
- May pull data that should not be exposed.
- May blur transaction boundaries.

### 27.1. Specify data by use case

For example, a detail response needs:

```text
Order id, status, total
Customer name
Lines: product SKU, quantity, unit price
```

There is no need to automatically load `Customer.orders`, `Product.category`, or `Product.reviews`. Define the response DTO first, then design the fetch plan around those fields.

### 27.2. An EAGER graph can spread N+1 to other relationships

Eliminating N+1 on `SalesOrder.customer` does not mean the overall query is free of N+1 if `Customer` has EAGER associations or the service traverses deeper afterward. Observe **total SQL statements across the entire use case**, not just whether one main query uses `JOIN FETCH`.

### 27.3. Nested fetch joins and portability

Some providers support variants of nested fetch joins or fetch aliases permitting deep navigation. However, support for aliases and conditions on fetched associations is not identical to standard JPQL. When a deep graph is needed, consider `EntityGraph` with subgraphs, multiple separate queries, or DTOs. Do not depend on extension syntax without documenting the provider.

## 28. ORDER BY on collections and element ordering

When fetching a `List` collection, ordering is a separate business requirement.

In the sample entity:

```java
@OneToMany(mappedBy = "order")
@OrderBy("lineNumber ASC")
private List<OrderLine> lines;
```

`@OrderBy` states that when the collection is accessed, elements are sorted by the `lineNumber` attribute. It needs no fetch-join alias.

Avoid relying on:

```jpql
-- Non-portable: aliasing fetched association to ORDER BY child.
select distinct o
from SalesOrder o
left join fetch o.lines l
order by l.lineNumber
```

when targeting standard JPQL, since fetch-join aliases are not declared like regular JOINs.

### 28.1. @OrderBy differs from @OrderColumn

| Mechanism | Meaning |
|---|---|
| `@OrderBy("lineNumber ASC")` | Sorts by a persistent attribute of the element |
| `@OrderColumn(name="position")` | Persists JPA-managed List index in an order column |
| `ORDER BY o.createdAt` in JPQL | Sorts root query results |
| `ORDER BY child...` in regular JOIN query | Sorts joined rows; does not implicitly define persistent List order |

If line order is an important domain invariant, pick the right mapping and write integration tests. Do not assume natural database row order is preserved without an explicit rule.

## 29. JOIN FETCH and aggregate operations

Some developers try to fetch an Order and its line count using:

```jpql
select o, count(l)
from SalesOrder o
left join fetch o.lines l
group by o
```

This is not a portable way to use fetch joins. It mixes:

- Fetching the whole collection.
- Selecting an aggregate scalar.
- Non-standard aliasing on a fetched collection.
- `GROUP BY` on an entity with many mapped attributes.

If the goal is **counting lines**, use a dedicated aggregate:

```jpql
select o.id, count(l)
from SalesOrder o
left join o.lines l
where o.tenantId = :tenant
group by o.id
```

Or an appropriately structured DTO projection.

If the goal is loading Order and all its lines, use a fetch join without `GROUP BY`:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.tenantId = :tenant
```

Do not try to cram every requirement into one query when cost/semantics become unclear.

## 30. Does JOIN FETCH bypass tenant filtering?

Fetch joins are not an authorization mechanism. If a query runs:

```jpql
select o
from SalesOrder o
join fetch o.customer
```

in a multi-tenant system, it can read orders across **multiple tenants** unless mappings/databases enforce proper data isolation policies.

You need:

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.tenantId = :authorizedTenantId
```

with `authorizedTenantId` from a trusted security context.

### 30.1. Relationships must also respect tenant boundaries

If the same table holds multiple tenants, FK/unique constraints and domain rules must ensure a `SalesOrder` of `shop-a` cannot point to a `Customer` of `shop-b`. `JOIN FETCH` surfaces associations following stored FKs; it does not itself verify cross-entity ownership.

### 30.2. Soft deletes and provider filters

Some projects use soft-delete/tenant filters as provider extensions. Do not assume all SQL, fetch strategies, native queries, or bulk DML apply filters identically. Test data isolation and soft-delete states when changing fetch plans.

### 30.3. N+1 never justifies exposing unauthorized data

Do not fetch `Customer.orders` for every customer just to avoid an N+1 on a screen displaying customer names. That is a different dataset and may contain data the current user is not authorized to see.

## 31. Reading query plans and SQL to evaluate effectiveness

Before optimizing, identify which query causes N+1.

Diagnostic flow:

```text
Slow API
   |
   v
Record SQL statement count for one request/use case
   |
   +-- 1 root SELECT + N association SELECTs?
   |       |
   |       v
   |    N+1 candidate
   |       |
   |       v
   |    Is the association actually needed in this use case?
   |       |
   |       +-- No  -> avoid access / build DTO
   |       |
   |       +-- Yes -> JOIN FETCH / EntityGraph / batch
   |
   +-- Few SQLs yet huge rows?
           |
           v
        Inspect collection JOIN, row width,
        Cartesian product, indexes, pagination
```

### 31.1. Metrics to watch

- SELECT count per request.
- Repository/service p50/p95 latency.
- Joined row count.
- Hydrated entity/collection element count.
- Response DTO size.
- Network bytes between app and DB.
- Heap/memory and GC pressure.
- Query plans, index usage, sort/hash operations.
- Transaction duration.
- Scaling rate as roots and children grow.

### 31.2. Observing SQL

With Hibernate, enable SQL logging and statistics in test/dev per appropriate config. Specific logging properties/tools depend on Hibernate and framework versions. Do not enable logging all bind parameters containing sensitive data in production.

Some see only **one SELECT** after `JOIN FETCH` and declare optimization complete. Check **how many rows and columns** that SQL returns, especially with multiple collections.

### 31.3. Indexing foreign keys

In the illustrative schema, an index on `order_line.order_id` typically helps loading collections per Order:

```sql
CREATE INDEX ix_order_line_order_id
ON order_line(order_id);
```

This is only a suggestion, not a blanket command to index every environment. Measure query plans, selectivity, and write/index maintenance costs on your real database.

## 32. Testing fetch plans: do not test only data correctness

A query can return accurate data while causing N+1. Therefore combine:

1. **Semantic tests**: do entities and associations contain the right elements?
2. **Query-count/scale tests**: do we avoid N+1 or Cartesian explosion?
3. **Transaction boundary tests**: is required data available when DTO mapping occurs?
4. **Pagination tests**: are root counts/ordering/total counts accurate?
5. **Security tests**: do tenant and soft-delete filters hold?

### 32.1. Fixture for INNER/LEFT

Seed:

```text
Order#101: 2 lines
Order#102: 0 lines
Order#103: 3 lines
```

Query:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
order by o.id
```

Expectations:

- Three Orders returned.
- Order#101 has two lines.
- Order#102 has an empty collection.
- Order#103 has three lines.

An `INNER JOIN FETCH` query would not return Order#102.

### 32.2. Checking collection data

Sketch of an integration test:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select distinct o
    from SalesOrder o
    left join fetch o.lines
    where o.tenantId = :tenant
    order by o.id
    """,
    SalesOrder.class
)
.setParameter("tenant", "shop-a")
.getResultList();

assertEquals(3, orders.size());

SalesOrder empty = orders.stream()
    .filter(o -> o.getId().equals(102L))
    .findFirst()
    .orElseThrow();

assertTrue(empty.getLines().isEmpty());
```

This uses JUnit-style assertions; real projects need fixture setup, imports, and appropriate transaction/persistence contexts.

### 32.3. Measuring N+1 with instrumentation

Create N Orders pointing to N distinct Customers in a clean context, then compare:

**Query A:**

```jpql
select o from SalesOrder o
```

**Query B:**

```jpql
select o from SalesOrder o join fetch o.customer
```

In both cases, iterate `order.getCustomer().getName()` after the query.

Use an SQL statement counter or Hibernate Statistics (if the project uses Hibernate) to observe actual SQL counts. Do not assert a fixed number unless caches/batching/mappings are controlled.

### 32.4. Isolate EntityManagers between tests

If test A already loaded Customer into the first-level cache, test B without a fetch join may still issue fewer SQLs than expected. For fair measurement:

- Use independent EntityManagers/transactions.
- Control the second-level cache or record cache state.
- Use fixtures with clear association identities.
- Warm up consistently when benchmarking.
- Do not compare SQL counts from two tests with different context states.

### 32.5. Testing two-step pagination

- Seed Orders with varying line counts.
- Step 1 query uses `ORDER BY createdAt DESC, id DESC`.
- Verify page IDs are accurate with no duplicates.
- Step 2 query loads complete lines.
- Ensure returned items match the **exact ID ordering**.
- Test the empty IDs case.
- Check concurrent data changes between steps per isolation contract.

### 32.6. Testing SKU-filtered associations

Create Order#101 with BOOK-01 and PEN-02. Use `EXISTS` to select Orders having BOOK-01 while fetching the collection.

Assert:

- Query includes Order#101.
- `order.getLines()` still contains **both BOOK-01 and PEN-02**.
- Not only BOOK-01.

### 32.7. Testing performance scaling with data volume

When Orders grow from 10 to 1,000, a LAZY query accessing each Customer can scale nearly linearly in SELECTs without batching/caching. A to-one `JOIN FETCH` query keeps round-trips lower, yet rows/bytes still grow with Order count.

Measure both queries and memory/latency so you do not trade N+1 for another problem.

## 33. Common mistakes when using JOIN FETCH

### 33.1. "Every JOIN automatically fetches the association"

**False.** `JOIN` normally helps query conditions or select data; `JOIN FETCH` expresses the requirement to load the association along with its owner.

### 33.2. "JOIN FETCH returns `Object[]` of root and child"

**False.** `select o ... join fetch o.customer` still returns `SalesOrder`, with the association loaded in the graph.

### 33.3. "You cannot JOIN FETCH a LAZY relationship"

**False.** Query-level fetching is how you override default fetch plans for specific use cases.

### 33.4. "JOIN FETCH makes the relationship EAGER from then on"

**False.** It does not alter annotations/mappings globally.

### 33.5. "JOIN FETCH always runs strictly one SQL statement"

**Not guaranteed.** Other EAGER relations in the graph, provider/cache/inheritance behavior can trigger additional SQL; verify empirically.

### 33.6. "INNER and LEFT FETCH always return the same roots"

**False.** INNER excludes roots without matching associations; LEFT keeps those roots per join semantics before WHERE.

### 33.7. "Collection JOIN FETCH never duplicates roots"

**Do not assume portable.** SQL rows are duplicated by children; use `SELECT DISTINCT root` when root uniqueness is needed and understand provider/version behavior.

### 33.8. "DISTINCT fixes all costs of multiple collections"

**False.** Cartesian products can still force the database to send huge amounts of data.

### 33.9. "Fetching two bags simultaneously always works"

**False on certain providers/mappings.** Hibernate may throw `MultipleBagFetchException`. Even without throwing, Cartesian explosion remains.

### 33.10. "Changing List to Set always fixes fetch performance"

**False.** It can alter domain semantics without reducing SQL row combinations.

### 33.11. "Collection JOIN FETCH + setMaxResults is safe"

**False for pagination performance and semantics unless properly designed.** It can paginate in memory or fail. Prefer IDs first, fetch afterward.

### 33.12. "Count queries also need JOIN FETCH"

**False.** Count returns a scalar, and the fetched association's owner is not selected. Write a separate count query.

### 33.13. "You can select a DTO and JOIN FETCH an owner not in SELECT"

**Not portable.** Use a regular JOIN and DTO projection.

### 33.14. "Aliasing a fetched collection is standard JPQL"

**No.** Portable JPQL does not assign identification variables to fetched associations; some providers have extensions.

### 33.15. "JOIN FETCH ... ON child condition is portable"

**Not valid standard fetch-join syntax.** Use `EXISTS` to filter roots and fetch the full collection, or use a separate projection.

### 33.16. "Filtering fetched children in WHERE always yields a complete collection"

**Dangerous.** It can produce a partially hydrated collection. Separate root selection criteria from fetching children.

### 33.17. "The deeper the fetch graph, the better"

**False.** Extra associations increase cost and can pull unneeded data.

### 33.18. "`@EntityGraph` always creates one SQL JOIN"

**False.** The provider chooses how to load; a graph does not guarantee one statement.

### 33.19. "`@BatchSize` is a standard JPA annotation"

**False.** It is a Hibernate extension (in the example); manage provider dependencies carefully.

### 33.20. "Fetch joins make entities detached"

**False.** Entity query results remain managed in the persistence context per the identity map.

### 33.21. "JOIN FETCH automatically refreshes already-managed state"

**Do not assume this.** Fetch semantics differ from data freshness/refresh semantics.

### 33.22. "LAZY after closing the EntityManager still always loads"

**False.** Uninitialized associations generally cannot lazy-load outside an appropriate persistence context.

### 33.23. "OSIV is the best way to avoid N+1"

**False.** OSIV can cause N+1 to occur late in views/serializers. Design use-case-specific fetch plans.

### 33.24. "Fetch joins have nothing to do with security"

**False.** Loading extra relations can pull in sensitive data; enforce tenant/authorization scoping and DTO fields.

### 33.25. "One SQL returning multiple rows creates multiple Java root objects with the same ID"

**False within the same persistence context.** The identity map maintains entity identity; result-list row multiplicity and instance identity are separate concepts.

### 33.26. "ORDER BY root always orders every collection element"

**False.** Root ordering does not replace `@OrderBy` or `@OrderColumn` for persistent Lists.

### 33.27. "Fetch joins work as both an aggregate tool and a pagination tool"

**Unsuitable.** Aggregates and pagination need their own grain/result contracts; use regular JOIN/COUNT/DTO and paginate IDs when needed.

### 33.28. "Zero N+1 means guaranteed fast"

**False.** A single query fetching 10,000 Orders × 1,000 Lines can be extremely heavy despite a low SQL count.

## 34. Guided practice exercises

### Exercise 1: Identify N+1

Code:

```java
List<SalesOrder> orders =
    em.createQuery("select o from SalesOrder o", SalesOrder.class)
      .getResultList();

for (SalesOrder o : orders) {
    System.out.println(o.getCustomer().getName());
}
```

**Question:** Why can N+1 appear?

**Hint:** `customer` is LAZY; each Customer not yet in the context/cache may require a separate SELECT.

### Exercise 2: JOIN FETCH Customer

**Task:** Write JPQL returning Orders and loading Customer to display names.

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.tenantId = :tenant
```

**Hint:** The query still returns `SalesOrder`.

### Exercise 3: INNER vs. LEFT

Order#102 has no OrderLines. Two queries:

```jpql
select distinct o from SalesOrder o join fetch o.lines
```

```jpql
select distinct o from SalesOrder o left join fetch o.lines
```

**Question:** Which query returns Order#102?

**Answer:** The `LEFT` query.

### Exercise 4: Why DISTINCT?

One Order has three Lines.

**Hint:** Joining the collection creates three SQL rows containing the same root; `SELECT DISTINCT` requests deduplicated root results.

### Exercise 5: Regular JOIN or JOIN FETCH?

Only need to filter Orders by Customer email; the DTO does not need the Customer entity.

**Hint:** Regular `JOIN` with an alias to read email/fields; no `JOIN FETCH` needed if a loaded association is not required.

### Exercise 6: Order list page

Need 50 Order IDs, status, total amount, Customer name.

**Hint:** Use a DTO projection instead of fetching all lines.

### Exercise 7: Single order details

Need SalesOrder, Customer, and all Lines.

```jpql
select distinct o
from SalesOrder o
join fetch o.customer
left join fetch o.lines
where o.id = :id
  and o.tenantId = :tenant
```

**Hint:** Watch the number of Lines; since this is a single root, fetching the collection can fit when the collection is not overly large.

### Exercise 8: MultipleBagFetchException

Hibernate reports an error when fetching two bag collections.

**Question:** Should you simply change every `List` to `Set`?

**Hint:** No. Address the fetch plan design and Cartesian product; consider fetching one collection + another query/batch.

### Exercise 9: Counting Orders for pagination

**Task:** Write a count query for listing Orders by tenant without `JOIN FETCH`.

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
```

### Exercise 10: Pagination by root

**Task:** Fetch a page of 20 Orders with complete Lines.

**Hint:** Query page IDs first, then `select distinct o ... left join fetch o.lines where o.id in :ids`; restore ID ordering.

### Exercise 11: IN does not preserve order

`ids = [103,101,102]`; fetch query `WHERE o.id IN :ids` may return `[101,102,103]`.

**Hint:** Use a Map keyed by ID and map back in the page ID list's order.

### Exercise 12: Query filtering one SKU yet fetching the entire collection

Order#101 contains BOOK-01 and PEN-02.

**Task:** Filter Orders having BOOK-01 and still load both Lines.

**Hint:** `WHERE EXISTS (...)` on `OrderLine`, combined with `LEFT JOIN FETCH o.lines` without filtering fetched children.

### Exercise 13: Partial collection

A query uses a fetch-join alias and `WHERE l.productSku=:sku`.

**Question:** What is the risk?

**Hint:** The collection may contain only matching lines yet be treated as fully loaded; non-portable and wrong when the full graph is needed.

### Exercise 14: Fetch join and DTO

```jpql
select new com.example.shop.dto.OrderRow(o.id)
from SalesOrder o
join fetch o.customer
```

**Question:** What is wrong?

**Hint:** The owner entity is not in the SELECT result. Regular JOIN/DTO is appropriate.

### Exercise 15: Criteria fetch

**Task:** Use Criteria API to fetch `o.customer`.

```java
Root<SalesOrder> o = cq.from(SalesOrder.class);
o.fetch("customer", JoinType.INNER);
cq.select(o);
```

### Exercise 16: Join or Fetch in Criteria?

**Question:** Should `Fetch` be cast to `Join` to call `get("email")`?

**Hint:** Not portable; use a separate JOIN/appropriate path for predicates or adjust the design.

### Exercise 17: EntityGraph

**Task:** Load `customer` when querying Orders via a graph.

**Hint:** `EntityGraph<SalesOrder> graph = em.createEntityGraph(SalesOrder.class)`, `graph.addAttributeNodes("customer")`, set hint `jakarta.persistence.fetchgraph`.

### Exercise 18: Does EntityGraph guarantee an SQL JOIN?

**Answer:** No. The graph requests attributes to be fetched; the provider picks the SQL strategy.

### Exercise 19: Batch fetching

Loading 1,000 Orders, each with 100 Lines. `JOIN FETCH` is too heavy.

**Hint:** Measure batch fetching/secondary queries and compare network bytes + heap, not just SQL counts.

### Exercise 20: Deep multi-level loading

A screen needs only Customer name; should `Customer.orders` and `Product.reviews` be fetched?

**Hint:** No if the use case does not use them. Define response fields first.

### Exercise 21: Lazy loading outside a transaction

A service returns a `SalesOrder` entity without fetching lines; the controller serializes after the context closes.

**Hint:** May fail with lazy initialization error. Use fetch plans/DTO mapping inside the transaction.

### Exercise 22: N+1 in serializer

OSIV is enabled, service query omits fetching Customer, JSON serializer reads Customer name for each Order.

**Hint:** SQL can fire during serialization. Measure the entire request and use intentional DTOs/fetch plans.

### Exercise 23: @OrderBy

What does `@OrderBy("lineNumber ASC")` mean?

**Hint:** Sorts the collection by the attribute upon loading; not the same as persistent list index `@OrderColumn`.

### Exercise 24: First-level cache

Within the same persistence context, `em.find` and `JOIN FETCH` return an Order with the same ID.

**Question:** Are two different managed Order instances created?

**Hint:** The identity map keeps one managed instance per persistent identity.

### Exercise 25: Stale data in a managed entity

A `JOIN FETCH` query re-runs after another transaction changed Customer name.

**Question:** Is it guaranteed to refresh all already-loaded fields?

**Hint:** No. Fetch plans differ from refresh; examine isolation/refresh/context boundaries.

### Exercise 26: Tenant security

A query fetches Customers of all Orders yet forgets `WHERE tenantId`.

**Hint:** `JOIN FETCH` does not validate tenants automatically. Scope authorization at query/DB level per policy.

### Exercise 27: Testing N+1

**Task:** Write a test proving a `JOIN FETCH` query reduces secondary SELECTs when iterating customer names.

**Hint:** Use a clean EntityManager, data with multiple distinct Customers, and SQL statement instrumentation, measuring the entire use case.

### Exercise 28: Do not optimize only SQL count

One SQL statement fetches 5,000 Orders and 500,000 Lines.

**Question:** Why can it be slower than two batched queries?

**Hint:** Row width, repeated parent columns, network, hydration, memory, and GC.

## 35. Quick decision table

| Need | Approach to consider | Why |
|---|---|---|
| List page with Customer name | To-one JOIN FETCH or DTO projection | Reduces N+1, avoids unneeded lines |
| Single Order detail with few Lines | `JOIN FETCH` Customer + `LEFT JOIN FETCH` Lines | Fetch graph matches use case |
| Order may have zero Lines | `LEFT JOIN FETCH o.lines` | Preserves empty roots |
| Only Orders with at least one Line | INNER JOIN FETCH if lines needed, or EXISTS | Correct root selection semantics |
| Only counting Orders | `COUNT(o)`, no JOIN FETCH | Scalar result |
| Reading a few fields for API | DTO projection, regular JOIN | No managed graph needed |
| Pageable query with collections | Page IDs then fetch associations by IDs | Accurate root pagination |
| Multiple large collections | Batch/secondary queries/DTO | Avoids Cartesian explosion |
| Use-case-dependent fetch graph | EntityGraph | Separates fetch description from JPQL |
| Dynamic Criteria query | `Root.fetch(...)` | Expresses query-level fetch |
| Filter Orders with line SKU yet keep all Lines | `EXISTS` filters roots + JOIN FETCH collection | Avoids partial collections |
| Need fresh data from database | Refresh/context/isolation strategy | JOIN FETCH is not refresh |
| Exporting multi-million-row reports | Chunk/stream/appropriate DTO | Avoids context/graph bloat |
| Accessing associations after transaction | Map DTO or fetch before boundary | Avoids detached lazy access |
| Multi-tenant API | Explicit tenant/authorization scope | Fetch is not a security filter |

## 36. Process for designing fetch plans in a project

A practical workflow:

1. **Define response/use case.** List fields actually needed; do not pick graphs by habit.
2. **Draw the association graph.** Distinguish to-one vs. to-many, optional vs. required.
3. **Determine cardinality.** How many children does one root have on average and at maximum?
4. **Start from simple JPQL/DTO.** Do not add fetch joins before needed.
5. **Detect N+1.** Monitor SQL statements across the entire service/serialization.
6. **Try fetching to-one.** If the UI reads Customer of each Order, `JOIN FETCH o.customer` is usually a clear choice.
7. **Try fetching strictly one collection when needed.** Use `LEFT` if roots with empty collections must stay.
8. **Add DISTINCT for root results when appropriate.** Understand SQL rows may still be numerous.
9. **Do not fetch multiple large collections in one query.** Consider separate queries or batching.
10. **If paginated, separate ID paging and collection fetching.** Do not rely on memory pagination.
11. **If filtering on children, separate root selection criteria from the fetched collection.** Use `EXISTS` when appropriate.
12. **Keep transaction boundaries clear.** Map DTOs while context is valid; do not let serializers trigger lazy loads unintentionally.
13. **Check count queries and sorting.** Never put fetch joins into `SELECT COUNT`.
14. **Check tenant/security scoping.** Ensure fetched associations do not exceed permissions.
15. **Measure SQL rows, latency, and memory.** Not just SQL statement count.
16. **Test with fixtures having empty collections, many children, and multiple associations.**

Diagram:

```text
                 Need data from relation?
                           |
                 +---------+---------+
                 |                   |
                No                  Yes
                 |                   |
                 v                   v
           No JOIN FETCH    Need entity graph or DTO?
                                     |
                          +----------+----------+
                          |                     |
                         DTO               Entity graph
                          |                     |
                          v                     v
                   JOIN/projection      To-one or to-many?
                                            /         \
                                         To-one       To-many
                                            |            |
                                            v            v
                                        JOIN FETCH    Paginated?
                                            |          /      \
                                            |        Yes       No
                                            |         |         |
                                            |         v         v
                                            |     Page IDs,   Small collection?
                                            |    fetch later   /        \
                                            |                Yes         No
                                            |                 |           |
                                            |                 v           v
                                            |           LEFT/INNER   Batch/separate
                                            |           JOIN FETCH    query/DTO
                                            |                 |           |
                                            +-----------------+-----------+
                                                              |
                                                              v
                                                  Test + measure SQL rows
                                                  + latency + memory
```

## 37. Summary

Key takeaways to remember:

1. **`JOIN FETCH` is a query-level fetch-plan tool**, not a way to alter mappings system-wide.
2. **N+1** appears when code accesses multiple unloaded associations; `JOIN FETCH` is one way to reduce N+1 when related data is genuinely needed.
3. **Regular JOIN differs from JOIN FETCH**: JOIN serves linking/filtering/selecting, whereas fetch join requests loading the association together with its owner entity.
4. **The result of `select o ... join fetch o.customer` is still `SalesOrder`**, not `Object[]`.
5. **INNER JOIN FETCH** drops roots lacking matching associations; **LEFT JOIN FETCH** keeps roots without children/relations per join semantics.
6. **To-one fetching rarely duplicates roots**, whereas **to-many fetching can produce many joined SQL rows** per root.
7. **`SELECT DISTINCT root`** expresses deduplicated results when fetching collections, yet does not eliminate Cartesian product costs.
8. **Fetching multiple collections** can cause huge row products; some providers also enforce limits like Hibernate's `MultipleBagFetchException`.
9. **Pagination + collection JOIN FETCH is a hazardous combination**; usually page root IDs first, then fetch collections for those IDs.
10. **Do not use JOIN FETCH in count/DTO projections** when the owner entity is not returned in SELECT.
11. **Fetch joins have no arbitrary alias or ON clause in portable JPQL**; avoid relying unintentionally on provider extensions.
12. **Do not filter a fetched collection down to a subset and still treat it as complete**; use `EXISTS` to filter roots and fetch the full association when needed.
13. **Criteria `Root.fetch(...)` and `EntityGraph`** are alternative ways to declare fetch plans; they still require observing SQL and cardinality.
14. **Batch fetching or multiple purposeful queries sometimes outperform one giant fetch join**.
15. **JOIN FETCH does not automatically make entities read-only, refresh them, or bypass the persistence context**.
16. **Fetch plans must sit inside transaction, authorization, and API serialization boundaries**; avoid out-of-context lazy loading and excess data.
17. **Measure the whole use case**—including SELECT count, row count, time, memory, and response size—before concluding a fetch plan is optimal.

**Conclusion:** `JOIN FETCH` is most effective when used **purposefully**: pick the exact associations the use case truly needs, distinguish to-one from to-many, keep collections complete, do not mix fetch joins with incompatible count/projection queries, and avoid paginating directly over joined collection rows. Understanding both benefits and costs lets you combine `JOIN FETCH`, `EntityGraph`, batch loading, and DTO projections into **JPA fetch plans with accurate data, clear boundaries, and verifiable performance**.
