# Correlating Subqueries with Outer Query Data

## 1. What Problem Do Correlated Subqueries Solve?

In JPQL (*Jakarta Persistence Query Language*), a **subquery** is a query placed inside the condition of another query. Some subqueries operate independently; others need to **use data from each row currently evaluated by the outer query**. The latter is called a **correlated subquery**.

Business example: **Fetch customers who have at least one successfully paid order**.

A clear JPQL expression is:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
ORDER BY c.id
```

The decisive part lies in:

```jpql
o.customer = c
```

- `o` is the identification variable for `PurchaseOrder` **inside** the subquery.
- `c` is the identification variable for `Customer` **in the outer query**.
- The subquery references `c`, and is therefore correlated with the Customer row being evaluated.
- `EXISTS` evaluates to true when **at least one** Order exists matching that exact Customer.

Logically viewed:

```text
Iterate over each Customer c in outer query:
    Does there exist a PurchaseOrder o such that:
       o.customer = c
       and o.status = PAID?

    If YES: select Customer c.
    If NO:  exclude Customer c.
```

This is a very common pattern in JPA's **Advanced JPQL** chapter. It arises whenever you need to:

- Check the **existence** or **non-existence** of related data.
- Compare each entity against the **count**, **maximum**, **minimum**, or **average of the group it belongs to**.
- Filter records lacking a matching relationship (*anti-join*).
- Find entities achieving **extremum values within each group**.
- Express conditions like **"every related element satisfies"**, **"at least one element satisfies"**, or **"no element violates"**.
- Avoid outer-query row multiplication caused by collection `JOIN`s, especially with pagination.

This lesson focuses on **linking data between two query scopes**: how to reference outer aliases, alias scope rules, `EXISTS`/`NOT EXISTS`/`IN`/scalar comparisons, using Criteria API `correlate`, and choosing expressions that are both accurate and performant.

## 2. Distinguishing Independent and Correlated Subqueries

### 2.1. Independent (Uncorrelated) Subquery

Suppose you need products priced higher than the average of **the entire catalog**:

```jpql
SELECT p
FROM Product p
WHERE p.price > (
    SELECT AVG(p2.price)
    FROM Product p2
)
```

The subquery:

```jpql
SELECT AVG(p2.price) FROM Product p2
```

does not reference outer `p`, so its result **does not depend on any specific Product**. This is an uncorrelated subquery.

In JPQL, `AVG` returns an appropriate numeric type (`Double` for the aggregate result under standard rules), even when the source field is `BigDecimal`. When using aggregates in monetary calculations, proactively evaluate precision and data types.

### 2.2. Correlated Subquery

Requirement changes: fetch products priced higher than **the average price of products within their own category**.

```jpql
SELECT p
FROM Product p
WHERE p.price > (
    SELECT AVG(p2.price)
    FROM Product p2
    WHERE p2.category = p.category
)
```

The subquery depends on `p.category` of the outer Product being evaluated. Products in different categories can be compared against different averages.

```text
Product P1, category = Keyboards
    -> compute AVG(price) of Products in Keyboards

Product P2, category = Mice
    -> compute AVG(price) of Products in Mice

Product P3, category = Keyboards
    -> compare against same Keyboards group AVG
```

**This is a logical mental model**, not a claim that the database must execute a separate subquery per row. The SQL optimizer may transform a correlated subquery into a join/aggregate, use indexes, or pick another execution strategy.

### 2.3. Comparison Table

| Aspect | Uncorrelated Subquery | Correlated Subquery |
|---|---|---|
| References outer query alias? | No | **Yes** |
| Result depends on outer row? | Logically no | **Can depend on it** |
| Example | Compare price to catalog-wide AVG | Compare price to same-Category AVG |
| How scopes connect | Not needed | Condition such as `o.customer = c` |
| Typical use | Single shared threshold or value set | Existence, extremes, counts, per-group computation |
| SQL execution count | Decided by optimizer | Also decided by optimizer |

**Quick recognition rule:** If an alias defined only in the outer query appears inside the inner query, that is a direct sign of **correlation**.

## 3. Entity Model Used in This Lesson

We use a small sales system:

```text
Customer 1 -------- n PurchaseOrder 1 -------- n OrderLine
                         |                           |
                         | status, totalAmount        |
                         | placedAt                   |
                         v                           v
                       Customer                    Product
                                                   |
                                                   n
                                                   |
                                                   1
                                                 Category
```

Relationships at the Java level:

- `PurchaseOrder.customer`: `@ManyToOne` to Customer.
- `Customer.orders`: `@OneToMany(mappedBy = "customer")`.
- `OrderLine.order`: `@ManyToOne` to PurchaseOrder.
- `PurchaseOrder.lines`: `@OneToMany(mappedBy = "order")`.
- `OrderLine.product`: `@ManyToOne` to Product.
- `Product.category`: `@ManyToOne` to Category.

### 3.1. Customer Entity

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(name = "region_code", nullable = false)
    private String regionCode;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getRegionCode() { return regionCode; }
}
```

`Customer.orders` allows using collection paths when writing correlated Criteria API queries. JPQL examples can choose between navigating collections or directly comparing `PurchaseOrder.customer = c`.

### 3.2. Status Enum and Order Entity

```java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getPlacedAt() { return placedAt; }
}
```

### 3.3. Product, Category, and OrderLine

Key mappings (code snippets focus on fields used in queries):

```java
@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    protected Category() {}
}
```

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal price;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

In these three abbreviated snippets, import `jakarta.persistence.*` and `java.math.BigDecimal` as appropriate. Entities have no-arg constructors for JPA; business constructors/validation are unnecessary to understand JPQL and are omitted.

### 3.4. SQL Table Schema

```sql
-- Example schema in PostgreSQL syntax.
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    region_code VARCHAR(64) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(24) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    placed_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    category_id BIGINT REFERENCES categories(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

JPQL queries use **Java entity/attribute names** like `PurchaseOrder` and `o.customer`, not SQL table/column names like `purchase_orders` or `customer_id`. These tables help visualize how the provider translates relationships to SQL.

### 3.5. Sample Data for Reasoning

Suppose there are four Customers:

| Customer ID | Name | Region |
|---:|---|---|
| 1 | An | HCM |
| 2 | Bình | HCM |
| 3 | Chi | HN |
| 4 | Dũng | DN |

And Orders:

| Order ID | Customer ID | Status | Total amount |
|---:|---:|---|---:|
| 101 | 1 | PAID | 400000 |
| 102 | 1 | CANCELLED | 100000 |
| 103 | 2 | PAID | 800000 |
| 104 | 2 | PAID | 900000 |
| 105 | 4 | NEW | 300000 |

Customer **Chi** has no orders yet. This is hypothetical data for examples; timestamp and order line columns can be added in experiments.

## 4. Alias Scope: The Mechanism Creating Correlation

### 4.1. Outer Query Alias

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

- `c` is declared by `FROM Customer c` in the outer query.
- `o` is declared by `FROM PurchaseOrder o` in the subquery.
- Inside the subquery, references to `c` resolve from the **enclosing scope**.
- Conversely, `o` is only meaningful inside the subquery and cannot be used arbitrarily in the outer query's `SELECT`.

With multiple subquery levels, an alias can reference an appropriate enclosing scope. Still, give aliases **distinct and meaningful names** to avoid name *shadowing*.

### 4.2. A Correlation Predicate Must Match Business Logic

For example:

```jpql
WHERE o.customer = c
```

compares an entity association with the Customer alias. It can also be written by key:

```jpql
WHERE o.customer.id = c.id
```

if the keys serve as the corresponding identifiers. In many cases, **direct association comparison** expresses object-model relationships more clearly; the provider decides the necessary SQL/FKs. With `c` as the current entity, both conditions can express the same relationship, though generated SQL and null/identity edge cases should be checked against mappings.

Do not write only:

```jpql
WHERE o.status = :status
```

and treat it as a correlated query. If the subquery does not reference Customer, `EXISTS` evaluates true/false based on **all orders globally**, and the result can select **every Customer** whenever any matching Order exists in the system.

### 4.3. Incorrect Example: Missing Join Condition

```jpql
-- Wrong for the requirement "does each Customer have a PAID Order?".
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :paidStatus
)
```

If the database contains any PAID Order, the subquery returns at least one row for **every Customer**, including Chi and Dũng.

Fix:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
```

**The condition linking to the outer alias is the "correlation anchor".**

### 4.4. Reusing Identical Alias Names Causes Confusion

Avoid:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE ...
)
```

Reusing `o` in the subquery can shadow the outer alias, making it hard for readers to tell which field belongs to which record. Use `outerOrder` and `candidate`:

```jpql
SELECT outerOrder
FROM PurchaseOrder outerOrder
WHERE EXISTS (
    SELECT candidate.id
    FROM PurchaseOrder candidate
    WHERE candidate.customer = outerOrder.customer
      AND candidate.id <> outerOrder.id
)
```

This query finds Orders whose Customer also has at least one Order with a **different ID**.

## 5. `EXISTS`: At Least One Related Row Exists

### 5.1. Semantics

`EXISTS (subquery)` returns **true if the subquery produces at least one result row**, regardless of the selected value. Therefore examples commonly use:

```jpql
SELECT o.id
```

or:

```jpql
SELECT 1
```

in the subquery. The real condition resides in the subquery's `WHERE`.

Fetch Customers with a PAID Order:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
ORDER BY c.id
```

Using JPA:

```java
import jakarta.persistence.EntityManager;
import java.util.List;

List<Customer> customers = em.createQuery(
        "SELECT c FROM Customer c " +
        "WHERE EXISTS (" +
        "  SELECT o.id FROM PurchaseOrder o " +
        "  WHERE o.customer = c AND o.status = :status" +
        ") ORDER BY c.id",
        Customer.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

With the sample data, the result is **An (ID 1)** and **Bình (ID 2)**. Chi has no Orders; Dũng only has a NEW Order.

### 5.2. EXISTS vs JOIN When There Are Multiple Child Rows

Another way:

```jpql
SELECT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
```

If Bình has two PAID Orders, the JOIN can produce **two logical rows corresponding to Bình** before result processing. When selecting entities, the provider may apply identity management, yet you should not assume result lists and pagination always avoid duplication as desired.

Adding `DISTINCT`:

```jpql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
```

can resolve logical result duplicates, though it may incur SQL DISTINCT work. `EXISTS` directly expresses "is there at least one?", so it is usually preferable when **only verifying related conditions without needing Order columns**.

### 5.3. EXISTS Does Not Load All Orders

```jpql
SELECT c FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
)
```

is used to **filter Customers**, not return Orders as separate results. Therefore, do not equate it with fetch join or loading `c.orders`. After the query, accessing `c.getOrders()` on a LAZY collection can still fire additional SELECTs.

**Correlated subqueries serve filtering; fetching is a separate concern.**

### 5.4. EXISTS Within Multi-Branch Conditions

```jpql
SELECT c
FROM Customer c
WHERE c.regionCode = :region
  AND EXISTS (
      SELECT o.id
      FROM PurchaseOrder o
      WHERE o.customer = c
        AND o.status = :status
        AND o.totalAmount >= :minimum
  )
```

The query selects Customers **in a specific region** who have **at least one Order** that is both PAID and meets the minimum total amount. Both Order conditions sit **on the same alias `o`**, so they must both hold on the same Order.

This differs from:

```jpql
WHERE EXISTS (
    SELECT o1.id FROM PurchaseOrder o1
    WHERE o1.customer = c AND o1.status = :status
)
AND EXISTS (
    SELECT o2.id FROM PurchaseOrder o2
    WHERE o2.customer = c AND o2.totalAmount >= :minimum
)
```

The two-EXISTS form allows one Order to satisfy status while a **different** Order satisfies amount. That is a critical logical difference depending on whether business requirements state "**the same** related record" or "**two independent existence conditions**".

## 6. `NOT EXISTS`: No Matching Related Rows

### 6.1. Finding Customers Without Any PAID Orders

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
ORDER BY c.id
```

With `status = PAID`, the result is **Chi (ID 3)** and **Dũng (ID 4)**:

- Chi has no Orders.
- Dũng has a NEW Order, but no PAID Orders.
- An and Bình are excluded because they have at least one PAID Order.

`NOT EXISTS` expresses **no related element satisfies the condition**; it does not require the Customer to have zero Orders altogether.

### 6.2. Finding Customers Without Any Orders at All

Remove the status constraint:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

With the sample data, **only Chi** matches. Do not confuse "no PAID Orders" with "no Orders".

### 6.3. Anti-Join via LEFT JOIN

"No Orders at all" can be expressed using:

```jpql
SELECT c
FROM Customer c
LEFT JOIN c.orders o
WHERE o.id IS NULL
```

However, if filtering by a specific status, watch condition placement carefully. Writing:

```jpql
SELECT c
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status <> :paidStatus
```

is **not equivalent** to "no PAID Orders". A Customer having both a PAID Order and a CANCELLED Order still has a CANCELLED row satisfying `<>` and would be mistakenly selected.

`NOT EXISTS` keeping the condition inside the subquery is usually more accurate and readable:

```jpql
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
```

### 6.4. Using NOT EXISTS Instead of NOT IN When Nulls Exist

Suppose a subquery might return an ID set containing `NULL`. `x NOT IN (subquery)` is affected by three-valued logic and can unexpectedly return very few or zero rows. `NOT EXISTS` with an explicit correlation predicate usually avoids the "NULL in exclusion set" problem.

Example finding Customers without paid Orders:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c AND o.status = :paid
)
```

It directly checks for the presence of a matching Order row without building an ID set and negating membership.

However, `NOT EXISTS` may still require **null handling inside inner conditions** if the business treats null status as "not PAID" or "invalid". Do not treat `NOT EXISTS` as automatically solving every null issue.

## 7. Correlated Scalar Subqueries: Counting Related Rows

### 7.1. Finding Customers with at Least Two PAID Orders

Instead of asking only "at least one", we need to compute **count**:

```jpql
SELECT c
FROM Customer c
WHERE (
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
) >= :minimumCount
ORDER BY c.id
```

`COUNT` returns type `Long` in JPA. Binding:

```java
List<Customer> frequentCustomers = em.createQuery(
        "SELECT c FROM Customer c " +
        "WHERE (" +
        " SELECT COUNT(o) FROM PurchaseOrder o " +
        " WHERE o.customer = c AND o.status = :paid" +
        ") >= :minimumCount " +
        "ORDER BY c.id",
        Customer.class
    )
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("minimumCount", 2L)
    .getResultList();
```

With the sample data, **Bình** has two PAID Orders, whereas An has one and is excluded.

### 7.2. COUNT When There Are No Orders

If a Customer has no matching Orders, `COUNT(o)` in an ungrouped aggregate subquery returns **0**. Thus:

```jpql
WHERE (
    SELECT COUNT(o) FROM PurchaseOrder o
    WHERE o.customer = c
) = 0
```

can express "no Orders" just like `NOT EXISTS`.

However, when **only checking existence/non-existence**, `EXISTS`/`NOT EXISTS` usually conveys intent better and can give the optimizer a chance to stop searching after the first row. `COUNT` requires aggregation semantics; do not assume it is always as fast as EXISTS.

### 7.3. Exact and Threshold Conditions

You can use:

```jpql
-- Exactly three Orders:
WHERE (
    SELECT COUNT(o) FROM PurchaseOrder o
    WHERE o.customer = c
) = 3

-- More than five Orders:
WHERE (
    SELECT COUNT(o) FROM PurchaseOrder o
    WHERE o.customer = c
) > 5

-- No more than two Orders:
WHERE (
    SELECT COUNT(o) FROM PurchaseOrder o
    WHERE o.customer = c
) <= 2
```

Be explicit about whether you are **counting all Orders** or **only Orders matching a status/time window**. Every predicate inside the subquery affects the counted number.

### 7.4. COUNT with Many-to-Many or Multi-Level Joins

If the subquery joins additional collections:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.customer = c
```

each Order with multiple OrderLines can appear multiple times in the join result, so `COUNT(o)` counts **join rows**, not automatically unique Orders.

If unique Order count is needed:

```jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.customer = c
```

Or use a nested `EXISTS` to avoid multiplying Orders in the first place. **Place DISTINCT on the exact business entity**, not out of habit.

## 8. Finding Extremum Records Within Each Group

### 8.1. Fetching the Highest-Total Order for Each Customer

A classic correlated subquery pattern:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount = (
    SELECT MAX(o2.totalAmount)
    FROM PurchaseOrder o2
    WHERE o2.customer = o.customer
)
ORDER BY o.customer.id, o.id
```

Interpretation:

1. For each outer Order `o`, take its Customer.
2. Inside the subquery, find `MAX(totalAmount)` of **all Orders sharing that Customer**.
3. Select `o` if its total amount equals that maximum value.

With the sample data:

- An: Order 101 totaling 400000 is larger than 102 totaling 100000.
- Bình: Order 104 totaling 900000 is larger than 103 totaling 800000.
- Dũng: Order 105 totaling 300000 is the only Order.
- Chi has no Orders and does not appear in the outer query.

Result: **101, 104, 105**.

### 8.2. Ties: Multiple Rows Sharing the Maximum

If a Customer has two Orders tied for the largest total amount, `= MAX(...)` returns **both**, because both match the maximum.

That may be right if the business asks for "all Orders tied for highest". If the business requires **at most one Order per Customer**, establish a tie-breaker rule, such as the largest ID among Orders with maximum totalAmount.

One way to express this without scalar MAX is `NOT EXISTS` with dominance ordering:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT competitor.id
    FROM PurchaseOrder competitor
    WHERE competitor.customer = o.customer
      AND (
          competitor.totalAmount > o.totalAmount
          OR (
              competitor.totalAmount = o.totalAmount
              AND competitor.id > o.id
          )
      )
)
ORDER BY o.customer.id
```

It selects Orders where **no Order for the same Customer exists** with a larger amount, or equal amount and larger ID. With non-null `totalAmount` and unique IDs, every Customer with Orders gets exactly one result.

If totalAmount can be null, define null ranking rules explicitly; `>`/`=` with null do not yield TRUE. In the example mapping, totalAmount is declared `nullable=false`, preventing this case via data constraint.

### 8.3. Conditional Extremum

If you only want the largest PAID Order of each Customer:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :paid
  AND o.totalAmount = (
      SELECT MAX(o2.totalAmount)
      FROM PurchaseOrder o2
      WHERE o2.customer = o.customer
        AND o2.status = :paid
  )
```

**The same status condition must appear in both the outer query and the subquery.** If PAID is filtered only inside the subquery but not outside, a CANCELLED Order that happens to equal the PAID maximum could be selected.

### 8.4. MAX/MIN and Empty Groups

`MAX`/`MIN` over an empty set return null per aggregate semantics. Comparing:

```jpql
o.totalAmount = (SELECT MAX(...) ...)
```

with null does not yield TRUE. When the outer query iterates Order, each Order at least belongs to its own Customer's set if unfiltered; however, when the subquery has stricter filters, the group can be empty. Consider this explicitly.

## 9. Correlated Subqueries with Time and "Latest" Conditions

### 9.1. Fetching the Most Recent Orders per Customer

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.placedAt = (
    SELECT MAX(o2.placedAt)
    FROM PurchaseOrder o2
    WHERE o2.customer = o.customer
)
```

With identical timestamps, multiple Orders may be selected. If a single record is required, apply an ID tie-breaker or stable ordering key.

### 9.2. Fetching the Latest PAID Order Within a Time Window

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :paid
  AND o.placedAt >= :fromInclusive
  AND o.placedAt < :toExclusive
  AND NOT EXISTS (
      SELECT newer.id
      FROM PurchaseOrder newer
      WHERE newer.customer = o.customer
        AND newer.status = :paid
        AND newer.placedAt >= :fromInclusive
        AND newer.placedAt < :toExclusive
        AND (
            newer.placedAt > o.placedAt
            OR (
                newer.placedAt = o.placedAt
                AND newer.id > o.id
            )
        )
  )
```

This finds the "latest" PAID Order **within the exact time window** and uses ID to break ties.

Notes:

- `[fromInclusive, toExclusive)` is a half-open interval, usually well-suited to timestamp data.
- `Instant` represents an absolute instant; calendar date ranges should be converted per business timezone before passing parameters.
- Do not use `BETWEEN` with `23:59:59` as an end-of-day bound if the database stores sub-second precision.
- With many Orders, "latest per group" queries need execution plan inspection; native SQL/window functions may suit better depending on DBMS.

## 10. `IN` and Subqueries Linked to Outer Data

### 10.1. IN with a Correlated Subquery

`IN` checks whether a value belongs to a set returned by a subquery:

```jpql
SELECT c
FROM Customer c
WHERE c.id IN (
    SELECT o.customer.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

Here `o.customer = c` creates correlation. The query correctly serves "Customers with PAID Orders", though in this case `EXISTS` is clearer:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

When using `IN`, ensure **the left-hand expression type is compatible with the element type returned by the subquery**. For instance, `c.id` is `Long` and `SELECT o.customer.id` is also `Long`.

### 10.2. Multi-Row Subqueries vs Scalar Subqueries

- `IN (subquery)` accepts a multi-value set.
- `EXISTS (subquery)` only needs at least one row.
- Scalar expressions in comparisons like `= (SELECT MAX(...))` must return one well-defined scalar value.
- If you write `= (SELECT o.id ... )` and the subquery returns **multiple rows**, the database/provider throws an error because the scalar subquery is non-unique.

Choose `EXISTS` or `IN` when logic merely requires "one of the rows", instead of forcing a multi-row subquery into a scalar slot.

### 10.3. Do Not Mistake Correlated Aliases for Data Fetching

The subquery can reference `c`, yet it **is not populating the Customer's Order collection field**. It is strictly used to evaluate a condition. To read orders, use a separate Order query, DTO projection, or appropriate fetch plan.

## 11. `ALL`, `ANY`, and `SOME` with Subqueries

JPQL also offers quantifiers:

- `ALL (subquery)`: comparison condition must hold for **every** returned value.
- `ANY (subquery)` or `SOME (subquery)`: condition holds for **at least one** returned value.

Example: find Orders whose total amount exceeds **every other Order of the same Customer**:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > ALL (
    SELECT other.totalAmount
    FROM PurchaseOrder other
    WHERE other.customer = o.customer
      AND other.id <> o.id
)
```

Logical reading: Order `o` is larger than **all** remaining Orders of the Customer. If two Orders tie for maximum, both fail `> ALL` because neither is strictly greater than its equal competitor.

**Empty-set behavior is crucial:**

- For a Customer's **only** Order, the "other Orders" subquery is empty; `> ALL (empty set)` is true under quantifier logic.
- `> ANY (empty set)` is false because there is no element to witness it.
- When the result set contains nulls, three-valued logic can prevent the expression from evaluating to TRUE as expected.

Quantifiers express universal/existential rules concisely, though they can be hard to read. For "no violating row exists", `NOT EXISTS` is often more direct and easier to control around nulls.

## 12. Expressing "Every Element Satisfies"

### 12.1. Problem: All Orders of a Customer Are PAID

We want to select Customers such that **no Order exists that is not PAID**:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status <> :paid
)
```

Logic:

```text
"For every Order o of Customer c, status = PAID"

is equivalent to:

"There does not exist an Order o of Customer c with status != PAID"
```

This is *universal quantification through NOT EXISTS*.

### 12.2. The "Vacuous Truth" Issue

Customer **Chi** has no Orders, so **no Order violates the PAID condition**. Hence the `NOT EXISTS` query above **also selects Chi**.

That is not a JPQL bug; it is the logical consequence of "every element of the empty set satisfies the condition".

If the business actually intends:

> Select only Customers who **have at least one Order** and **all of whose Orders are PAID**,

you must add `EXISTS`:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT anyOrder.id
    FROM PurchaseOrder anyOrder
    WHERE anyOrder.customer = c
)
AND NOT EXISTS (
    SELECT invalidOrder.id
    FROM PurchaseOrder invalidOrder
    WHERE invalidOrder.customer = c
      AND invalidOrder.status <> :paid
)
```

With the sample data, **only Bình** qualifies: he has two Orders and both are PAID. An has CANCELLED; Dũng has NEW; Chi has no Orders.

### 12.3. Null Status Needs Explicit Definition

The example mapping specifies `status nullable=false`, so:

```jpql
invalidOrder.status <> :paid
```

is enough to detect non-PAID Orders when both values and parameters are non-null.

If a legacy schema permits null statuses and business rules consider null invalid, write:

```jpql
AND (
    invalidOrder.status <> :paid
    OR invalidOrder.status IS NULL
)
```

Omitting `IS NULL` makes `NULL <> PAID` evaluate to UNKNOWN, so a null-status Order might **not be treated as a violating row**, causing the Customer to be wrongly selected.

### 12.4. Proving No Violating Element Exists

General pattern:

```text
Every related item satisfies P(item)

⟺ NOT EXISTS (
       a related item where NOT P(item)
   )
```

In SQL/JPQL with NULLs, `NOT P` must be formulated accurately under three-valued logic. If property P involves nullable fields, add appropriate `IS NULL` checks per business rules.

## 13. Two-Level Correlation: "Customers Who Bought Every Required Product"

An advanced problem: given a set of required product IDs, find Customers **who purchased all products in that set** via PAID Orders.

This is *relational division*, expressible using two levels of `NOT EXISTS`:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT p.id
    FROM Product p
    WHERE p.id IN :requiredProductIds
      AND NOT EXISTS (
          SELECT l.id
          FROM OrderLine l
          JOIN l.order o
          WHERE o.customer = c
            AND o.status = :paid
            AND l.product = p
      )
)
```

Read from inside out:

1. For each Customer `c`, inspect each Product `p` in the required list.
2. Inner `NOT EXISTS` checks whether **the Customer has never had an order line buying Product p in a PAID Order**.
3. Outer `NOT EXISTS` requires **no required Product is missing**.
4. If no required product is missing, select the Customer.

`c` belongs to the outermost query scope; `p` belongs to the Product subquery scope; both are referenced inside the deepest OrderLine subquery.

### 13.1. Why Are Two Levels Required?

If you only write `EXISTS` for an OrderLine with Product in `:requiredProductIds`, a Customer only needs to buy **one product** from the list to match. Because the requirement is **all products**, you must check that **no required product is absent**.

### 13.2. Empty Required List

`p.id IN :requiredProductIds` with an empty collection does not have reliable portable behavior across providers/databases. Furthermore, logically "bought every product in the empty set" holds true for every Customer.

The service must decide explicitly:

- If the required set is empty and mathematical meaning applies: select all Customers (along with any other filters).
- If the API rejects empty sets: return a validation error.
- If the business wants only Customers who have placed Orders: add a separate EXISTS condition.

**Do not pass an empty collection to `IN` assuming the provider will apply your desired rule.**

### 13.3. Mind Data Type Consistency

`requiredProductIds` must contain elements type-compatible with `Product.id`, in this example `Collection<Long>`. `:paid` is `OrderStatus.PAID`, not arbitrarily a String `"PAID"` just because the database stores the enum as STRING.

## 14. Correlating with Multiple Conditions from the Outer Query

A subquery can reference **multiple attributes** of the outer alias, not just the ID:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT peer.id
    FROM PurchaseOrder peer
    WHERE peer.customer = o.customer
      AND peer.id <> o.id
      AND peer.placedAt > o.placedAt
      AND peer.totalAmount > o.totalAmount
)
```

This query finds Orders `o` for which another Order by the same Customer **was placed later and had a larger total amount**.

You cannot replace this condition with "Customer has some other Order" if business logic demands comparing both time and amount against **the same `peer` Order**.

Example correlating alongside a scalar filter from the outer query:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.placedAt >= :start
      AND o.placedAt < :end
)
AND c.regionCode IN :regions
```

`c.regionCode` is a separate filter on the outer query, while the time condition sits in the subquery. Place predicates on the scope they describe, and keep multiple conditions on a single related record bound to the same alias when meaning "the same row".

## 15. Where Does JPQL Allow Subqueries?

### 15.1. Portable Locations: WHERE and HAVING

In standard JPQL, **subqueries are supported in `WHERE` and `HAVING` clauses**.

`WHERE` example:

```jpql
SELECT c FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
)
```

`HAVING` example, comparing Customer counts per region against a threshold via subquery:

```jpql
SELECT c.regionCode, COUNT(c)
FROM Customer c
GROUP BY c.regionCode
HAVING COUNT(c) > (
    SELECT COUNT(otherCustomer)
    FROM Customer otherCustomer
    WHERE otherCustomer.regionCode = :comparisonRegion
)
```

The second example has a subquery in HAVING that is uncorrelated with the outer group; correlation by group attributes can be added where expressions match. More importantly, **placement** in HAVING is supported.

### 15.2. Do Not Assume Subqueries in FROM Are Standard JPQL

Many SQL users write:

```sql
SELECT t.customer_id
FROM (
    SELECT customer_id, COUNT(*) AS order_count
    FROM purchase_orders
    GROUP BY customer_id
) t
WHERE t.order_count > 3;
```

This is a SQL derived table in `FROM`, **not portable JPQL syntax**. In JPQL, you can use a correlated scalar subquery:

```jpql
SELECT c
FROM Customer c
WHERE (
    SELECT COUNT(o) FROM PurchaseOrder o
    WHERE o.customer = c
) > 3
```

If `FROM (subquery)`, lateral joins, CTEs, or window functions are needed, native SQL or provider-specific utilities may be required. Do not claim one ORM's extension is a standard feature of every JPA implementation.

### 15.3. Subqueries in SELECT

Some providers support subqueries in `SELECT` as a language extension, but do not treat that as portable JPQL. If you want to return Customers alongside total Order counts as a DTO, you can use a suitable `LEFT JOIN ... GROUP BY` query:

```jpql
SELECT c.id, c.fullName, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id, c.fullName
```

Consider pagination, constructor projections, and GROUP BY rules per data type/provider. If a projection needs overly complex computations, native SQL or multiple dedicated queries may be clearer.

## 16. How Correlated Subquery Logic Translates to SQL

### 16.1. JPQL Using Associations

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

A logically equivalent SQL query:

```sql
SELECT c.*
FROM customers c
WHERE EXISTS (
    SELECT 1
    FROM purchase_orders o
    WHERE o.customer_id = c.id
      AND o.status = ?
);
```

JPQL links via **`o.customer = c`**; SQL uses foreign key `o.customer_id = c.id`. The provider chooses the actual SQL per mapping and dialect, which may vary in aliases, parameters, joins, or SELECT columns.

### 16.2. Correlation Is Logical, Not "DB Runs N Queries"

Looking at:

```text
for each Customer c:
    run subquery for c
```

is a **semantic** mental model. The database can:

- Use semi-join/anti-join to evaluate EXISTS/NOT EXISTS.
- Use index `purchase_orders(customer_id, status)`.
- *Decorrelate* the expression into joins/aggregates.
- Use nested-loop, hash join, or another strategy.
- Execute the subquery iteratively per outer row if the optimizer chooses to.

**A correlated subquery inside one JPQL query does not automatically equal an N+1 JDBC query problem.** N+1 usually refers to the ORM loading LAZY relations via separate SQL statements after the root query. Still, a correlated subquery can be **CPU/IO expensive** without indexes or if the database fails to optimize it; always measure in practice.

### 16.3. EXISTS vs JOIN: Pros and Cons

| Goal | `EXISTS` | `JOIN` |
|---|---|---|
| Only asking whether related rows exist | Very natural | May need DISTINCT if 1-to-n |
| Need columns/attributes of related entity in result | Does not return them directly | More suitable |
| Want to avoid root multiplication from multiple children | Semantic advantage | Must handle multiplicity |
| Filter by multiple conditions on the same child | Place inside one subquery | Place on same join alias |
| Read/fetch entire collection | Not what EXISTS does | Can use fetch join when appropriate |
| Speed | Depends on optimizer/data/indexes | Also depends on optimizer/data/indexes |

There is no absolute rule that "EXISTS is always faster than JOIN" or vice versa. On a given DBMS, the optimizer may compile both into nearly identical plans.

## 17. Indexes and Performance

### 17.1. Indexes for Join and Filter Conditions

With:

```jpql
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

the relevant SQL columns are `purchase_orders.customer_id` and `purchase_orders.status`. An index worth considering:

```sql
CREATE INDEX ix_purchase_orders_customer_status
    ON purchase_orders (customer_id, status);
```

This index helps look up Orders of a Customer by status. If workloads mostly filter status first, selectivity and real plans may lead to a different index. **Do not blindly create indexes for every column combination**; measure.

### 17.2. Indexes for Extremes and Time

For "Latest Order of each Customer":

```sql
CREATE INDEX ix_orders_customer_placed_at
    ON purchase_orders (customer_id, placed_at);
```

If the query breaks ties by ID, consider an index including ID per database capabilities. For "Largest Order by total amount", index `(customer_id, total_amount)` can be helpful.

Column order in a composite index affects filtering and sorting. Check `EXPLAIN`/execution plans on your DBMS rather than following mechanical rules.

### 17.3. When Correlated COUNT or MAX Is Very Expensive

If the outer query scans millions of Customers and each has many Orders, a correlated `COUNT` can produce a costly plan if indexes/optimizer support are lacking. You can compare it with:

```jpql
SELECT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
GROUP BY c
HAVING COUNT(o) >= :minimumCount
```

This is an alternative formulation, though `GROUP BY c` can be implemented differently across providers/databases; for portability/control, group by ID and needed fields or use dedicated projections.

Note that inner `JOIN` excludes Customers with zero Orders; that matches `COUNT >= 1` but is not equivalent when filtering `COUNT = 0`.

### 17.4. Observing SQL and Benchmarking

When optimizing, you should:

1. Enable SQL logging in a suitable dev/test environment.
2. Observe the actual SQL emitted by the ORM along with parameters.
3. Inspect the database execution plan.
4. Measure against realistic data distributions: Customer counts, Orders/Customer, statuses, selectivity.
5. Measure both the root query and subsequent LAZY association accesses.
6. Compare `EXISTS`/`JOIN`/`GROUP BY`/native SQL when specific performance needs arise.
7. Check the impact of pagination and stable ordering.

Optimization should rest on **actual data-access costs**, not JPQL line count.

## 18. Criteria API: Building Correlated Subqueries in Java

String-based JPQL is convenient for static queries. When filters are dynamically assembled, the JPA Criteria API lets you construct the query structure and use **`Subquery.correlate(...)`** to explicitly bind correlation between the subquery and outer sources.

### 18.1. Explicit Correlation from Root

Entity `Customer` has:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

We want Customers with at least one PAID Order:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Subquery;
import java.util.List;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> query =
    cb.createQuery(Customer.class);

Root<Customer> customer = query.from(Customer.class);

// Correlated subquery: select a constant when a matching Order exists.
Subquery<Integer> subquery = query.subquery(Integer.class);

// Create a root correlated with Customer in the outer query.
Root<Customer> correlatedCustomer =
    subquery.correlate(customer);

Join<Customer, PurchaseOrder> order =
    correlatedCustomer.join("orders");

subquery.select(cb.literal(1))
    .where(cb.equal(
        order.get("status"),
        OrderStatus.PAID
    ));

query.select(customer)
    .where(cb.exists(subquery))
    .orderBy(cb.asc(customer.get("id")));

List<Customer> result =
    em.createQuery(query).getResultList();
```

Meaning:

- `query.from(Customer.class)` creates the outer query root.
- `query.subquery(Integer.class)` creates a subquery selecting `Integer`.
- `subquery.correlate(customer)` creates a correlated source from the outer Customer root.
- `correlatedCustomer.join("orders")` traverses that exact Customer's Orders.
- `cb.exists(subquery)` checks whether the subquery yields matching rows.
- `OrderStatus.PAID` is compared against the Java enum property; the provider handles enum mapping.

This expresses the relationship via the object model and leverages `Customer.orders`. It does not require Java to execute multiple Order lookups.

### 18.2. Another Approach: Referencing Outer Root in Predicates

You can build a subquery with a new Order root and compare it to the outer Customer root:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> query =
    cb.createQuery(Customer.class);

Root<Customer> customer = query.from(Customer.class);

Subquery<Integer> subquery = query.subquery(Integer.class);
Root<PurchaseOrder> order =
    subquery.from(PurchaseOrder.class);

subquery.select(cb.literal(1))
    .where(
        cb.equal(order.get("customer"), customer),
        cb.equal(order.get("status"), OrderStatus.PAID)
    );

query.select(customer)
    .where(cb.exists(subquery));

List<Customer> result =
    em.createQuery(query).getResultList();
```

This directly mirrors JPQL:

```jpql
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c AND o.status = :paid
)
```

Both produce a **correlated subquery**:

1. `subquery.correlate(customer)` creates an explicit correlated root and joins the collection.
2. `subquery.from(PurchaseOrder.class)` creates a new root and links `order.customer` to the outer root via predicate.

Pick the clearer style suited to your association metadata, and inspect generated SQL when tuning.

### 18.3. Criteria NOT EXISTS

Fetch Customers without PAID Orders:

```java
query.select(customer)
    .where(cb.not(cb.exists(subquery)));
```

This is the dual of `EXISTS`, not a data deletion or a check on whether an entity is managed in the persistence context.

### 18.4. Criteria Correlated COUNT

Fetch Customers with at least two PAID Orders:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Subquery<Long> paidCount = cq.subquery(Long.class);
Root<PurchaseOrder> order =
    paidCount.from(PurchaseOrder.class);

paidCount.select(cb.count(order))
    .where(
        cb.equal(order.get("customer"), customer),
        cb.equal(order.get("status"), OrderStatus.PAID)
    );

cq.select(customer)
    .where(cb.ge(paidCount, 2L));

List<Customer> customers =
    em.createQuery(cq).getResultList();
```

`cb.count(order)` returns `Expression<Long>`, matching `Subquery<Long>`. `cb.ge(paidCount, 2L)` expresses the minimum count condition.

### 18.5. Criteria with Parameters Instead of Constants

In reusable queries, create parameter expressions:

```java
ParameterExpression<OrderStatus> paid =
    cb.parameter(OrderStatus.class, "paidStatus");

subquery.where(
    cb.equal(order.get("customer"), customer),
    cb.equal(order.get("status"), paid)
);

TypedQuery<Customer> typed =
    em.createQuery(query);

typed.setParameter("paidStatus", OrderStatus.PAID);
List<Customer> result = typed.getResultList();
```

This is a variant of **creating an Order root and correlation predicate** from section 18.2; import `jakarta.persistence.TypedQuery` and `jakarta.persistence.criteria.ParameterExpression`. Never interpolate raw user strings into queries as filter values; typed parameter binding is clearer and safer.

### 18.6. Correlating an Existing Join

The Criteria API also provides `Subquery.correlate(...)` overloads for `Join`/`CollectionJoin`/`SetJoin`/`ListJoin`/`MapJoin` when you need a **correlated source from an outer query join**. Use this only when query structure genuinely calls for it:

- If the inner condition only needs Customer, correlating the root is usually simpler.
- If the outer query already joins a specific element, correlating that join preserves the link to that exact join instance.
- Avoid adding redundant outer joins: they can alter multiplicity and pagination.

Do not confuse `correlate` with `@OneToMany` or `CascadeType`; `correlate` is a **query-building** operation and has no effect on entity lifecycles.

## 19. Correlated Subqueries and Pagination

### 19.1. EXISTS Preserves One Row per Root

The query:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
ORDER BY c.id
```

does not add Order to the outer query's `FROM`, so each root Customer is not directly multiplied by joining multiple Orders. This is an advantage when paginating Customer lists.

```java
List<Customer> page = em.createQuery(
        "SELECT c FROM Customer c " +
        "WHERE EXISTS (" +
        " SELECT o.id FROM PurchaseOrder o " +
        " WHERE o.customer = c AND o.status = :paid" +
        ") ORDER BY c.id",
        Customer.class
    )
    .setParameter("paid", OrderStatus.PAID)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

`ORDER BY c.id` ensures deterministic order when no concurrent updates alter the result set. For rapidly changing datasets, keyset pagination or suitable snapshots may be needed.

### 19.2. Count Query for Pagination

If the UI needs total qualifying Customers:

```jpql
SELECT COUNT(c)
FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

The count is computed over the **Customer root**, not the number of PAID Orders. Distinguish this from `COUNT(o)` inside a subquery.

### 19.3. EXISTS Does Not Auto-Fetch Collections

When a Customer page is retrieved with EXISTS, `c.orders` may remain LAZY. If code then loops through 20 Customers calling `getOrders()`, N+1 SELECTs can appear.

Do not fix N+1 by slapping collection fetch joins onto every paginated query. Instead, you can:

1. Query root Customers with filters and pagination.
2. Query Orders to display using the page's customer IDs, or use DTO projections.
3. Assemble results in the service layer per clear rules.

The choice depends on the screen and provider; **filtering, pagination, and fetching** are three separate responsibilities.

## 20. Concurrency, Snapshots, and Result Meaning

A correlated subquery executes against **the current transaction/query's view of data**.

Example:

```jpql
SELECT c FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c AND o.status = :paid
)
```

Another transaction may create a PAID Order right after this query reads data. Hence, "Customer currently has no PAID Order" **is not a permanent business lock**.

If using this check to decide a sensitive write operation, transaction isolation, optimistic/pessimistic locking, unique constraints, or other concurrency mechanisms may be needed to protect data invariants.

Correlated read queries **do not replace DB constraints**. Even if an anti-existence check succeeds, two concurrent transactions can both observe "none yet" and both try to insert a record. Only proper unique constraints/locks protect outcomes under concurrency.

## 21. Common Logic and Syntax Mistakes

| Mistake | Symptom/Consequence | Explanation or Fix |
|---|---|---|
| Forgetting link to outer alias | EXISTS is true for every Customer if any matching Order exists in DB | Add `o.customer = c` |
| Reusing same alias across scopes | Shadows outer alias or misleads scope reading | Use distinct `c`, `outerOrder`, `candidate` |
| Using `JOIN` for existence, forgetting multiplicity | Customer with many Orders appears in multiple join rows | Use EXISTS for boolean checks; or DISTINCT on right target |
| Splitting conditions across two EXISTS when same Order required | One Order matches status, another matches amount, still passes | Combine predicates into one subquery/alias |
| Using `NOT IN` on set with NULLs | Exclusion result unexpectedly empty | Handle NULLs or use correlated NOT EXISTS |
| Using `NOT EXISTS` for "all Orders PAID" forgetting empty Customers | Selects Customers with zero Orders | Add an EXISTS if at least one Order is required |
| Nullable status using `<> :paid` assuming NULL is invalid | NULL does not yield TRUE in comparison | Add `IS NULL` if business considers null invalid |
| Using `= (SELECT o.id ...)` when child yields multiple rows | Error: scalar subquery returns multiple values | Use IN/EXISTS or aggregate |
| Using `COUNT` just to ask "at least one" | May do more work than necessary | Use EXISTS where appropriate |
| Counting `COUNT(o)` after joining multiple Lines | Counts join rows, not unique Orders | `COUNT(DISTINCT o.id)` or different structure |
| Using MAX assuming a single result | Two Orders tied at max are both selected | Add tie-breaker if needed |
| Filtering PAID only inside MAX subquery | Outer query can pick a CANCELLED Order matching max price | Filter consistently in both scopes |
| Treating correlated subquery as always JDBC N+1 | Misjudges performance | Check SQL/plan; DB may decorrelate |
| Treating EXISTS as always faster than JOIN | Unsupported assumption | Benchmark with real indexes/optimizer |
| Using SQL table/column names in JPQL | Provider rejects query or mapping | Use Java entities and properties |
| Using subqueries in FROM/SELECT assuming portability | Non-standard JPQL in those positions | Use WHERE/HAVING or intentional native SQL/extensions |
| Confusing filter query with fetching related entities | Hits lazy-loading/N+1 after query | Design separate fetch plan/DTO |
| Not handling empty IN list | Differs across DB/providers; `IN ()` errors | Decide API semantics before binding |
| Adding unnecessary outer joins | Multiplies roots, breaks pagination | Move existence conditions into subquery |
| Relying on correlated subquery as uniqueness check under concurrent writes | Race condition | Proper constraints, transactions/locks |

## 22. A Reasoning Workflow for Writing Correlated Subqueries

Before writing JPQL, answer these questions:

1. **Which entity is the root to return?** Customer, Order, or Product? That goes in the outer `FROM`.
2. **What is the related data?** Customer's Orders, Order's Lines, or Products in the same Category?
3. **What links the root to child rows?** E.g., `o.customer = c`; this is the correlation predicate.
4. **Checking existence or computing a value?** Use `EXISTS/NOT EXISTS` for existence; `COUNT/MAX/MIN/AVG` for aggregates.
5. **Must multiple conditions hold on the same child row?** If so, place them on the same subquery alias.
6. **How should empty related sets behave?** Especially with `NOT EXISTS`, `ALL`, `COUNT`.
7. **Are there nullable fields or potential nulls in IN sets?** Define comparisons and `IS NULL` per business rules.
8. **Can ties occur with MAX/MIN?** If exactly one row is needed, add a stable tie-breaker.
9. **Does joining multiple rows multiply the root?** Consider EXISTS/COUNT DISTINCT.
10. **Is child data needed for display?** If only filtering, EXISTS may suffice; if displaying, design separate projections/fetches.
11. **Are there time, status, or region bounds?** Place predicates in the right scope and bind typed parameters.
12. **Has performance been measured?** Check indexes for link keys and execution plans rather than guessing from syntax.

The single most important question: **"Which data from the outer row causes the subquery to change for that row?"** If you cannot pinpoint it, your query may not actually be correlated to your goal.

## 23. Practice Exercises

### Exercise 1 — Distinguishing Correlated and Uncorrelated

Write two queries:

1. Select Orders whose `totalAmount` exceeds the AVG of **all** Orders.
2. Select Orders whose `totalAmount` exceeds the AVG of Orders having the **same Customer**.

Identify the aliases defined in each scope and which expression creates correlation in the second query.

### Exercise 2 — Customers with PAID Orders

Using the sample data with An, Bình, Chi, Dũng, write `EXISTS` to get Customers with at least one PAID Order; then remove `o.customer = c` and predict the buggy result.

Explain why an uncorrelated subquery produces a uniform condition for every Customer.

### Exercise 3 — NOT EXISTS and Negation Logic

Write two queries:

1. Customers without any PAID Order.
2. Customers without **any** Order at all.

Predict the difference in results between Chi and Dũng; explain why `o.status = :paid` alters the negated set.

### Exercise 4 — Two Independent EXISTS

Requirement A: Customers having **one Order** that is both PAID and has `totalAmount >= 500000`.

Requirement B: Customers having **at least one PAID Order** and **at least one Order with `totalAmount >= 500000`**, possibly two different Orders.

Write each requirement with the right number of `EXISTS` clauses. Construct data where A and B yield different results.

### Exercise 5 — COUNT by Customer

Write a correlated scalar subquery to get Customers with at least two PAID Orders. Bind `OrderStatus.PAID` and `Long minimumCount`.

Try changing the condition to `COUNT = 0` and compare with `NOT EXISTS`. If adding a JOIN to `OrderLine`, explain when `COUNT DISTINCT` is needed.

### Exercise 6 — Fetching the Largest Order per Customer

Write a query using `MAX(o2.totalAmount)` correlated with `o.customer`. Add a Customer with two Orders tied at the maximum and observe that both can be returned.

Then use `NOT EXISTS` with `competitor.totalAmount > o.totalAmount OR (...)` and an ID tie-breaker to select a single Order.

### Exercise 7 — Every Order Is PAID

Write `NOT EXISTS` checking that no Order has a status other than PAID. Observe that Customers with zero Orders are still selected.

Add `EXISTS` to require Customers to have at least one Order; add `IS NULL` if the status column permits null and null must count as violating.

### Exercise 8 — Bought Every Product in a List

Given `requiredProductIds` with three Products, write two levels of `NOT EXISTS` to select only Customers who have OrderLines purchasing all three Products in PAID Orders.

Test variants with one Product, duplicate IDs, an empty list, and a Product absent from DB; determine desired API semantics and query effects.

### Exercise 9 — Criteria API correlate

Rewrite the "Customers with PAID Orders" query using:

1. `Subquery.correlate(customerRoot)` then `join("orders")`.
2. `Subquery.from(PurchaseOrder.class)` then `cb.equal(order.get("customer"), customerRoot)`.

Compare generated JPQL/SQL, correctness, and differences in how Criteria API queries are constructed.

### Exercise 10 — JPQL vs JOIN/GROUP BY

Write two queries for Customers with at least two PAID Orders:

- Correlated `COUNT` in `WHERE`.
- `JOIN c.orders o GROUP BY ... HAVING COUNT(o) >= 2`.

Run on realistic data, comparing row counts, correctness, SQL plans, and impact of index `(customer_id, status)`. Do not assert which is faster before measuring.

### Exercise 11 — Pagination and N+1

Write a query with `EXISTS` to fetch a page of 20 Customers with PAID Orders, sorted by `c.id`. Then try accessing lazy `c.orders` for each Customer.

Observe SQL logs and propose a design to fetch Orders for that page's Customers via a second query or DTO projection. Explain why a correlated subquery does not fetch the relation.

### Exercise 12 — Concurrency

Two transactions both check "Customer has no PAID Order" and both create a PAID Order. Explain why read-time `NOT EXISTS` does not prevent the race condition.

Propose database/transaction business constraints depending on whether multiple PAID Orders are allowed.

## 24. Core Takeaways

**A correlated subquery in JPQL is a subquery referencing data from the outer query**, such as `o.customer = c`. As a result, each Customer, Order, or Product can be evaluated against its own related rows rather than a single root-independent dataset.

When asking whether **at least one** or **no** related rows exist, favor `EXISTS`/`NOT EXISTS`. When comparing against a **group count** or **group extremum**, use correlated scalar subqueries with `COUNT`, `MAX`, `MIN`, or suitable aggregates. For **"every element satisfies"** conditions, the `NOT EXISTS` "no violating element" pattern is very useful, remembering empty-set behavior and null rules.

Standard JPQL places subqueries in **`WHERE` and `HAVING`**; the Criteria API allows explicit correlation via `Subquery.correlate(...)` or predicates referencing outer roots. Always distinguish correlation from fetching, EXISTS from root-multiplying JOINs, ties in MAX/MIN, and logical correctness from measured performance. **An accurate query starts by identifying the root, the relationship to child data, and the join condition in the right alias scope.**
