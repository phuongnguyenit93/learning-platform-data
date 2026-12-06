# Lateral Queries and Derived Tables Within Supported Scope

## 1. Context: When a Regular `JOIN` Cannot Express the Problem

In Hibernate ORM, HQL (*Hibernate Query Language*) is commonly used to query entities and associations instead of writing SQL table and column names. Most basic needs are handled by `join`, `where`, `group by`, and `order by`. However, certain reports, summaries, and screens require richer structures:

- Retrieve the **highest-value line of each order**, while still displaying orders that have no lines.
- Retrieve the **two most recent payments for each customer**.
- Aggregate revenue per customer in a subquery, then filter or join that summary table with another entity.
- Build an **intermediate result table** from grouping, then use its columns in an outer query.
- Allow a subquery inside a `JOIN` to reference **values of each row from the left side**.

In SQL, two tools commonly address these needs: **derived tables** (tables produced by subqueries in `FROM`/`JOIN`) and **`LATERAL JOIN`** (joining to a correlated subquery). Modern Hibernate HQL supports these concepts, though they are **not traditional JPQL syntax portable across every provider**. Moreover, SQL translation and database support depend on the dialect, Hibernate version, and query shape.

Lesson objectives:

1. Distinguish `where` subqueries, **derived roots**, **derived joins**, and **lateral joins**.
2. Write HQL with the projection aliases needed to reference derived table columns.
3. Use `join lateral`/`left join lateral` for *top N per parent* problems.
4. Understand **correlation scope**, join types, and behavior when no child exists.
5. Distinguish HQL syntax from PostgreSQL, SQL Server, and other database SQL.
6. Know when Hibernate can translate/emulate and when to choose alternatives.
7. Recognize performance risks: row counts, sorting, indexes, plans, and pagination.
8. Create typed DTO projections, organize tests on real databases, and handle common errors.

**Context:** examples are based on Hibernate ORM 6.6 HQL capabilities. Several capabilities appeared in earlier Hibernate 6 releases and continue evolving; do not assume identical syntax/APIs in Hibernate 5.x or across all 6.x/7.x releases. Consult the [Hibernate HQL Guide 6.6](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/) and Javadoc for your running version.

## 2. Illustrative Data Model

Suppose an e-commerce application has purchase orders (`PurchaseOrder`) and order line items (`OrderLine`):

~~~text
Customer
  1
  |
  * PurchaseOrder
       1
       |
       * OrderLine
~~~

A `PurchaseOrder` may have no lines yet, such as a draft order. Each line stores quantity, unit price, and product name at order time.

### 2.1. Entity `PurchaseOrder`

~~~java
package com.example.orders;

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

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    // Getters and order creation/modification methods omitted.
}
~~~

### 2.2. Entity `OrderLine`

~~~java
package com.example.orders;

import jakarta.persistence.*;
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

    @Column(name = "product_name", nullable = false, length = 160)
    private String productName;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    // Getters and domain methods omitted.
}
~~~

Illustrative enum:

~~~java
public enum OrderStatus {
    DRAFT, SUBMITTED, PAID, CANCELLED
}
~~~

**Note:** these mapping snippets focus on querying, not a complete standalone runnable project; you still need `SessionFactory`/`EntityManagerFactory` setup, schema, migrations, services, transactions, and test data.

### 2.3. Assumed Data

| Order | Customer | Status | Lines |
|---|---:|---|---|
| 101 | 7 | PAID | Java Book: 200 × 2; USB: 50 × 1; Keyboard: 350 × 1 |
| 102 | 7 | PAID | Monitor: 1000 × 1; Cable: 20 × 2 |
| 103 | 8 | DRAFT | No lines |
| 104 | 9 | PAID | Laptop: 1500 × 1; Mouse: 25 × 3 |

Each line has **line amount** = `quantity * unitPrice`.

Two core queries in this lesson:

- **A.** For each customer, what is the total revenue of `PAID` orders?
- **B.** For **each order**, which line has the largest line amount? Orders with no lines must still appear.

Problem A fits a **derived root** (an aggregated table independent of an outer root). Problem B fits a **lateral join** because it needs top-1 per order.

## 3. A `WHERE` Subquery Is Not a Derived Table

Before introducing derived roots, distinguish them from traditional subqueries in `where`.

~~~sql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine li
    where li.order = o
      and li.quantity >= :minQuantity
)
~~~

This is a **correlated subquery in `WHERE`**: the inner query references `o` from the outer query. It answers a yes/no condition per order, yet creates no intermediate table from which to select multiple columns of a child in `select`.

You can also write:

~~~sql
select o.id, (
    select max(li.unitPrice)
    from OrderLine li
    where li.order = o
)
from PurchaseOrder o
~~~

This is a scalar subquery in `SELECT`. It works when you need only a single aggregate value (here, highest unit price), not the ID, product name, and quantity of **the exact row achieving that maximum**.

**Core difference:** subqueries in `where` or `select` can be correlated within grammar limits. By contrast, a **derived root in `FROM`** in HQL must be **uncorrelated**; to let a subquery inside `JOIN` reference a preceding root, use a **lateral join**.

## 4. Derived Tables, Derived Roots, and Derived Joins

A **derived table** is a logical table produced by a subquery. In HQL 6.6, a subquery in `from` acts as a **derived root**; in `join`, when uncorrelated, it acts as a **derived join**.

Mental model:

~~~text
Inner query: GROUP BY customerId
    +---------------------+
    | customerId | total  |
    +------------+--------+
    | 7          | 1490   |
    | 8          | 0      |
    | 9          | 1575   |
    +---------------------+
               |
               v
     Derived root "revenue"
               |
               v
 Outer query: WHERE, JOIN, ORDER BY,
             DTO projection
~~~

The table values are illustrative; if the inner query filters `PAID`, a customer with only `DRAFT` orders will not appear. Depending on query phrasing, distinguish missing rows from a zero sum.

### 4.1. Derived Root: Independent Subquery in `FROM`

Example total revenue per customer for `PAID` orders:

~~~sql
select sales.customerId, sales.totalAmount
from (
    select o.customerId as customerId,
           sum(li.quantity * li.unitPrice) as totalAmount
    from PurchaseOrder o
        join o.lines li
    where o.status = :paidStatus
    group by o.customerId
) as sales
where sales.totalAmount >= :minimumRevenue
order by sales.totalAmount desc, sales.customerId asc
~~~

Key points to read:

1. The parenthesized block produces a row set with two aliased columns: `customerId` and `totalAmount`.
2. `sales` is the identification variable (alias) of the **derived table**.
3. The outer query accesses `sales.customerId` and `sales.totalAmount` like logical columns.
4. The subquery **does not reference any outer root**.
5. `:paidStatus` and `:minimumRevenue` remain value parameters; never concatenate user data into HQL.

This is an HQL extension and should not be treated as portable JPQL across providers.

### 4.2. Java Example: Reading `Tuple` from a Derived Root

~~~java
import jakarta.persistence.Tuple;
import org.hibernate.Session;
import org.hibernate.query.SelectionQuery;

String hql = """
    select sales.customerId as customerId,
           sales.totalAmount as totalAmount
    from (
        select o.customerId as customerId,
               sum(li.quantity * li.unitPrice) as totalAmount
        from PurchaseOrder o
            join o.lines li
        where o.status = :paidStatus
        group by o.customerId
    ) sales
    where sales.totalAmount >= :minimumRevenue
    order by sales.totalAmount desc, sales.customerId
    """;

Session session = entityManager.unwrap(Session.class);
SelectionQuery<Tuple> query =
    session.createSelectionQuery(hql, Tuple.class);

List<Tuple> rows = query
    .setParameter("paidStatus", OrderStatus.PAID)
    .setParameter("minimumRevenue", new BigDecimal("500.00"))
    .getResultList();

for (Tuple row : rows) {
    Long customerId = row.get("customerId", Long.class);
    BigDecimal total = row.get("totalAmount", BigDecimal.class);
    // Build response or record report.
}
~~~

`EntityManager.unwrap(Session.class)` ties the code to the Hibernate provider. If the application already uses native `Session`, calling `session.createSelectionQuery` directly suffices. Numeric aggregate types must match the actual mapping; `BigDecimal` is shown for multiplying integer and `NUMERIC` in HQL.

### 4.3. Returning a DTO Instead of `Tuple`

~~~java
package com.example.orders;

import java.math.BigDecimal;

public record CustomerRevenue(
    Long customerId,
    BigDecimal totalAmount
) {}
~~~

HQL:

~~~sql
select new com.example.orders.CustomerRevenue(
    sales.customerId,
    sales.totalAmount
)
from (
    select o.customerId as customerId,
           sum(li.quantity * li.unitPrice) as totalAmount
    from PurchaseOrder o
    join o.lines li
    where o.status = :paidStatus
    group by o.customerId
) sales
where sales.totalAmount >= :minimumRevenue
order by sales.totalAmount desc, sales.customerId
~~~

`CustomerRevenue` is a DTO and is not dirty-checked by Hibernate like a managed entity. Constructor expressions must match package name, parameter count, and parameter types.

### 4.4. Derived Roots Cannot Correlate to an Outer Query

The following illustrates **invalid intent**:

~~~sql
-- INVALID under derived root semantics:
from PurchaseOrder o,
(
    select max(li.unitPrice) as highestPrice
    from OrderLine li
    where li.order = o
) best
~~~

The inner query references `o` from the outer `FROM`. It is not an independent derived root. To reference `o`, use a **lateral join** or rewrite using a scalar subquery in `SELECT`/`WHERE`.

Key takeaway: **the position of the subquery in `FROM`/`JOIN` and whether it is correlated determine which syntax must be used.**

## 5. Derived Join: Independent Subquery Joined with `ON`

A derived table does not have to be the main root. It can appear on the right side of a `JOIN` and be linked by a join condition.

Suppose you want every `PurchaseOrder` along with its line-sum total:

~~~sql
select o.id, totals.totalAmount
from PurchaseOrder o
left join (
    select li.order.id as orderId,
           sum(li.quantity * li.unitPrice) as totalAmount
    from OrderLine li
    group by li.order.id
) as totals
    on totals.orderId = o.id
where o.status = :status
order by o.id
~~~

Reading each part:

- Main root: `PurchaseOrder o`.
- Subquery: aggregates **all** `OrderLine` rows by `orderId`; the subquery does not reference `o`.
- `totals` is the alias of the derived join.
- `on totals.orderId = o.id` links aggregated rows to each `Order`.
- `left join` keeps orders with no lines; `totals.totalAmount` will be `null` for them.

### 5.1. Why Not Use `WHERE` Instead of `ON` When Preserving Empty Parents?

If changed to:

~~~sql
select o.id, totals.totalAmount
from PurchaseOrder o
left join (
    select li.order.id as orderId,
           sum(li.quantity * li.unitPrice) as totalAmount
    from OrderLine li
    group by li.order.id
) totals on totals.orderId = o.id
where totals.totalAmount >= :minimum
~~~

orders with no lines are filtered out because comparing `NULL >= :minimum` fails. To keep empty orders, consider:

~~~sql
where totals.totalAmount is null
   or totals.totalAmount >= :minimum
~~~

or `coalesce(totals.totalAmount, 0)` **only if** business rules genuinely equate "no lines" with a total of 0. Never apply `coalesce` indiscriminately when "no lines" and "zero total" have distinct meanings.

### 5.2. Derived Joins Cannot Apply Per-Order `LIMIT`

A common mistake:

~~~sql
from PurchaseOrder o
left join (
    select li.order.id as orderId,
           li.id as lineId
    from OrderLine li
    order by li.unitPrice desc
    limit 1
) best on best.orderId = o.id
~~~

`limit 1` inside an independent subquery selects **one single highest-priced line across the entire `OrderLine` table** before joining, not one line **per** order. After the `JOIN`, most orders will have no match even though they have multiple `OrderLine`s.

To select top-1 **per** `PurchaseOrder`, the subquery must know which order is being evaluated. That is the purpose of a lateral join.

## 6. Lateral Join: A Subquery Allowed to Reference Preceding Roots

**`LATERAL`** allows a subquery on the right side of a `JOIN` to access roots/aliases appearing **before it** in the same `FROM` clause.

Mental model:

~~~text
FROM PurchaseOrder o
      |
      | for each row o
      v
LEFT JOIN LATERAL (
    query on OrderLine
    WHERE li.order = o
    ORDER BY line amount DESC
    LIMIT 1
) best
      |
      v
1 order + matching top-1 line
or 1 order + NULL if no lines
~~~

HQL 6.6 supports `join lateral` and `left join lateral` with correlated subqueries; **right lateral join** and **full lateral join** are not supported. Depending on the dialect, Hibernate emits native SQL or **emulates** it, though emulation does not cover every query shape and may be inefficient. Always test on the real database.

### 6.1. Lateral Top-1 `OrderLine` by Line Amount

~~~sql
select o.id,
       best.lineId,
       best.productName,
       best.lineAmount
from PurchaseOrder o
left join lateral (
    select li.id as lineId,
           li.productName as productName,
           li.quantity * li.unitPrice as lineAmount
    from o.lines li
    order by li.quantity * li.unitPrice desc, li.id asc
    limit 1
) best
where o.status = :status
order by o.id
~~~

Key details:

1. `o` is declared before `left join lateral`.
2. `from o.lines li` is a **correlated path**, referencing the current order's collection.
3. `order by ... desc, li.id asc` orders by line amount with an ID tie-breaker.
4. `limit 1` limits **inside** the correlated subquery—meaning top-1 per order.
5. `left join lateral` keeps orders without lines; `best.*` columns are null for them.
6. The outer `select` takes scalar projections rather than fetching a full entity graph.

This is **HQL**, not raw PostgreSQL SQL. Hibernate translates HQL via the dialect into database-appropriate SQL.

### 6.2. Illustrative Output

With the sample data from Section 2, querying both `PAID` and `DRAFT` orders without a status filter:

| orderId | lineId | productName | lineAmount |
|---:|---:|---|---:|
| 101 | Java Book line ID | Java Book | 400.00 |
| 102 | Monitor line ID | Monitor | 1000.00 |
| 103 | null | null | null |
| 104 | Laptop line ID | Laptop | 1500.00 |

For order 101, Java Book has line amount 400.00 (200 × 2), making **that the top-1 line** by line amount. Exact line IDs depend on insertion order/data.

### 6.3. Inner Lateral vs. Left Lateral

**Inner lateral:**

~~~sql
from PurchaseOrder o
join lateral (
    select li.id as lineId
    from o.lines li
    order by li.id
    limit 1
) picked
~~~

If an order has no lines, the subquery returns no rows, so that order is excluded from the result.

**Left lateral:**

~~~sql
from PurchaseOrder o
left join lateral (
    select li.id as lineId
    from o.lines li
    order by li.id
    limit 1
) picked
~~~

If there are no lines, the order is still retained with `picked.lineId` set to null.

### 6.4. Why Not `RIGHT`/`FULL LATERAL`?

HQL models lateral joins as joining to a right-side expression **dependent on an already-declared left-side root**. Hibernate 6.6 supports inner/left forms and does not support right/full lateral per the docs. If you need a `FULL OUTER` style over two independent sides, redesign the query or use DB-specific SQL/CTEs rather than swapping keywords blindly.

## 7. Executing Lateral Queries via Hibernate `Session` and DTOs

When you only need display data, loading full `Order` and `OrderLine` entities into the persistence context is unnecessary. A Java record DTO models just the required fields:

~~~java
package com.example.orders;

import java.math.BigDecimal;

public record OrderTopLine(
    Long orderId,
    Long lineId,
    String productName,
    BigDecimal lineAmount
) {}
~~~

With `left join lateral`, `lineId`, `productName`, and `lineAmount` can be null for orders without lines. Never use primitive `long` for nullable fields.

### 7.1. HQL with Constructor Projection

~~~java
import org.hibernate.Session;
import org.hibernate.query.SelectionQuery;

String hql = """
    select new com.example.orders.OrderTopLine(
        o.id, best.lineId, best.productName, best.lineAmount
    )
    from PurchaseOrder o
    left join lateral (
        select li.id as lineId,
               li.productName as productName,
               li.quantity * li.unitPrice as lineAmount
        from o.lines li
        order by li.quantity * li.unitPrice desc, li.id asc
        limit 1
    ) best
    where o.status = :status
    order by o.id
    """;

Session session = entityManager.unwrap(Session.class);

SelectionQuery<OrderTopLine> query =
    session.createSelectionQuery(hql, OrderTopLine.class);

List<OrderTopLine> cards = query
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
~~~

This is Hibernate-specific HQL, not portable JPQL. `entityManager.unwrap(Session.class)` requires Hibernate as provider; when `Session` is unwrapped from a Spring/Jakarta EE-managed `EntityManager`, never close the `Session` or manage transactions outside that container mechanism.

### 7.2. Using `Tuple` When Fields Are Dynamic

~~~java
import jakarta.persistence.Tuple;

SelectionQuery<Tuple> query = session.createSelectionQuery(
    """
    select o.id as orderId,
           best.lineId as lineId,
           best.lineAmount as lineAmount
    from PurchaseOrder o
    left join lateral (
        select li.id as lineId,
               li.quantity * li.unitPrice as lineAmount
        from o.lines li
        order by li.quantity * li.unitPrice desc, li.id asc
        limit 1
    ) best
    """,
    Tuple.class
);

for (Tuple row : query.getResultList()) {
    Long orderId = row.get("orderId", Long.class);
    Long lineId = row.get("lineId", Long.class);
    BigDecimal lineAmount = row.get("lineAmount", BigDecimal.class);
}
~~~

`Tuple` suits ad-hoc reporting; record DTOs enforce structural contracts for stable APIs. Alias names and Java types must match `SELECT`. In particular, expressions like `int * BigDecimal` and aggregates must map to numeric Java types compatible with your Hibernate/JDBC version.

### 7.3. DTOs Are Not Managed Entities

`OrderTopLine` does not participate in dirty checking, cascades, or lazy loading. If a DTO contains an entity field such as `PurchaseOrder order`, that entity component may still be managed. When the goal is a pure read model, prefer scalar fields over embedding entities.

If an order must be edited after display, accept a command DTO, load the managed `PurchaseOrder` inside an update transaction, and apply domain logic—never merge a read DTO as if it were an entity.

## 8. Top-N per Parent: Multiple Output Rows Possible

Lateral joins are even more useful when fetching N lines per order, such as top 2:

~~~sql
select o.id as orderId,
       picked.lineId as lineId,
       picked.name as name,
       picked.amount as amount
from PurchaseOrder o
left join lateral (
    select li.id as lineId,
           li.productName as name,
           li.quantity * li.unitPrice as amount
    from o.lines li
    order by li.quantity * li.unitPrice desc, li.id asc
    limit 2
) picked
order by o.id, picked.amount desc, picked.lineId
~~~

Each `PurchaseOrder` may appear 1–2 times, or once with null right-side columns if it has no lines. Therefore, **each result row no longer corresponds one-to-one with a single `Order`**.

### 8.1. Grouping Results in Java

~~~java
public record TopLineRow(
    Long orderId,
    Long lineId,
    String name,
    BigDecimal amount
) {}
~~~

After fetching the DTO list:

~~~java
Map<Long, List<TopLineRow>> byOrder = rows.stream()
    .collect(Collectors.groupingBy(
        TopLineRow::orderId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
~~~

When assembling parent DTOs, filter out "null child" rows where `lineId == null`. Otherwise, responses may contain a phantom child item. A record DTO constructor does not automatically aggregate multiple SQL rows into a nested collection.

### 8.2. Subquery `ORDER BY` vs. Outer Query `ORDER BY`

- `order by` **inside** the lateral subquery picks which rows belong to the top-N of each parent.
- `order by` **outside** determines the final display order returned to the application.
- `limit N` **inside** the subquery limits children per parent.
- Outer `setMaxResults(N)` or outer `limit` limits **total output rows**, not N per parent.

When an order has multiple children, outer pagination can slice right through a parent's child rows. Never use `setFirstResult()/setMaxResults()` on top-N result rows expecting pagination by order count.

### 8.3. Paginating Parents First, Then Fetching Children

A controllable strategy:

1. Query a page of `PurchaseOrder` IDs using a deterministic sort such as `createdAt, id`.
2. Collect those IDs.
3. Run the lateral top-N query restricted to `o.id in :orderIds`.
4. Group by ID and restore the parent ordering from step 1.

Second query example:

~~~sql
select o.id, picked.lineId, picked.amount
from PurchaseOrder o
left join lateral (
    select li.id as lineId,
           li.quantity * li.unitPrice as amount
    from o.lines li
    order by li.quantity * li.unitPrice desc, li.id
    limit 2
) picked
where o.id in :pageIds
order by o.id, picked.amount desc, picked.lineId
~~~

Avoid passing empty collection parameters if your dialect/provider handles them poorly; short-circuit empty pages in Java. Account for transaction isolation if data can change between the two queries. With keyset pagination, ensure the cursor captures the full parent sort order.

### 8.4. Ties: Pick One or All Tied Rows?

~~~sql
order by li.quantity * li.unitPrice desc
limit 1
~~~

If two lines tie for the highest amount, selection order is unspecified. Add a tie-breaker:

~~~sql
order by li.quantity * li.unitPrice desc, li.id asc
limit 1
~~~

This chooses one representative row. If business rules require **all** tied top rows, use a different design (`rank`/`dense_rank`, max-subquery, or native SQL), not `limit 1` alone.

## 9. Predicate Placement: `ON`, `WHERE`, and Inside Lateral

Consider finding the top line if its amount meets a minimum:

~~~sql
select o.id, picked.lineId, picked.amount
from PurchaseOrder o
left join lateral (
    select li.id as lineId,
           li.quantity * li.unitPrice as amount
    from o.lines li
    order by li.quantity * li.unitPrice desc, li.id
    limit 1
) picked on picked.amount >= :minimumAmount
~~~

When the top line is below the threshold, the joined columns become null, yet the parent remains.

If placed in the outer `WHERE`:

~~~sql
where picked.amount >= :minimumAmount
~~~

parents with no children or top lines below the threshold are dropped, defeating `left join`'s preservation of parents.

Whereas placing a predicate inside the lateral subquery before `ORDER BY`/`LIMIT`:

~~~sql
left join lateral (
    select li.id as lineId, li.unitPrice as price
    from o.lines li
    where li.productName like :namePattern
    order by li.unitPrice desc, li.id
    limit 1
) picked
~~~

means "pick the highest-priced line **among lines matching the name**." That can yield a different result from "pick the highest-priced line overall and keep it only if the name matches." Clarify business intent before moving predicates.

## 10. Correlation Scope: Reference Only Previously Declared Aliases

Conceptually valid example:

~~~sql
from PurchaseOrder o
left join lateral (
    select li.id as lineId
    from o.lines li
    order by li.id
    limit 1
) picked
~~~

Here `o` is declared before the lateral subquery. Invalid example:

~~~sql
-- Cannot reference o before o is declared:
from lateral (
    select li.id as lineId
    from o.lines li
) picked,
PurchaseOrder o
~~~

Lateral **cannot** reference aliases declared after it. If two outer roots are needed inside a correlated subquery, both must precede the subquery in `FROM` and the query shape must be supported by HQL/dialect.

A parent can have multiple lateral joins:

~~~sql
select o.id,
       highValue.lineId as highValueId,
       highQuantity.lineId as highQuantityId
from PurchaseOrder o
left join lateral (
    select li.id as lineId
    from o.lines li
    order by li.quantity * li.unitPrice desc, li.id
    limit 1
) highValue
left join lateral (
    select li.id as lineId
    from o.lines li
    order by li.quantity desc, li.id
    limit 1
) highQuantity
~~~

Two lateral joins can pick different child lines. However, each lateral subquery adds optimizer work; on large datasets, compare against a window query or aggregated derived table.

## 11. HQL Differs from Each Database's Native SQL

### 11.1. PostgreSQL Uses SQL `LEFT JOIN LATERAL`

This is **PostgreSQL SQL**, not HQL:

~~~sql
SELECT o.id,
       picked.id AS line_id,
       picked.product_name,
       picked.amount
FROM purchase_orders AS o
LEFT JOIN LATERAL (
    SELECT li.id,
           li.product_name,
           li.quantity * li.unit_price AS amount
    FROM order_lines AS li
    WHERE li.order_id = o.id
    ORDER BY li.quantity * li.unit_price DESC, li.id ASC
    LIMIT 1
) AS picked ON TRUE
ORDER BY o.id;
~~~

The lateral subquery references `o.id`. `ON TRUE` completes the SQL `LEFT JOIN` clause since correlation occurs inside the subquery. When writing HQL `from o.lines li`, Hibernate supplies the appropriate FK condition.

### 11.2. SQL Server Uses `APPLY`

In SQL Server, the equivalent query is written:

~~~sql
SELECT o.id, picked.id AS line_id, picked.amount
FROM purchase_orders AS o
OUTER APPLY (
    SELECT TOP (1)
           li.id,
           li.quantity * li.unit_price AS amount
    FROM order_lines AS li
    WHERE li.order_id = o.id
    ORDER BY li.quantity * li.unit_price DESC, li.id
) AS picked
ORDER BY o.id;
~~~

- `OUTER APPLY` generally matches parent-preserving `LEFT JOIN LATERAL` semantics.
- `CROSS APPLY` generally matches inner lateral semantics.
- `TOP (1)` is SQL Server syntax in this example; do not write it inside HQL subqueries.
- How Hibernate translates SQL depends on dialect and version; never treat an illustrative SQL snippet as guaranteed Hibernate output.

### 11.3. Dialects, Versions, and Emulation

Not every database supports native `LATERAL` or `APPLY` with identical syntax and constraints. Hibernate can emulate lateral for some unsupported databases/shapes, yet HQL documentation warns that emulation can be **inefficient** and **does not support all query shapes**.

For each project, verify:

- Hibernate ORM major/minor version.
- The actual Dialect Hibernate uses.
- Database engine and version.
- Presence of `ORDER BY`/`LIMIT` inside the correlated subquery.
- Join type (inner/left), correlation depth, grouping, and projection.
- Generated SQL, row counts, indexes, and execution plan.

Never assume "if HQL parses, every DB executes it efficiently." A query can parse cleanly and still be rejected by the DB, or run poorly.

## 12. Alternatives When `LATERAL` Cannot Be Used

Not every problem requires a lateral join. If the database/dialect lacks support or translated SQL is slow, consider aggregates, correlated subqueries, derived tables with window functions, CTEs, two queries, or native SQL.

### 12.1. Need Only a `MAX` Value: `GROUP BY` or Scalar Subquery

If you only need "the highest unit price per order" without the winning line's ID and product name:

~~~sql
select o.id, max(li.unitPrice)
from PurchaseOrder o
left join o.lines li
group by o.id
order by o.id
~~~

Or:

~~~sql
select o.id,
       (select max(li.unitPrice)
        from OrderLine li
        where li.order = o)
from PurchaseOrder o
~~~

Neither query requires lateral. For orders without lines, `max` is null. When you also need the name and ID **of the exact line achieving the maximum**, knowing `max` alone is insufficient; define tie semantics and pick another technique.

### 12.2. Need Only an Existence Check: `EXISTS`

~~~sql
select o.id
from PurchaseOrder o
where exists (
    select 1
    from OrderLine li
    where li.order = o
      and li.quantity >= :minimumQuantity
)
~~~

`exists` directly expresses yes/no checks instead of building a derived/lateral table merely to test child presence.

### 12.3. Window Functions and Derived Joins: Top-1 per Order

Hibernate HQL 6.6 supports window expressions like `row_number() over (...)`. You can number lines per order and join rank 1:

~~~sql
select o.id, ranked.lineId, ranked.name, ranked.amount
from PurchaseOrder o
left join (
    select li.order.id as orderId,
           li.id as lineId,
           li.productName as name,
           li.quantity * li.unitPrice as amount,
           row_number() over (
               partition by li.order.id
               order by li.quantity * li.unitPrice desc, li.id asc
           ) as rn
    from OrderLine li
) ranked
    on ranked.orderId = o.id and ranked.rn = 1
order by o.id
~~~

This uses an **uncorrelated derived join**. Correlation happens in the outer `on` clause while the subquery numbers all lines. `left join` keeps empty orders.

For top-3, change to `ranked.rn <= 3`. To keep **all tied lines**, consider `rank` or `dense_rank` with clear tie semantics; `row_number` always assigns unique integers per row.

Compared to lateral, a window query can let the database run one large partition pass instead of repeated index seeks, yet it may also require sorting many rows in memory. Do not assume windows are always faster; measure plans and data volumes.

### 12.4. CTEs: Naming an Aggregated Table

Modern Hibernate HQL supports Common Table Expressions:

~~~sql
with revenueByCustomer as (
    select o.customerId as customerId,
           sum(li.quantity * li.unitPrice) as revenue
    from PurchaseOrder o
    join o.lines li
    where o.status = :status
    group by o.customerId
)
select r.customerId, r.revenue
from revenueByCustomer r
where r.revenue >= :minimum
order by r.revenue desc, r.customerId
~~~

A CTE is essentially a named subquery breaking complex queries into meaningful blocks. HQL CTE capabilities and limits depend on version/dialect. Never assume a CTE is guaranteed to be materialized by the DB or faster than a derived root; the optimizer may inline it.

An uncorrelated CTE by itself does not solve "top-1 row per parent" without `row_number`, aggregation, or another mechanism.

### 12.5. Two Queries Merged in Java

A straightforward strategy for small pages:

1. Query one page of `PurchaseOrder` IDs with a stable sort.
2. Query all `OrderLine`s for those IDs ordered by `orderId, amount desc, lineId`.
3. Take at most N lines per group in Java.
4. Assemble DTOs.

This avoids lateral, is easy to maintain, and works across providers. However, the child query can load huge row counts if each parent has thousands of lines, so evaluate memory/network usage and page size limits.

### 12.6. Native SQL When Database-Specific Features Are Needed

If an app targets only PostgreSQL and wants tuned SQL `LATERAL`, native SQL can be justified. If targeting only SQL Server, `APPLY` can be justified too. Use physical table/column names and explicit result mappings; never pass native SQL strings to HQL `createSelectionQuery()`.

A DB dependency is an architectural choice, not a bug. What matters is documenting and testing compatible versions.

## 13. Data Types and Aliases on Derived Tables

### 13.1. Projection Aliases Are the Derived Table's "Columns"

~~~sql
select d.customerId, d.total
from (
    select o.customerId as customerId,
           sum(li.quantity * li.unitPrice) as total
    from PurchaseOrder o
    join o.lines li
    group by o.customerId
) d
~~~

The outer query accesses `d.customerId` and `d.total` because the inner query declared those aliases. Do not expect an unaliased `sum(...)` expression to automatically expose the name `total`.

### 13.2. Inner Aliases Do Not Leak Outward

Scope error example:

~~~sql
select li.productName
from PurchaseOrder o
left join lateral (
    select li.productName as productName
    from o.lines li
    order by li.id
    limit 1
) picked
~~~

`li` exists only inside the lateral subquery. The outer `SELECT` must use `picked.productName`.

### 13.3. HQL Uses Properties, Not Physical Column Names

If the entity field is `productName` and the DB column is `product_name`, write `li.productName` in HQL. Mapping to `product_name` is handled by Hibernate's dialect/mapping. Use DB column names only in native SQL.

### 13.4. `NULL`s from `LEFT JOIN`

After `left join lateral`, right-side fields can be null. Therefore:

- Use reference types like `Long`/`BigDecimal` for nullable fields in record DTOs.
- Never use primitive `long` for right-side IDs.
- Avoid `where picked.amount > ...` if parents without children must be preserved.
- Use `coalesce(picked.amount, 0)` only when 0 accurately reflects business meaning.
- If you must distinguish "no child" from "child with amount 0," keep `picked.lineId` and check it for null.

### 13.5. Parameter Binding

`:status`, `:minimum`, and `:pageIds` are value parameters. Bind via `setParameter`/`setParameterList` per API/version. Never concatenate user input into HQL, even deep inside derived/lateral subqueries.

Dynamic sort fields cannot be parameterized as column names; only interpolate attribute names from an application allowlist.

## 14. Pagination, Fetch Joins, and Persistence Context

`limit 2` inside lateral means at most 2 children **per** parent, whereas `setMaxResults(20)` on the outer `SelectionQuery` limits **20 result rows**. If every `Order` has 2 children, 20 output rows cover only 10 `Order` IDs.

Thus, for paginated order-list APIs with top-N lines, usually:

1. Paginate parent IDs/summaries first using deterministic `order by` and a tie-breaker.
2. Execute the lateral query for `where o.id in :pageIds`.
3. Group by parent IDs and restore the initial page ordering.

A DTO query does not load managed `OrderLine` entities, reducing lazy-loading/N+1 risk at the ORM layer. However, if the service loops over DTOs and calls a repository per DTO afterward, application-level N+1 still occurs.

**Do not use `join fetch` inside a subquery** trying to "optimize": fetch joins belong to entity graphs with an appropriate owner; HQL docs disallow fetch joins in subqueries. For scalar DTO projections, ordinary joins suffice.

If an output DTO embeds a `PurchaseOrder` entity instead of just its ID, that entity can still be managed in the persistence context. Lateral queries do not automatically make everything read-only or detached.

## 15. Performance: A Single SQL Statement Can Still Be Expensive

Lateral does not necessarily cause N+1 SQL round-trips from the application: Hibernate can emit **one SQL statement** for all orders. Yet the database may perform correlated seeks/scans/sorts for every parent row in the execution plan.

Distinguish:

- **Application/ORM N+1:** 1 parent `SELECT` followed by N child `SELECT`s from lazy loading or repository loops.
- **In-database correlated work:** one SQL statement performing nested-loop index lookups across many parents.

Reducing round-trips helps, but does not guarantee an optimal query.

### 15.1. Metrics to Watch

- Root row count and child-count distribution.
- Output row count after lateral.
- Indexes on `order_lines.order_id` and sort expressions.
- Sort/temp memory cost, nested loops, repeated index scans.
- Generated SQL: native `LATERAL`/`APPLY` or emulation?
- Round-trips, DB execution time, and DTO mapping time.
- Outer pagination/count queries and read consistency between two reads.

### 15.2. Workload-Driven Indexes

~~~sql
CREATE INDEX idx_order_lines_order_id
ON order_lines(order_id);
~~~

When frequently sorting by `quantity * unit_price`, consider an expression index or generated computed column `line_amount` on supporting DBs. Do not assume an index on `quantity` alone accelerates sorting by its product with `unitPrice`. Balance new indexes against write cost and table size.

### 15.3. Derived Roots Are Not Guaranteed Materialized Temp Tables

The database optimizer can inline derived tables, push predicates down, or materialize results. CTEs face similar optimizer choices depending on the DB. Parentheses in HQL do not dictate the physical plan. Use `EXPLAIN` and benchmark on production-like data.

## 16. Version Scope, JPQL Compliance, and Dialects

### 16.1. Hibernate 5, Hibernate 6, and Hibernate 7

Do not assume code using derived roots/lateral from Hibernate 6.6 docs runs unchanged on Hibernate 5. The query language evolved across versions and can change syntax, parser checks, semantic validation, or SQL translation.

| Environment | What to verify |
|---|---|
| Hibernate 5.x | Available HQL features in your exact version; consider native SQL if missing |
| Hibernate 6.6 | Officially documents derived roots, subqueries in joins, and lateral joins |
| Hibernate 7.x+ | Read version-matched HQL and migration guides; do not assume identical overloads/dialects |
| Non-Hibernate JPA providers | HQL extensions are not supported by default |
| DBs lacking native `LATERAL`/`APPLY` | Hibernate may emulate, yet not all shapes are covered or optimal |

### 16.2. HQL Extensions Do Not Automatically Become Portable JPQL

Example setting:

~~~properties
hibernate.jpa.compliance.query=true
~~~

When strict JPQL compliance is enabled, non-standard HQL features may be rejected. Derived roots and lateral joins must be treated as Hibernate-specific features. Switching Java interfaces between `SelectionQuery` and `TypedQuery` does not make syntax portable.

If portability across JPA providers is essential, consider standard JPQL aggregates/`EXISTS`/scalar subqueries, or isolate HQL-specific logic behind a query adapter.

### 16.3. Isolating the Failing Layer

~~~text
Java source / HQL string
      |
      v
Hibernate parser + semantic model
  aliases / correlation / projection types
      |
      v
SQL AST + Dialect
  native LATERAL / APPLY / emulation
      |
      v
JDBC -> Database
  SQL syntax / execution plan / indexes
      |
      v
Tuple / DTO result
~~~

If the HQL parser rejects `lateral`, that is a different issue from generated SQL being rejected by the DB. If the query returns accurate results slowly, inspect the execution plan and row counts rather than tweaking HQL keywords blindly.

## 17. Testing Against the Target Database

Because Hibernate translates/emulates lateral differently per dialect, integration tests are essential whenever an app depends on query results and performance. Mocked repository unit tests verify neither SQL dialects nor optimizers.

### 17.1. Minimal Dataset

- Order A with three lines totaling 100, 400, 250.
- Order B with no lines.
- Order C with one line totaling 50.
- Order D with two equal-amount lines having distinct IDs.
- Mix of `PAID`/`DRAFT` orders to test filtering.
- An order with many lines to observe sorting cost.

### 17.2. Cases to Verify

| Case | Expected logical outcome |
|---|---|
| Inner lateral top-1 | Order B omitted |
| Left lateral top-1 | Order B included, child fields null |
| Left lateral top-2 | Order A yields at most two output rows |
| `ORDER BY` with ID tie-breaker | Order D produces deterministic choice |
| Derived join with per-order sum | Order B has null sum when ungrouped |
| Derived join with global `limit 1` | Only one child across the whole set, not top-1 per order |
| Child condition in outer `WHERE` | Drops orders with no lines |
| Predicate in `ON` | Preserves orders with null child |
| Outer limit top-2 | Limits output rows, not order count |

Run tests inside clear transactions using committed fixture data so results are not skewed by stale persistence context state.

### 17.3. Simple Repository Example

~~~java
@Repository
public class HibernateOrderHighlightsReader {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<OrderTopLine> findTopLines(OrderStatus status) {
        Session session = entityManager.unwrap(Session.class);

        return session.createSelectionQuery(
            """
            select new com.example.orders.OrderTopLine(
                o.id, best.lineId, best.productName, best.lineAmount
            )
            from PurchaseOrder o
            left join lateral (
                select li.id as lineId,
                       li.productName as productName,
                       li.quantity * li.unitPrice as lineAmount
                from o.lines li
                order by li.quantity * li.unitPrice desc, li.id
                limit 1
            ) best
            where o.status = :status
            order by o.id
            """,
            OrderTopLine.class
        ).setParameter("status", status)
         .getResultList();
    }
}
~~~

This sample requires imports for `jakarta.persistence.EntityManager`, `PersistenceContext`, `org.hibernate.Session`, and Spring annotations. It assumes Spring configures Hibernate and a transaction manager. Do not close a `Session` unwrapped from a Spring-managed `EntityManager`.

`@Transactional(readOnly = true)` is a framework hint/optimization, not a DB-level guarantee prohibiting writes.

### 17.4. Observing SQL and Execution Plans

In your test environment:

1. Enable SQL logging matching your Hibernate version.
2. Inspect whether generated SQL uses `LATERAL`, `APPLY`, or emulation.
3. Check SQL statement count, row counts, and selected columns.
4. Run `EXPLAIN` or the target DB's execution plan tool.
5. Compare lateral against window/CTE/aggregate queries on representative datasets.
6. Never log sensitive bind values to production logs without data protection policies.

Do not cite benchmarks from a non-production in-memory DB to claim capability or performance on deployed PostgreSQL or SQL Server.

## 18. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| HQL parser rejects `lateral` | Hibernate version or strict JPQL compliance | Check HQL guide/version/config |
| Derived root reports correlation error | `FROM` subquery references outer alias | Switch to lateral or rewrite |
| Derived table lacks `total` | Projection missing alias | Add `sum(...) as total` |
| Outer `SELECT` rejects `li.id` | `li` is an inner alias | Use projection alias `picked.lineId` |
| Lateral fails to see outer alias | Alias declared afterward or out of scope | Declare root before lateral |
| Top-1 returns match for only one parent | Derived join with global `LIMIT 1` | Use correlated lateral or window |
| Empty parents disappear | Inner lateral or outer `WHERE` drops nulls | Use left lateral and proper predicates |
| Top-1 changes across runs | Missing tie-breaker | Add `li.id` to `ORDER BY` |
| Top-2 emits duplicate order IDs | Multiple output rows per parent | Flat DTO and group cleanly |
| Pagination returns fewer parents | Limiting outer result rows | Paginate parent IDs first |
| Works on Postgres, fails on another DB | Dialect emulation/support | Check SQL, use fallback |
| Runs correctly yet slowly | Repeated scans/sorts, missing index, emulation | `EXPLAIN`, index, window alternative |
| DTO constructor mismatch | Projection types/order/nullability mismatch | Align constructor and aliases |
| HQL uses `order_id` wrongly | SQL column name instead of Java attribute | Use `li.order.id` |
| Native SQL Server fails on Postgres | `TOP/APPLY` differs from `LIMIT/LATERAL` | Use DB-appropriate SQL or HQL dialect |
| Page count mismatches | Top-N join multiplies rows | Count parents separately |
| Parent with no lines renders fake child | Left join produces null-child row | Filter `lineId == null` when grouping |

## 19. Practice Exercises

### Exercise 1 — Derived Root

Write an HQL derived root summing revenue by `customerId` for `PAID` orders, then filtering customers whose revenue exceeds `:minimum`.

**Hint:** group by `o.customerId`, alias `customerId`/`revenue`, reference `sales.revenue` in the outer query.

### Exercise 2 — Invalid Correlation

~~~sql
from PurchaseOrder o,
(
    select max(li.unitPrice) as highest
    from OrderLine li
    where li.order = o
) d
~~~

**Question:** why is this not a valid derived root?

**Answer:** The `FROM` subquery references `o` from the outer root; derived roots must be uncorrelated. Use a scalar subquery or lateral instead.

### Exercise 3 — Global `LIMIT`

An independent derived join uses `order by li.unitPrice desc limit 1`.

**Question:** does it select top-1 per order?

**Answer:** No. It picks one global row inside the subquery before joining.

### Exercise 4 — Preserving Parents

An `Order` without lines must still appear.

**Question:** which lateral join type should be used?

**Answer:** `left join lateral`; child fields in the DTO must allow null.

### Exercise 5 — Top-2 and Pagination

Lateral uses `limit 2`, outer query sets `setMaxResults(20)`.

**Question:** is the API guaranteed to return 20 orders?

**Answer:** No. 20 caps output rows, and each `Order` can occupy multiple rows.

### Exercise 6 — Tie-Breaker

Two `OrderLine` rows have identical line amounts.

**Question:** will `order by amount desc limit 1` always pick the same `lineId`?

**Answer:** No guarantee. Add a deterministic key such as `li.id asc`.

### Exercise 7 — `ON` vs. `WHERE`

A left lateral query adds `where picked.amount > :minimum`.

**Question:** why are `Order`s without lines dropped?

**Answer:** `WHERE` fails on null values; consider placing the predicate in `ON` or handling nulls per business rules.

### Exercise 8 — Strict JPQL

The application enables `hibernate.jpa.compliance.query=true`.

**Question:** can you rely on `left join lateral` by default?

**Direction:** No. `LATERAL` is an HQL extension; check compliance settings and feature support.

### Exercise 9 — Only `MAX` Needed

A dashboard needs only the highest unit price per `Order`.

**Question:** is lateral the only option?

**Answer:** No. `max` + `group by` or a scalar correlated subquery is simpler.

### Exercise 10 — Window Alternative

A DB lacks support for the desired lateral shape yet supports window functions.

**Question:** how do you pick top-1 per order?

**Direction:** derived join with `row_number() over(partition by orderId order by amount desc, lineId)` and filter `rn = 1` in `ON`.

### Exercise 11 — Cross-Dialect SQL

A developer copies PostgreSQL `LEFT JOIN LATERAL` SQL to SQL Server.

**Question:** what are the alternatives?

**Direction:** `OUTER APPLY`/`CROSS APPLY` for native SQL Server, or let the Hibernate dialect translate HQL if supported.

### Exercise 12 — Slow Plan

A lateral top-1 query slows down at 100,000 orders.

**Question:** what should you inspect before switching to a window query?

**Direction:** FK index, expression sort, generated/emulated SQL, parent-child cardinality, execution plan, memory, and latency on the real DB.

## 20. Summary

Three key forms:

| Form | Can correlate to preceding `FROM` root? | Best suited for |
|---|---|---|
| **Derived root** | No | An independent aggregated intermediate table filtered/sorted by an outer query |
| **Non-lateral derived join** | Not inside subquery; linked via `ON` | Joining key-aggregated data to a parent |
| **Lateral join** | Yes, to previously declared roots/aliases | Top-N per parent, correlated row results |

Points to remember:

- Derived roots must be **uncorrelated**; lateral allows subqueries to correlate with the left side.
- `limit 1` inside an independent derived query is **global top-1**, not top-1 per parent.
- Inner lateral excludes parents without children; left lateral keeps parents with null child fields.
- Projection aliases inside the subquery define which fields the outer query can access.
- HQL lateral is a Hibernate extension, not automatically portable JPQL.
- Hibernate can translate or emulate per dialect, yet does not guarantee all shapes are supported or optimal.
- For `MAX`/`EXISTS`, aggregates and scalar subqueries are usually simpler.
- For top-N, compare lateral, windows, derived joins/CTEs, and two-step paged queries.
- Pagination, tie-breakers, nullability, type mapping, and execution plans all matter.

Guiding question: **"Is this subquery computed once over the dataset, or must it reference each parent row being processed?"** If independent, consider derived roots/joins; if parent-dependent, lateral can be the right tool within supported bounds.

### Official References

- [Hibernate ORM 6.6 — A Guide to Hibernate Query Language](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/) — derived roots, subqueries in joins, lateral, window functions, and CTEs.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — HQL, fetching, and query execution.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — select guides/Javadoc matching your version.
- [SelectionQuery API — Hibernate 6.6](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/SelectionQuery.html) — typed selection queries.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — portable JPQL boundaries.
- [PostgreSQL — Table Expressions](https://www.postgresql.org/docs/current/queries-table-expressions.html) — SQL `LATERAL`.
- [Microsoft SQL Server — FROM/APPLY](https://learn.microsoft.com/en-us/sql/t-sql/queries/from-transact-sql) — `CROSS APPLY` and `OUTER APPLY`.

> In implementation, cross-check your Hibernate major/minor version, dialect, database engine/version, and actual generated SQL. Test on the target database before relying on an HQL lateral/derived query in critical business logic.
