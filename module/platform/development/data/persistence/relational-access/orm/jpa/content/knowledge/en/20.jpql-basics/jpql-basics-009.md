# Distinguishing `INNER JOIN` and `LEFT JOIN` in JPQL Object Queries

## 1. The Problem: Object-Relationship Querying Is More Than Joining Two Tables

In the **Data Persistence / Relational Access / ORM / JPA** model, data is stored in relational tables, while Java code works with **entities** and relationship attributes between entities. **JPQL** (*Jakarta Persistence Query Language*) allows querying by entity names, Java attribute names, and relationship paths rather than writing SQL table and column names directly.

Suppose a sales application has these entities:

```text
Customer
  id
  name
  orders: List<PurchaseOrder>
           |
           | @OneToMany
           v
PurchaseOrder
  id
  status
  total
  customer: Customer
           |
           | @ManyToOne
           v
        Customer
```

Requirement A: **List customers who have at least one order.**

Requirement B: **List all customers, including those who have never placed an order.**

The two requirements differ by only a few words, yet call for different joins:

```sql
-- A: only customers with orders.
SELECT DISTINCT c
FROM Customer c
INNER JOIN c.orders o

-- B: keep customers without orders too.
SELECT DISTINCT c
FROM Customer c
LEFT JOIN c.orders o
```

The snippet above uses **JPQL** syntax, even though the code block is formatted for easy comparison with SQL; names like `Customer`, `PurchaseOrder`, and `orders` are **entity-model names**, not necessarily identical to SQL table names.

Key takeaways:

- **`INNER JOIN`**: keeps only combinations that have a matching related element on the joined side.
- **`LEFT JOIN`**: keeps every record on the left side; when no matching object exists on the right side, expressions referencing the right alias evaluate to **`NULL`** in the query result.
- However, a condition in **`WHERE`** applied to the right alias can cause rows preserved by `LEFT JOIN` to be eliminated.
- When joining a **collection**, an entity on the left can appear **multiple times across joined rows**. `DISTINCT`, `GROUP BY`, `COUNT`, and pagination all require careful thought.

This lesson builds a fixed-data example and progresses from basic syntax to real-world scenarios such as filtering orders by status, finding customers without orders, counting orders, fetch joins, Criteria queries, and avoiding performance pitfalls.

---

## 2. Sample Data to Observe the Difference

We have four customers:

| `Customer.id` | `Customer.name` |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

And four orders:

| `PurchaseOrder.id` | `customer_id` | `status` | `total` |
|---:|---:|---|---:|
| 101 | 1 | PAID | 300000 |
| 102 | 1 | DRAFT | 100000 |
| 103 | 3 | CANCELLED | 70000 |
| 104 | 4 | PAID | 250000 |

Data graph:

```text
Customer#1 An
  +-- PurchaseOrder#101 [PAID]
  +-- PurchaseOrder#102 [DRAFT]

Customer#2 Bình
  +-- (no orders)

Customer#3 Chi
  +-- PurchaseOrder#103 [CANCELLED]

Customer#4 Dũng
  +-- PurchaseOrder#104 [PAID]
```

**Bình has no orders**. This is the exact record that highlights the difference between `INNER JOIN` and `LEFT JOIN`.

Looking at the two tables from an SQL perspective:

```text
customers                     purchase_orders
+----+------+                 +-----+-------------+-----------+
| id | name |                 | id  | customer_id | status    |
+----+------+                 +-----+-------------+-----------+
| 1  | An   |                 | 101 | 1           | PAID      |
| 2  | Bình |                 | 102 | 1           | DRAFT     |
| 3  | Chi  |                 | 103 | 3           | CANCELLED |
| 4  | Dũng |                 | 104 | 4           | PAID      |
+----+------+                 +-----+-------------+-----------+
```

The left side has 4 rows, and the right side has 4 rows. Yet a `JOIN` result **does not depend only on the row count of each table**; it depends on the pairs of records satisfying the join condition.

---

## 3. Entity Model Used Throughout the Lesson

### 3.1. Order Status Enum

```java
package com.example.jpql;

public enum OrderStatus {
    DRAFT,
    PAID,
    CANCELLED
}
```

Use `@Enumerated(EnumType.STRING)` to map the enum by name, avoiding dependence on enum constant declaration order.

### 3.2. `Customer` Entity

```java
package com.example.jpql;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    @OneToMany(
        mappedBy = "customer",
        fetch = FetchType.LAZY,
        cascade = CascadeType.PERSIST
    )
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không hợp lệ");
        }
        this.name = name.trim();
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<PurchaseOrder> getOrders() {
        return Collections.unmodifiableList(orders);
    }

    public void addOrder(PurchaseOrder order) {
        if (order == null) {
            throw new IllegalArgumentException("Order không hợp lệ");
        }
        if (order.getCustomer() != null
                && order.getCustomer() != this) {
            throw new IllegalStateException(
                "Order đã thuộc customer khác"
            );
        }

        if (!orders.contains(order)) {
            orders.add(order);
        }
        order.assignCustomer(this);
    }
}
```

Key points:

- The default entity name is `Customer`.
- Attribute `orders` is a **collection-valued relationship**.
- `mappedBy = "customer"` states that `PurchaseOrder.customer` is the owning side of the relationship.
- `cascade = PERSIST` is only used to simplify creating demo data with new customers and orders; this lesson does not require `CascadeType.ALL`.
- `getOrders()` returns an unmodifiable view so external code cannot accidentally break bidirectional consistency.

### 3.3. `PurchaseOrder` Entity

```java
package com.example.jpql;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(OrderStatus status, BigDecimal total) {
        this.status = Objects.requireNonNull(status, "status");
        this.total = Objects.requireNonNull(total, "total");
        if (total.signum() < 0) {
            throw new IllegalArgumentException(
                "Giá trị đơn hàng không được âm"
            );
        }
    }

    void assignCustomer(Customer owner) {
        this.customer = Objects.requireNonNull(owner, "owner");
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public Customer getCustomer() {
        return customer;
    }
}
```

Relationship from the order side:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

The `customer_id` column sits in the **orders table**, referencing the primary key of the customers table. In this example, every order must have a customer.

### 3.4. Reference DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    customer_id BIGINT NOT NULL,

    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
```

The DDL illustrates one dialect with suitable identity syntax. The SQL column name is `customer_id`; in JPQL, we use **`o.customer` or `c.orders`** to describe the association, rather than writing `c.id = o.customer_id` directly when querying through entity relationships.

---

## 4. Basic JOIN Syntax in JPQL

A JPQL query typically begins with:

```sql
SELECT c
FROM Customer c
```

Where:

- `Customer` is the entity name.
- `c` is the identification variable/alias for entity `Customer`.
- `c.orders` is a **relationship path expression** from customer to its orders collection.

It can be expanded with:

```sql
SELECT c, o
FROM Customer c
JOIN c.orders o
```

Here:

- `JOIN c.orders` requests joining along the association declared on `Customer`.
- `o` is the alias for each joined `PurchaseOrder`.
- `SELECT c, o` returns **value pairs** for each matching combination, not just the customer.

Two ways to express `INNER JOIN`:

```sql
FROM Customer c JOIN c.orders o
```

```sql
FROM Customer c INNER JOIN c.orders o
```

They have identical `INNER JOIN` semantics; `INNER` can be written explicitly for readability.

`LEFT JOIN`:

```sql
FROM Customer c LEFT JOIN c.orders o
```

or:

```sql
FROM Customer c LEFT OUTER JOIN c.orders o
```

`LEFT JOIN` and `LEFT OUTER JOIN` express the exact same left outer join semantics.

**JPQL uses Java entity and attribute names, not SQL table names.** The provider translates the JPQL query into SQL matching the relational metadata and dialect.

## 5. `INNER JOIN`: Keeping Only Customers with at Least One Order

Query:

```sql
SELECT c.id, c.name, o.id
FROM Customer c
INNER JOIN c.orders o
ORDER BY c.id, o.id
```

Result on the sample data:

| `c.id` | `c.name` | `o.id` |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 3 | Chi | 103 |
| 4 | Dũng | 104 |

**Bình is absent** because `Customer#2` has no elements in `orders` to form a joined pair.

From a relational perspective:

```text
c          o
---------  ----------------------
An         Order 101
An         Order 102
Bình       no element to join -> excluded from result
Chi        Order 103
Dũng       Order 104
```

### 5.1. `INNER JOIN` Does Not Mean "Each Customer Appears Once"

`An` has two orders, so An appears **twice in the joined rows**. `INNER JOIN` does not automatically collapse into one unique customer.

If the goal is a **deduplicated** list of customers:

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
ORDER BY c.id
```

Logical entity result:

```text
Customer#1 An
Customer#3 Chi
Customer#4 Dũng
```

`DISTINCT` clearly expresses the requirement to remove duplicate results. Depending on JPQL/provider, deduplication may occur in SQL or when building the entity list; do not infer the SQL row count solely from the number of entities in the returned list.

### 5.2. When to Use `INNER JOIN`?

Common scenarios:

- Fetch customers **who have placed orders**.
- Fetch orders **with at least one line item**.
- Fetch users **with a matching role**.
- Fetch products **with review records**.
- Fetch only records having a required association in the result.

However, when you only need to check existence, `EXISTS` is also a strong option; see section 14 to avoid joins that multiply rows unnecessarily.

## 6. `LEFT JOIN`: Keeping Customers Without Orders

Query:

```sql
SELECT c.id, c.name, o.id
FROM Customer c
LEFT JOIN c.orders o
ORDER BY c.id, o.id
```

Result:

| `c.id` | `c.name` | `o.id` |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Bình | `null` |
| 3 | Chi | 103 |
| 4 | Dũng | 104 |

The only difference from the `INNER` example is that **Bình is retained**. With no order, alias `o` represents no actual entity, and the `o.id` projection returns `null`.

```text
LEFT JOIN:

Customer         Order
--------------------------
An               101
An               102
Bình             NULL  <-- preserved
Chi              103
Dũng             104
```

### 6.1. `LEFT JOIN` Does Not Force One Row per Customer

`LEFT JOIN` preserves every customer, yet if a customer has **multiple orders**, each order still creates a joined row. In the example:

- 1 An -> 2 rows.
- 1 Bình -> 1 row with `o = null`.
- 1 Chi -> 1 row.
- 1 Dũng -> 1 row.

Total **5 rows**, not 4. With `SELECT DISTINCT c`, the customer entity set has 4 elements.

### 6.2. Left-to-Right Direction Is an Intentional Choice

`FROM Customer c LEFT JOIN c.orders o` means **preserve Customer**.

Do not assume simply swapping aliases suffices:

```sql
FROM PurchaseOrder o LEFT JOIN o.customer c
```

That query preserves **`PurchaseOrder`**, not `Customer`. A customer without orders still does not appear because `Customer` is not on the left side of the query.

In the current model `PurchaseOrder.customer` is mandatory, so for that relationship `LEFT JOIN` and `INNER JOIN` yield the same set of orders when the database enforces FK/NOT NULL. If the `customer` relationship were optional, `LEFT JOIN` would retain orders without a customer whereas `INNER JOIN` would drop them.

### 6.3. When Is `LEFT JOIN` Needed?

Typical requirements:

- List **all customers** along with recent orders if any.
- List **all departments**, with employees if any.
- List **all courses**, including courses with no enrolled students.
- Report **all products**, including unreviewed products.
- Find entities **missing** a relationship.
- Display dashboards showing a count of `0` when no related items exist.

## 7. Quick Comparison of the Two JOIN Types

| Criterion | `INNER JOIN` | `LEFT JOIN` |
|---|---|---|
| Keeps parents without children? | **No.** | **Yes.** |
| When a parent has 3 children | Usually produces 3 pairs. | Usually produces 3 pairs. |
| When a parent has 0 children | Produces 0 pairs. | Produces 1 row with child alias `null`. |
| Common intent | Only entities with matching associations. | Keep full source, even with missing associations. |
| Can count 0 children via `COUNT(child)`? | Parents without children are excluded. | Can show parent with count = 0. |
| Risk of duplicate parents in result? | Yes, when joining collections. | Yes, when joining collections. |
| Affected by `WHERE` on child alias? | Yes. | Yes; `WHERE` can drop preserved rows. |
| Controls `LAZY`/`EAGER` fetching? | No. | No. |

A way to remember:

```text
INNER JOIN: "Objects must exist on both sides."

LEFT JOIN:  "Keep all objects on the left;
             join the right if present, otherwise NULL."
```

However, when adding filter conditions to the query, consider whether **the condition is applied at the JOIN step or at the WHERE step**.

---

## 8. The Biggest Trap: `LEFT JOIN` Plus `WHERE` Can Drop Customers Without Orders

Consider the requirement: **Display all customers and their paid orders, if any**.

An intuitive query to write:

```sql
SELECT c.name, o.id
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :status
ORDER BY c.id, o.id
```

with:

```java
.setParameter("status", OrderStatus.PAID)
```

Result:

| Customer | Order |
|---|---|
| An | 101 |
| Dũng | 104 |

**Bình is dropped, and Chi is also dropped.** Why?

After `LEFT JOIN`, we have these pairs:

```text
An   -> 101 [PAID]
An   -> 102 [DRAFT]
Bình -> NULL
Chi  -> 103 [CANCELLED]
Dũng -> 104 [PAID]
```

When `WHERE o.status = PAID` runs:

- An + 101: true -> kept.
- An + 102: false -> dropped.
- Bình + NULL: comparison with NULL is not TRUE -> dropped.
- Chi + 103: false -> dropped.
- Dũng + 104: true -> kept.

Thus, even though the syntax says `LEFT JOIN`, **a `WHERE` condition requiring the right alias to have status `PAID`** drops customers who have no `PAID` orders.

### 8.1. Conclusion on `WHERE`

`WHERE` only retains rows where the condition evaluates to **TRUE** under SQL/JPQL three-valued logic. Expressions involving `NULL` often evaluate to `UNKNOWN`, and those rows are not kept.

**Seeing the `LEFT JOIN` keyword does not guarantee every parent remains in the final result.** Inspect the entire `WHERE`, `HAVING`, and subsequent joins.

## 9. `ON`: Restricting Joined Children While Keeping Parents

To keep all customers while joining only `PAID` orders, use `ON` in the association join:

```sql
SELECT c.id, c.name, o.id
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
ORDER BY c.id, o.id
```

With parameter `:status = OrderStatus.PAID`, the result is:

| `c.id` | `c.name` | `o.id` |
|---:|---|---:|
| 1 | An | 101 |
| 2 | Bình | `null` |
| 3 | Chi | `null` |
| 4 | Dũng | 104 |

**This is the result matching the requirement.**

Explanation:

- For An, `Order#101` matches `PAID` and is joined; `Order#102` does not match and is omitted.
- For Bình, no order matches; `LEFT JOIN` retains the customer with `o = null`.
- For Chi, an order exists, yet it does not match `PAID`; `LEFT JOIN` retains the customer with `o = null`.
- For Dũng, `Order#104` matches and is joined.

### 9.1. `ON` and `WHERE` Act at Two Different Stages

```text
FROM Customer c
LEFT JOIN c.orders o ON o.status = PAID
        |
        v
Pairs customers with orders matching the JOIN condition.
If no order matches, keeps customer with o = NULL.
        |
        v
WHERE (if present)
        |
        v
Filters the already-formed joined rows.
```

Comparison table:

| Query | Bình (no orders) | Chi (only CANCELLED) |
|---|---|---|
| `LEFT JOIN c.orders o` | Kept with `o = null`. | Kept with order 103. |
| `LEFT JOIN c.orders o WHERE o.status = PAID` | Dropped. | Dropped. |
| `LEFT JOIN c.orders o ON o.status = PAID` | Kept with `o = null`. | Kept with `o = null`. |
| `INNER JOIN c.orders o ON o.status = PAID` | Dropped. | Dropped. |

### 9.2. `ON` Is Part of Modern JPQL Syntax

`ON` for association joins has been supported since JPA 2.1 and is part of Jakarta Persistence. If a codebase uses a very old provider or a query dialect with syntax differences, check your supported version.

In JPQL, the join condition is built **on top of a relationship path**:

```sql
LEFT JOIN c.orders o ON o.status = :status
```

You do not need to rewrite the FK condition `c.id = o.customer_id`; the provider knows how to join via `@OneToMany`/`@ManyToOne` metadata.

### 9.3. `ON` Cannot Fix Subsequent Filtering Conditions

Query:

```sql
SELECT c
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
WHERE o.total > :minimum
```

still drops parents without `PAID` orders, because `WHERE o.total > :minimum` requires a matching child. If parents must still appear with conditional metrics, place the appropriate predicates in `ON` and use a fitting projection/aggregate.

## 10. Why `WHERE o.status = :status OR o IS NULL` Is Still Wrong

A common trick:

```sql
SELECT c
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :status OR o IS NULL
```

At first glance it appears to preserve rows without orders. Now check **Chi**:

- Chi has `Order#103`.
- `LEFT JOIN` **does not generate** `(Chi, null)`, because an order already matched the base join condition.
- The actual row is `(Chi, Order#103)`.
- `o.status = PAID` is false; `o IS NULL` is also false.
- **Chi is still dropped**, even though the requirement is to keep every customer regardless of whether they have `PAID` orders.

The `OR o IS NULL` trick only rescues parents **with zero children in the initial join**; it fails for parents **who have children, none of which satisfy the filter**.

That is why you use:

```sql
LEFT JOIN c.orders o ON o.status = :status
```

when the goal is *keep every customer, join only matching children*.

## 11. Does `ON` Differ from `WHERE` with `INNER JOIN`?

For `INNER JOIN` on an association:

```sql
SELECT c, o
FROM Customer c
INNER JOIN c.orders o ON o.status = :status
```

and:

```sql
SELECT c, o
FROM Customer c
INNER JOIN c.orders o
WHERE o.status = :status
```

are usually equivalent in **result set** when looking at the same predicate with no other interacting clauses, because `INNER JOIN` already retains only matching pairs.

By contrast, with **`LEFT JOIN`**, predicate placement determines whether parents without matching children are preserved. That is the single biggest difference when choosing between `ON` and `WHERE`.

### 11.1. Example Adding a Parent Filter

```sql
SELECT c.name, o.id
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
WHERE c.name LIKE :prefix
```

Here:

- `ON o.status = :paid` filters children while keeping parents.
- `WHERE c.name LIKE :prefix` filters **the parent itself** by name.

If `:prefix = 'A%'`, only An is retained; that is an intentional parent filter, not a `LEFT JOIN` bug.

## 12. Default `INNER JOIN` and Implicit Joins When Navigating Relationships

Not every join in JPQL uses the `JOIN` keyword.

Consider an order with attribute:

```java
@ManyToOne(fetch = FetchType.LAZY)
private SalesAgent assignedAgent;
```

`assignedAgent` can be `null` if no agent is assigned yet.

A query like:

```sql
SELECT o
FROM PurchaseOrder o
WHERE o.assignedAgent.name = :agentName
```

traverses the **single-valued association** `assignedAgent` to read `name`. Under JPQL path navigation semantics, this association traversal can produce an **implicit join with inner-join semantics**, excluding orders without an agent.

To state it explicitly:

```sql
SELECT o
FROM PurchaseOrder o
JOIN o.assignedAgent a
WHERE a.name = :agentName
```

If you need to **keep unassigned orders**, write an explicit `LEFT JOIN`:

```sql
SELECT o.id, a.name
FROM PurchaseOrder o
LEFT JOIN o.assignedAgent a
ORDER BY o.id
```

When `assignedAgent = null`, `a.name` is `null` and the order still appears.

### 12.1. Distinguishing Association Paths from Basic/Embedded Paths

- `o.assignedAgent.name`: traverses an **entity association**; can produce an implicit join.
- `o.total`: basic attribute; no entity join needed.
- `c.address.city` if `address` is `@Embedded`: path accessing embedded fields within the same entity mapping, not automatically a join to another entity.

Do not interpret every dot in JPQL as an `INNER JOIN`.

### 12.2. Collection-Valued Paths Require an Alias to Access Elements

The path `c.orders` represents the entire collection. You cannot read a `status` attribute directly from a collection:

```sql
-- Invalid syntax for a collection:
SELECT c FROM Customer c WHERE c.orders.status = :status
```

Replace with:

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
```

Alias `o` represents **one element** of the collection in each joined row, giving `o.status` clear meaning.

---

## 13. Entity List Queries and Risk of Duplicate Results

### 13.1. Selecting Parents from a Collection Join

```java
List<Customer> customers = em.createQuery(
    """
    SELECT c
    FROM Customer c
    JOIN c.orders o
    ORDER BY c.id
    """,
    Customer.class
).getResultList();
```

In terms of logical joins, An appears twice because An has two orders. Depending on the provider and query shape, duplicate entity references in the result list may be handled differently; **do not rely on the provider automatically deduplicating** to satisfy a business requirement.

When each customer must appear exactly once:

```java
List<Customer> customers = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    JOIN c.orders o
    ORDER BY c.id
    """,
    Customer.class
).getResultList();
```

### 13.2. `DISTINCT` on Tuples vs. `DISTINCT` on Entities

Compare:

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
```

and:

```sql
SELECT DISTINCT c.id, o.id
FROM Customer c
JOIN c.orders o
```

In the first query, An's two joined rows point to **the same `Customer` entity**, so `DISTINCT` deduplicates the `Customer`.

In the second query, the two tuples `(1,101)` and `(1,102)` **differ**, so both are kept. `DISTINCT` in a projection applies to **the entire selected row**, not to just one column by guesswork.

### 13.3. What Does `SELECT c, o` Return in Java?

```java
List<Object[]> rows = em.createQuery(
    """
    SELECT c, o
    FROM Customer c
    LEFT JOIN c.orders o
    ORDER BY c.id, o.id
    """,
    Object[].class
).getResultList();

for (Object[] row : rows) {
    Customer customer = (Customer) row[0];
    PurchaseOrder order = (PurchaseOrder) row[1];

    String orderLabel =
            order == null ? "(không có)" : order.getId().toString();

    System.out.println(customer.getName() + " / " + orderLabel);
}
```

For Bình, `row[0]` is a `Customer`; `row[1]` is `null`. Code must handle missing children; calling `order.getId()` directly would throw `NullPointerException`.

### 13.4. DTOs Provide Stable Result Representations

Instead of returning entity graphs to an API, you can use a DTO:

```java
package com.example.jpql;

public record CustomerOrderRow(
    Long customerId,
    String customerName,
    Long orderId
) {}
```

JPQL constructor expression:

```java
List<CustomerOrderRow> rows = em.createQuery(
    """
    SELECT NEW com.example.jpql.CustomerOrderRow(
        c.id,
        c.name,
        o.id
    )
    FROM Customer c
    LEFT JOIN c.orders o
    ORDER BY c.id, o.id
    """,
    CustomerOrderRow.class
).getResultList();
```

The constructor parameter types must match the selected expressions. With `LEFT JOIN`, `orderId` for a customer without orders can be `null`; use `Long` instead of primitive `long`.

---

## 14. Finding Customers Without Orders: `LEFT JOIN` + `IS NULL`

Requirement: **Customers who have no orders yet**.

Query:

```sql
SELECT c
FROM Customer c
LEFT JOIN c.orders o
WHERE o.id IS NULL
ORDER BY c.id
```

Result from sample data: **Bình**.

Explanation:

- If a customer has at least one order, `LEFT JOIN` produces rows with non-null `o.id`.
- If a customer has no orders, `LEFT JOIN` produces one row with `o = null`, so `o.id IS NULL` is true.

**Caution:** the example assumes `PurchaseOrder.id` is a non-null primary key per mapping. If you test a child field that can legitimately be null, `o.someNullableField IS NULL` could match an actual child whose field happens to be null, breaking the "no child" meaning.

### 14.1. Writing with `IS EMPTY`

JPQL has collection-checking syntax:

```sql
SELECT c
FROM Customer c
WHERE c.orders IS EMPTY
ORDER BY c.id
```

This is usually more concise when the goal is simply checking for an **empty collection**, without projecting order fields.

### 14.2. Writing with `NOT EXISTS`

Another option:

```sql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
ORDER BY c.id
```

`NOT EXISTS` fits well when negation requirements are complex or when you want to avoid multiplying parent rows. Actual SQL execution and performance must be measured against data, indexes, and query plans; there is no universal rule that `LEFT JOIN ... IS NULL` is always faster than `NOT EXISTS` or vice versa.

### 14.3. Finding Customers Without Any `PAID` Orders

A different requirement from "no orders at all":

```sql
SELECT c
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
WHERE o.id IS NULL
ORDER BY c.id
```

With `:paid = PAID`, the result is:

```text
Bình: no orders
Chi: only a CANCELLED order
```

An and Dũng are excluded because they have `PAID` orders.

This can also be written using correlated `NOT EXISTS`:

```sql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
ORDER BY c.id
```

This is a key example: when negating a specific child category, place the `status` condition **inside the child scope being evaluated**, rather than mechanically appending `OR o IS NULL` in `WHERE`.

## 15. `EXISTS` When You Only Need to Know an Association Exists

Requirement: **Fetch only customers with at least one `PAID` order**.

`INNER JOIN` approach:

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
```

`EXISTS` approach:

```sql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

Both express the requirement over the sample data: An and Dũng.

`EXISTS` directly expresses the question "does at least one order exist?" without creating duplicate parent rows to deduplicate afterwards. The database optimizer may turn the query into a semi-join or another strategy depending on dialect and indexes.

When only a boolean "exists or not" check is needed, do not automatically use `JOIN FETCH` to load the whole collection; that wastes memory without helping answer the question.

---

## 16. Counting Orders for Every Customer: `LEFT JOIN` + `COUNT` + `GROUP BY`

Reporting requirement:

> Display every customer's name and the number of orders they have placed, including customers with **0 orders**.

JPQL:

```sql
SELECT c.id, c.name, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id, c.name
ORDER BY c.id
```

Result:

| Customer | `COUNT(o)` |
|---|---:|
| An | 2 |
| Bình | 0 |
| Chi | 1 |
| Dũng | 1 |

### 16.1. Why Does `COUNT(o)` Return `0` for Bình?

`LEFT JOIN` keeps the joined row `(Bình, null)`, yet `COUNT(o)` **does not count null values**. Thus Bình's order count is `0`.

Watch out for:

```sql
SELECT c.id, COUNT(c)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
```

`COUNT(c)` counts non-null `c` expressions in the joined rows. Bình has **one** preserved row, so `COUNT(c)` for Bình is `1`, **not the order count**.

Similarly in SQL:

- `COUNT(*)` counts **result rows**, including rows preserved with a null child.
- `COUNT(child.id)` counts actual children having a non-null ID.
- `COUNT(DISTINCT child.id)` is useful when another join causes the same child to repeat.

### 16.2. Constructor DTO for Count Results

```java
package com.example.jpql;

public record CustomerOrderCount(
    Long customerId,
    String customerName,
    Long orderCount
) {}
```

Query:

```java
List<CustomerOrderCount> counts = em.createQuery(
    """
    SELECT NEW com.example.jpql.CustomerOrderCount(
        c.id,
        c.name,
        COUNT(o)
    )
    FROM Customer c
    LEFT JOIN c.orders o
    GROUP BY c.id, c.name
    ORDER BY c.id
    """,
    CustomerOrderCount.class
).getResultList();
```

JPQL `COUNT` returns `Long`, so a DTO field of type `Long orderCount` matches properly.

### 16.3. What If You Used `INNER JOIN` to Count?

```sql
SELECT c.id, c.name, COUNT(o)
FROM Customer c
JOIN c.orders o
GROUP BY c.id, c.name
ORDER BY c.id
```

The result will **exclude Bình**. Before `GROUP BY` executes, `INNER JOIN` has already dropped customers without orders. There is no group left to show a count of `0`.

**When a report must include zero counts, `LEFT JOIN` is usually the most direct choice.**

## 17. Counting Only `PAID` Orders While Keeping Every Customer

Requirement:

> How many `PAID` orders does each customer have, including when the count is 0?

Clear expression:

```sql
SELECT c.id, c.name, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id, c.name
ORDER BY c.id
```

With `:paid = OrderStatus.PAID`:

| Customer | `PAID` Order Count |
|---|---:|
| An | 1 |
| Bình | 0 |
| Chi | 0 |
| Dũng | 1 |

**Do not move the `PAID` predicate down into `WHERE`**:

```sql
-- Wrong if you want to retain customers with 0 PAID orders:
SELECT c.id, c.name, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :paid
GROUP BY c.id, c.name
```

That query drops Bình and Chi before grouping, so there is no row to count `0` for them.

### 17.1. Total Amount of `PAID` Orders

```sql
SELECT c.id, c.name, SUM(o.total)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id, c.name
ORDER BY c.id
```

Unlike `COUNT`, when there are no `o.total` values to sum, `SUM(o.total)` usually returns **null**, not `0`. You can express the desired fallback with `COALESCE`:

```sql
SELECT c.id, c.name, COALESCE(SUM(o.total), 0)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id, c.name
ORDER BY c.id
```

When using a DTO with `BigDecimal`, make sure the numeric literal type in `COALESCE` is handled compatibly by your provider/database; for highly portable applications, verify expression return types in your provider or convert `null` to `BigDecimal.ZERO` in the DTO layer.

### 17.2. Parents with Children vs. Child Count Are Two Different Metrics

```sql
SELECT COUNT(DISTINCT c)
FROM Customer c
JOIN c.orders o
```

counts **customers with at least one order**, which is `3` in the sample data.

Whereas:

```sql
SELECT COUNT(o)
FROM Customer c
JOIN c.orders o
```

counts **joined orders**, which is `4`.

Pick the counting expression matching the **actual business metric**, not whichever JPQL looks shorter.

---

## 18. Regular `JOIN` and `JOIN FETCH` Serve Different Purposes

A frequent question:

> I already wrote `JOIN c.orders o`, so is `customer.getOrders()` guaranteed to be loaded?

**Do not assume so.**

### 18.1. Regular `JOIN` Combines Data for Querying

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
```

The join here serves to **filter customers** by order. JPQL does not require a regular join to fully initialize the `c.orders` collection attribute on returned entities.

If `orders` has `fetch = LAZY`, the collection may still load later depending on provider, persistence context, and access.

### 18.2. `JOIN FETCH` Requests Loading the Association with the Root Entity

```sql
SELECT DISTINCT c
FROM Customer c
JOIN FETCH c.orders
```

This is an **inner fetch join**: the query fetches customers **together with their orders**. Being an `INNER JOIN`, customers without orders — Bình — may be excluded from the result.

`LEFT JOIN FETCH`:

```sql
SELECT DISTINCT c
FROM Customer c
LEFT JOIN FETCH c.orders
```

is a **left fetch join**: it can return Bình as well and requests loading the `orders` collection of the resulting customers.

### 18.3. Comparing the Four Expressions

| JPQL | Keeps Customers Without Orders? | Requests Fetching Collection? |
|---|---|---|
| `JOIN c.orders o` | No. | No. |
| `LEFT JOIN c.orders o` | Yes. | No. |
| `JOIN FETCH c.orders` | No. | Yes. |
| `LEFT JOIN FETCH c.orders` | Yes. | Yes. |

Entity mapping fetch strategies and provider decisions can still influence secondary SQL, yet the difference in **query intent** remains as shown.

### 18.4. Fetch Join Should Not Be Used to Arbitrarily Filter Collection Contents

A misleading idea:

```sql
-- Not a portable JPQL fetch join pattern to copy blindly:
SELECT c
FROM Customer c
LEFT JOIN FETCH c.orders o
WHERE o.status = :paid
```

In standard JPQL, fetch joins restrict identification variables on the fetched side; aliasing and directly filtering elements on a fetch join is not a portable pattern for producing a "collection containing only PAID orders." Some providers offer extensions, yet doing so can lead to a **partially populated collection** that code mistakes for complete.

If you need to **filter customers** by `PAID` orders while still loading **all** orders:

- Use a query to determine the matching customer IDs.
- Then fetch the needed collection for those IDs, or use an appropriate entity graph/batch fetching.
- If the API only needs `PAID` orders, use a DTO projection from a regular join with a predicate instead of constructing an incomplete entity collection.

### 18.5. `JOIN FETCH` Can Increase SQL Row Count

An has two orders, so the SQL join for a collection fetch can return two rows for An. The provider must assemble them into the `Customer` entity and its collection.

Consequences:

- SQL result count can exceed the `Customer` count.
- When fetch joining multiple 1–N collections simultaneously, row counts can **multiply**.
- Can consume substantial memory and network transfer time.
- `DISTINCT` does not always eliminate all duplicate SQL rows when child columns differ.

`JOIN FETCH` is an optimization tool tailored to **specific read needs**, not a universal default.

## 19. Pagination with `JOIN` and `JOIN FETCH`

### 19.1. A Fundamental Issue: Paginating by Row vs. by Parent

Suppose a query:

```sql
SELECT c
FROM Customer c
LEFT JOIN c.orders o
ORDER BY c.id
```

has `setMaxResults(2)` applied. On the joined rows, An occupies the first two rows:

```text
(An, 101)
(An, 102)
(Bình, NULL)
(Chi, 103)
(Dũng, 104)
```

If row-limiting happens at the SQL row level before entity deduplication, a page might contain only An rather than two customers. Providers/JPA can handle pagination and deduplication details differently across queries, so **never assume paginating a collection join equates to paginating the parent set**.

### 19.2. Collection Fetch Join and Pagination Require Extra Care

A query like:

```java
em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    LEFT JOIN FETCH c.orders
    ORDER BY c.id
    """,
    Customer.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

can yield unexpected pagination results, force in-memory provider pagination, or trigger warnings, because each customer can generate multiple SQL rows.

### 19.3. Two-Step Strategy Is Usually Easier to Control

**Step 1:** Select the page of customer IDs without fetch joining the collection:

```java
List<Long> pageIds = em.createQuery(
    """
    SELECT c.id
    FROM Customer c
    ORDER BY c.id
    """,
    Long.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

**Step 2:** Load those customers along with their collection:

```java
List<Customer> customers = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    LEFT JOIN FETCH c.orders
    WHERE c.id IN :ids
    """,
    Customer.class
)
.setParameter("ids", pageIds)
.getResultList();
```

Keep in mind:

- If `pageIds` is empty, return an empty result instead of running an empty `IN ()` query, which some databases reject.
- `IN :ids` does not guarantee preserving the input ID list order. Re-sort by `pageIds` or add an appropriate `ORDER BY`.
- If concurrent transactions modify data between the two queries, results may not reflect a strictly consistent snapshot; choose isolation/transactions to match requirements.
- If pages are large, consider `IN` parameter limits and batch fetching.

### 19.4. When Only Statistics Are Needed, Do Not Fetch the Whole Graph

If a screen only needs order counts, `COUNT(o) GROUP BY c` is usually much lighter than loading thousands of `PurchaseOrder` entities and calling `customer.getOrders().size()` in Java. Choose between an **entity graph** and a **projection** based on the data actually displayed.

---

## 20. N+1 Queries: Filtering JOINs Do Not Automatically Solve It

Suppose:

```java
List<Customer> customers = em.createQuery(
    "SELECT c FROM Customer c",
    Customer.class
).getResultList();

for (Customer c : customers) {
    System.out.println(c.getOrders().size());
}
```

With `LAZY` `orders`, the provider may issue:

```sql
SELECT * FROM customers; -- 1 query

SELECT * FROM purchase_orders WHERE customer_id = 1;
SELECT * FROM purchase_orders WHERE customer_id = 2;
SELECT * FROM purchase_orders WHERE customer_id = 3;
SELECT * FROM purchase_orders WHERE customer_id = 4;
-- Can become N additional queries.
```

This is an example of the **N+1 query problem**.

Simply changing to:

```sql
SELECT DISTINCT c
FROM Customer c
LEFT JOIN c.orders o
```

without `FETCH` **does not guarantee the collection is initialized**. To load orders intentionally, use `LEFT JOIN FETCH`, entity graphs, batch fetching, or a DTO query depending on your goal.

### 20.1. `LEFT JOIN FETCH` Is Not Always Faster

When each customer has hundreds of orders:

- A single SQL fetch join can return huge numbers of rows.
- Reconstructing the object graph consumes substantial memory.
- Unsuitable for an API that only displays names and total order counts.
- Can complicate pagination.

Sometimes an aggregate query with `LEFT JOIN + COUNT`, or two queries with batch fetching, is a better choice.

### 20.2. State the Goal Before Choosing the Query

| Goal | Suggested Query Style |
|---|---|
| Filter customers who have orders | `INNER JOIN` + `DISTINCT`, or `EXISTS`. |
| Keep all customers, with order IDs if any | `LEFT JOIN` + DTO/tuple. |
| Count orders, including customers with 0 | `LEFT JOIN` + `COUNT(o)` + `GROUP BY`. |
| Return `Customer` entities with orders loaded | `LEFT JOIN FETCH` if empty customers are also needed. |
| Pick 20 customers for a page, with orders | Paginate IDs first, fetch associations afterwards. |
| Check for zero `PAID` orders | `NOT EXISTS` or `LEFT JOIN ... ON ... WHERE o.id IS NULL`. |

## 21. Criteria API: `JoinType.INNER` and `JoinType.LEFT`

JPQL queries can be built using the Criteria API for dynamic queries. The `INNER`/`LEFT` distinction remains identical.

### 21.1. Criteria `INNER JOIN`

```java
import jakarta.persistence.criteria.*;
import java.util.List;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> query =
        cb.createQuery(Customer.class);

Root<Customer> customer = query.from(Customer.class);

Join<Customer, PurchaseOrder> order =
        customer.join("orders", JoinType.INNER);

query.select(customer)
        .distinct(true)
        .where(cb.equal(
            order.get("status"),
            OrderStatus.PAID
        ));

List<Customer> customers =
        em.createQuery(query).getResultList();
```

Semantically equivalent to:

```sql
SELECT DISTINCT c
FROM Customer c
INNER JOIN c.orders o
WHERE o.status = :paid
```

If a customer has no `PAID` order, that customer is omitted from results.

### 21.2. Criteria `LEFT JOIN` and Counting Orders

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> query =
        cb.createTupleQuery();

Root<Customer> customer = query.from(Customer.class);

Join<Customer, PurchaseOrder> order =
        customer.join("orders", JoinType.LEFT);

query.multiselect(
        customer.get("id").alias("customerId"),
        customer.get("name").alias("customerName"),
        cb.count(order).alias("orderCount")
);

query.groupBy(
        customer.get("id"),
        customer.get("name")
);

query.orderBy(cb.asc(customer.get("id")));

List<Tuple> rows = em.createQuery(query).getResultList();

for (Tuple row : rows) {
    Long id = row.get("customerId", Long.class);
    String name = row.get("customerName", String.class);
    Long count = row.get("orderCount", Long.class);

    System.out.println(id + " " + name + " " + count);
}
```

Same meaning as JPQL `LEFT JOIN + COUNT`. To produce a `0` count, `cb.count(order)` counts non-null orders rather than post-join rows.

### 21.3. Criteria `Join.on(...)` Instead of a WHERE Predicate on Outer Joins

To keep every customer while joining only `PAID` orders:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> query = cb.createTupleQuery();

Root<Customer> customer = query.from(Customer.class);

Join<Customer, PurchaseOrder> order =
        customer.join("orders", JoinType.LEFT);

order.on(
    cb.equal(order.get("status"), OrderStatus.PAID)
);

query.multiselect(
    customer.get("id").alias("customerId"),
    cb.count(order).alias("paidOrders")
);

query.groupBy(customer.get("id"));

List<Tuple> counts = em.createQuery(query).getResultList();
```

`order.on(...)` attaches the predicate to the **join condition**, preserving customers without matching orders.

If replaced with:

```java
query.where(
    cb.equal(order.get("status"), OrderStatus.PAID)
);
```

that becomes a **`WHERE` predicate**, dropping customers with 0 `PAID` orders as analyzed earlier.

### 21.4. Caution When Using Criteria `fetch()`

The Criteria API also has:

```java
customer.fetch("orders", JoinType.LEFT);
```

Unlike `customer.join(...)`:

- `fetch` requests loading the association.
- `join` creates a join path for predicates/projections.
- Do not cast `Fetch` to `Join` to use aliases/filters if that depends on provider internals.
- With collection fetch joins, the same parent-row duplication and pagination risks apply as in JPQL.

## 22. Chaining Multiple Relationships: Put `LEFT` at Every Level

Consider an extended model:

```text
Customer
  |
  +-- orders
         |
         +-- lines
                |
                +-- product
```

A query:

```sql
SELECT c, o, l
FROM Customer c
LEFT JOIN c.orders o
INNER JOIN o.lines l
```

may **fail to keep customers without orders**, because after the first `LEFT JOIN`, Bình's `o` alias is null; the subsequent `INNER JOIN` requires `o.lines` to have matching elements.

To retain parents missing associations at any level:

```sql
SELECT c, o, l
FROM Customer c
LEFT JOIN c.orders o
LEFT JOIN o.lines l
```

Then:

- Customers without orders are kept with `o = null` and `l = null`.
- Orders without lines are kept with `l = null`.
- Orders with multiple lines produce multiple rows.

### 22.1. A Downstream `INNER JOIN` Can Undo an Upstream Left Join

This is a trap in multi-level queries:

```text
Customer --LEFT--> Order --INNER--> Line
```

You cannot simply read the first `LEFT` keyword and assume "all customers are definitely preserved." Inspect **the entire join chain**, `ON`/`WHERE` conditions, and relationship presence at each hop.

### 22.2. Multiple Collections Can Multiply Rows

If a customer has:

- 3 orders.
- 4 addresses in an independent collection.

Query:

```sql
SELECT c, o, a
FROM Customer c
LEFT JOIN c.orders o
LEFT JOIN c.addresses a
```

can produce **3 × 4 = 12 combinations** for that customer when both collections have multiple elements.

Consequences:

- `COUNT(o)` can overcount orders by the number of addresses.
- `COUNT(a)` can overcount addresses by the number of orders.
- `SUM(o.total)` can be multiplied.
- Fetch joining multiple collections can cause massive row growth.

Solutions depending on use case:

- Count `COUNT(DISTINCT o)` when appropriate.
- Run separate queries per collection.
- Use subqueries/aggregations at the right data grain.
- Fetch only associations genuinely needed.

**Do not assume `LEFT JOIN` is a safe way to join as many collections as desired.**

## 23. `INNER`/`LEFT JOIN` with `@ManyToMany` and `@ElementCollection`

### 23.1. Users and Roles Example

```java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles = new HashSet<>();
```

To find users having a specific role:

```sql
SELECT DISTINCT u
FROM AppUser u
JOIN u.roles r
WHERE r.name = :roleName
```

To list **all users** and their role counts:

```sql
SELECT u.id, COUNT(r)
FROM AppUser u
LEFT JOIN u.roles r
GROUP BY u.id
```

Even though the relationship uses an SQL join table, JPQL still references **`u.roles`**; the provider joins through the link table automatically.

### 23.2. `@ElementCollection` Example

A customer has multiple secondary emails:

```java
@ElementCollection
@CollectionTable(
    name = "customer_other_emails",
    joinColumns = @JoinColumn(name = "customer_id")
)
@Column(name = "email")
private Set<String> otherEmails = new HashSet<>();
```

JPQL:

```sql
SELECT c.id, e
FROM Customer c
LEFT JOIN c.otherEmails e
```

For customers without secondary emails, `e` can be null in a preserved row. `e` is a **basic `String` value**, not an entity with an `id`.

You can also join an embeddable collection:

```java
@ElementCollection
private Set<AddressValue> addresses;
```

```sql
SELECT c
FROM Customer c
JOIN c.addresses a
WHERE a.city = :city
```

Alias `a` is an embeddable element and `a.city` is its attribute. Distinguish joining an element collection from joining independent entities with identity.

### 23.3. `Map` with Keys and Values

Suppose:

```java
@ElementCollection
@CollectionTable(name = "customer_labels")
@MapKeyColumn(name = "label_key")
@Column(name = "label_value")
private Map<String, String> labels = new HashMap<>();
```

JPQL can join the map:

```sql
SELECT c.id, KEY(m), VALUE(m)
FROM Customer c
LEFT JOIN c.labels m
```

Where:

- `KEY(m)` accesses the Map key.
- `VALUE(m)` accesses the Map value.
- For customers with no map entries, expressions on the join alias can be null.

You cannot assume Map results have stable order just because the query uses `LEFT JOIN`; if ordering is needed, add an explicit `ORDER BY` on the appropriate key/value.

## 24. `INNER`/`LEFT JOIN` When a Single-Valued Relationship Is Nullable

Not every association is a collection.

Example:

```java
@Entity
public class SupportTicket {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(name = "assignee_id")
    private SupportAgent assignee;
}
```

If a ticket has no agent yet, `assignee` is null.

### 24.1. `INNER JOIN`

```sql
SELECT t.id, a.name
FROM SupportTicket t
INNER JOIN t.assignee a
```

Retrieves only tickets with a matching assignee. Unassigned tickets are dropped.

### 24.2. `LEFT JOIN`

```sql
SELECT t.id, a.name
FROM SupportTicket t
LEFT JOIN t.assignee a
```

Retrieves all tickets, including unassigned ones; those tickets return `a.name = null`.

Here, because `assignee` is a **single-valued association**, each ticket has at most one agent, so `JOIN` does not multiply tickets across a collection. This differs from one-to-many `Customer.orders`.

### 24.3. When FK Is Mandatory, INNER and LEFT Can Yield the Same Result

If `@ManyToOne(optional = false)` is paired with a `NOT NULL` FK and data obeys referential integrity, every order has a customer. In that case:

```sql
FROM PurchaseOrder o JOIN o.customer c
```

and:

```sql
FROM PurchaseOrder o LEFT JOIN o.customer c
```

may yield the same set of orders. However, that is a consequence of **constraints and data**, not because the two `JOIN` types are always synonymous.

---

## 25. `JOIN ... ON` Does Not Arbitrarily Replace Relationship Mapping

In raw SQL, we are used to writing:

```sql
SELECT c.*, o.*
FROM customers c
LEFT JOIN purchase_orders o
  ON o.customer_id = c.id;
```

In JPQL when an association exists:

```sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o
```

The provider already knows the join condition from `mappedBy`, `@JoinColumn`, and the mapping. `ON` in JPQL typically adds **extra join restrictions**:

```sql
LEFT JOIN c.orders o ON o.status = :paid
```

without repeating the FK condition.

### 25.1. What If Two Entities Have No Association?

Suppose `Customer` and `ExternalEvent` are not linked by a relationship field. You should not blindly assume every JPQL version/provider accepts SQL-style syntax:

```sql
-- Do not treat this as portable JPQL across all versions:
FROM Customer c LEFT JOIN ExternalEvent e ON e.customerCode = c.code
```

Support for unrelated entity/range joins depends on the Jakarta Persistence version and provider. For baseline portability, you can:

- Declare an association mapping if it represents a true domain relationship.
- Use multiple range variables with a `WHERE` condition for an equivalent **inner/cross join** when suitable.
- Use native SQL, a database view, or separate DTO queries when an outer join between unassociated sources is genuinely needed.
- Verify the exact capabilities of your JPQL/provider version.

Example combining multiple roots:

```sql
SELECT c, e
FROM Customer c, ExternalEvent e
WHERE e.customerCode = c.code
```

This behaves like a cross join filtered down to matching pairs; it **does not preserve customers without events** like a `LEFT JOIN`.

### 25.2. Entity Name Is Not Table Name

```java
@Entity(name = "Buyer")
@Table(name = "customers")
public class Customer {
    // ...
}
```

Then the query uses entity name `Buyer`:

```sql
SELECT b
FROM Buyer b
LEFT JOIN b.orders o
```

not `FROM customers` if that is only the SQL table name. Similarly, `b.orders` is the Java attribute name, not `purchase_orders`.

## 26. Null Semantics: Why a Seemingly Simple Comparison Can Drop Rows

SQL and JPQL have **`NULL`** to represent missing values and use three-valued logic in predicates:

- TRUE.
- FALSE.
- UNKNOWN.

When `LEFT JOIN` finds no child, expressions accessing the child alias are typically null. The expression:

```sql
o.status = :paid
```

on a row with `o = null` does not evaluate to TRUE, but to UNKNOWN under null comparison semantics. `WHERE` keeps only TRUE.

### 26.1. `IS NULL` vs. `= NULL`

Correct:

```sql
WHERE o.id IS NULL
```

Do not write:

```sql
WHERE o.id = NULL
```

because `= NULL` does not check for missing values in SQL/JPQL logic as intended.

### 26.2. `COALESCE` in Projections

Example:

```sql
SELECT c.name, COALESCE(o.status, :fallback)
FROM Customer c
LEFT JOIN c.orders o
```

For Bình, the fallback value can be used in the projection. With enums, ensure `:fallback` and expression types are compatible with the provider.

However:

```sql
WHERE COALESCE(o.status, :fallback) = :paid
```

is a **filtering predicate**, and can still alter which parents are retained. `COALESCE` does not automatically turn every `LEFT JOIN + WHERE` into "keep everything."

### 26.3. A `NULL` Child Field vs. `NULL` Due to No Child

An actual order might have an optional field that is null. When querying:

```sql
WHERE o.optionalNote IS NULL
```

the result can include:

1. Customers with no orders (so alias `o` is null).
2. Customers with an order whose `optionalNote` is null.

If the goal is "no orders," check the non-null child primary key `o.id IS NULL`, or use `IS EMPTY`/`NOT EXISTS`. Do not check an arbitrary optional field.

## 27. `ORDER BY` on Child Attributes Must Also Account for Nulls and Duplicates

Query:

```sql
SELECT c.name, o.id
FROM Customer c
LEFT JOIN c.orders o
ORDER BY c.name, o.id
```

is easy to inspect. However, different SQL dialects may sort `NULL` first or last by default.

If the application requires consistent ordering, specify sufficient sort criteria and verify database/provider behavior; do not rely on incidental row return order.

### 27.1. `ORDER BY o.id` Can Conflict with Unique Customer Lists

Even with `SELECT DISTINCT c`, sorting by `o.id` when a customer has multiple orders creates a semantic conflict: customer An has two `o.id` values, so which order should define An's single position?

For a list of **unique customers**, pick sort criteria belonging to `Customer` (`c.id`, `c.name`) or a well-defined aggregate (`MAX(o.createdAt)` if timestamps exist). Do not arbitrarily `ORDER BY` a multi-valued child field when sorting parents.

## 28. Multi-Condition Queries: Thinking Order Prevents Bugs

Suppose the requirement is:

> Return all customers whose name starts with "A", along with their `PAID` orders having total over 200000, if any.

One expression:

```sql
SELECT c.name, o.id, o.total
FROM Customer c
LEFT JOIN c.orders o
    ON o.status = :paid
   AND o.total > :minimum
WHERE c.name LIKE :prefix
ORDER BY c.id, o.id
```

Parameters:

```java
.setParameter("paid", OrderStatus.PAID)
.setParameter("minimum", new BigDecimal("200000.00"))
.setParameter("prefix", "A%")
```

Step-by-step interpretation:

1. `FROM Customer c` establishes the root customer set.
2. `LEFT JOIN c.orders o ON ...` joins only orders that are **both `PAID` and above the minimum total**.
3. Customers without matching orders still produce a row with `o = null`.
4. `WHERE c.name LIKE :prefix` filters the customer list by name.
5. `ORDER BY` defines result order.

If `o.total > :minimum` were moved into `WHERE`, customers without qualifying orders would be dropped, violating *along with orders if any*.

### 28.1. Ask Two Questions Before Writing a Predicate

- Does this predicate filter **which parents are allowed to appear**? If yes, it usually belongs in `WHERE`.
- Or does this predicate only decide **which children are joined while keeping the parent**? If yes, it usually belongs in `ON` of a `LEFT JOIN`.

This distinction does not cover every complex query, yet prevents most `JOIN` bugs when building dashboards and reports.

---

## 29. Performance: Join Type Affects Speed, Not Everything

There is no universal rule that `INNER JOIN` is always faster than `LEFT JOIN` in every database, or vice versa. The query optimizer can:

- Choose hash join, nested loop, or merge join.
- Reorder operations within semantic constraints.
- Eliminate redundant joins.
- Rewrite a `LEFT JOIN` into an `INNER JOIN` when a `WHERE` predicate guarantees null rows cannot survive.
- Use index scans or full scans depending on data size.

Therefore, choose `INNER`/`LEFT` primarily for **correct business results**, then measure and optimize using real query plans.

### 29.1. Foreign-Key Indexes

In the customer–order model, joins commonly traverse:

```sql
purchase_orders.customer_id = customers.id
```

An index on `purchase_orders.customer_id` typically helps when fetching orders by customer:

```sql
CREATE INDEX ix_orders_customer_id
ON purchase_orders(customer_id);
```

Not every RDBMS automatically indexes foreign keys; verify the schema. If a composite index starting with `customer_id` already exists, a redundant single-column index may be unnecessary.

### 29.2. Indexes for Child Filters

If you frequently run:

```sql
LEFT JOIN c.orders o ON o.status = :paid
```

at the SQL level, you can evaluate a composite index such as:

```sql
CREATE INDEX ix_orders_customer_status
ON purchase_orders(customer_id, status);
```

However, index column order depends on query patterns, selectivity, data distribution, and the database optimizer. Never assume this composite index always outperforms indexes on `status` or `customer_id` alone.

### 29.3. Distinguishing SQL Rows from Java Entity Objects

A `LEFT JOIN` query may return thousands of SQL rows for a few dozen parents. When projecting entities, the persistence context typically keeps **one managed object per entity identity**. That does not erase the network/hydration cost of processing those joined rows.

For high-volume list APIs:

- Select only needed fields using DTO projections.
- Avoid fetch joining unrelated collections.
- Avoid joining multiple independent collections.
- Inspect actual query plans and execution times.
- Enforce page limits and response size bounds.

### 29.4. Manage N+1 Separately from Choosing INNER/LEFT

A JPQL query using `JOIN` for filtering can still suffer N+1 when code later accesses a `LAZY` collection. Conversely, fetch joins can eliminate N+1 for a specific use case while creating SQL row explosion. Optimize for the actual workload rather than searching for a "best" `JOIN` keyword.

## 30. Practical Example with Fixed Data

### 30.1. Creating Data with JPA

Suppose `EntityManagerFactory emf` is configured for a persistence unit using resource-local transactions and entities `Customer` and `PurchaseOrder`.

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer an = new Customer("An");
    an.addOrder(new PurchaseOrder(
        OrderStatus.PAID,
        new BigDecimal("300000.00")
    ));
    an.addOrder(new PurchaseOrder(
        OrderStatus.DRAFT,
        new BigDecimal("100000.00")
    ));

    Customer binh = new Customer("Bình");
    // No orders.

    Customer chi = new Customer("Chi");
    chi.addOrder(new PurchaseOrder(
        OrderStatus.CANCELLED,
        new BigDecimal("70000.00")
    ));

    Customer dung = new Customer("Dũng");
    dung.addOrder(new PurchaseOrder(
        OrderStatus.PAID,
        new BigDecimal("250000.00")
    ));

    em.persist(an);
    em.persist(binh);
    em.persist(chi);
    em.persist(dung);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Database IDs will be assigned by the generator and **are not necessarily 1, 2, 3, 4**. The IDs used at the start of the lesson are purely illustrative table data for easy tracking.

### 30.2. Running the `INNER JOIN` Query

```java
EntityManager em = emf.createEntityManager();

try {
    List<Customer> result = em.createQuery(
        """
        SELECT DISTINCT c
        FROM Customer c
        JOIN c.orders o
        ORDER BY c.name
        """,
        Customer.class
    ).getResultList();

    for (Customer c : result) {
        System.out.println(c.getName());
    }
} finally {
    em.close();
}
```

Expected names:

```text
An
Chi
Dũng
```

### 30.3. Running the `LEFT JOIN` Query

```java
EntityManager em = emf.createEntityManager();

try {
    List<Customer> result = em.createQuery(
        """
        SELECT DISTINCT c
        FROM Customer c
        LEFT JOIN c.orders o
        ORDER BY c.name
        """,
        Customer.class
    ).getResultList();

    for (Customer c : result) {
        System.out.println(c.getName());
    }
} finally {
    em.close();
}
```

Expected names:

```text
An
Bình
Chi
Dũng
```

### 30.4. Running the `PAID` Count Using `ON`

```java
EntityManager em = emf.createEntityManager();

try {
    List<Object[]> counts = em.createQuery(
        """
        SELECT c.name, COUNT(o)
        FROM Customer c
        LEFT JOIN c.orders o ON o.status = :paid
        GROUP BY c.id, c.name
        ORDER BY c.name
        """,
        Object[].class
    )
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();

    for (Object[] row : counts) {
        String name = (String) row[0];
        Long paidCount = (Long) row[1];

        System.out.println(name + ": " + paidCount);
    }
} finally {
    em.close();
}
```

Expected output:

```text
An: 1
Bình: 0
Chi: 0
Dũng: 1
```

Note that test/seed code in real systems must clean up data, avoid depending on generated identity order, and use isolated test databases/schemas.

## 31. Integration Tests: Verify Cases Without Relationships Too

A `JOIN` query should never be tested only on data where every parent has children, because `INNER` and `LEFT` can produce identical results there and hide bugs.

### 31.1. Test `INNER JOIN` Excludes Customers Without Orders

With the fixture from section 30:

```java
@Test
void innerJoinReturnsOnlyCustomersWithOrders() {
    List<String> names = em.createQuery(
        """
        SELECT DISTINCT c.name
        FROM Customer c
        JOIN c.orders o
        ORDER BY c.name
        """,
        String.class
    ).getResultList();

    assertEquals(
        List.of("An", "Chi", "Dũng"),
        names
    );
}
```

### 31.2. Test `LEFT JOIN` Keeps Customers Without Orders

```java
@Test
void leftJoinKeepsCustomersWithoutOrders() {
    List<String> names = em.createQuery(
        """
        SELECT DISTINCT c.name
        FROM Customer c
        LEFT JOIN c.orders o
        ORDER BY c.name
        """,
        String.class
    ).getResultList();

    assertEquals(
        List.of("An", "Bình", "Chi", "Dũng"),
        names
    );
}
```

### 31.3. Test `ON` Keeps Customers Without `PAID` Orders

```java
@Test
void leftJoinOnConditionKeepsZeroPaidCount() {
    List<Object[]> rows = em.createQuery(
        """
        SELECT c.name, COUNT(o)
        FROM Customer c
        LEFT JOIN c.orders o ON o.status = :paid
        GROUP BY c.id, c.name
        ORDER BY c.name
        """,
        Object[].class
    )
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();

    Map<String, Long> counts = new LinkedHashMap<>();

    for (Object[] row : rows) {
        counts.put((String) row[0], (Long) row[1]);
    }

    assertEquals(1L, counts.get("An"));
    assertEquals(0L, counts.get("Bình"));
    assertEquals(0L, counts.get("Chi"));
    assertEquals(1L, counts.get("Dũng"));
}
```

These tests use JUnit 5 `@Test` and `Assertions.assertEquals`, along with `List`, `Map`, and `LinkedHashMap` from `java.util`.

**Crucial fixture detail:** include both a customer **with no orders** (Bình) and a customer **with orders, none of which are `PAID`** (Chi). Without Chi, a buggy query like `LEFT JOIN ... WHERE o.status = PAID OR o IS NULL` might still pass the test.

### 31.4. Test Other Edge Cases

When a domain has multiple associations, verify:

- Parents with 0, 1, and multiple children.
- Children whose status does not match the `ON` condition.
- Single-valued relationships equal to `null`.
- Multi-hop joins where an intermediate association is null.
- Joining two collections causing row multiplication.
- Aggregate `COUNT` returning `0`.
- Paginated queries not duplicating parents unexpectedly.
- DTO results for null child aliases not throwing NPE.
- Fetch joins genuinely loading collections rather than relying on incidental lazy loading.

## 32. Common Mistakes When Using `INNER`/`LEFT JOIN`

| Symptom | Cause | Fix |
|---|---|---|
| Customers without orders disappear | Used `INNER JOIN` instead of `LEFT JOIN`. | Use `LEFT JOIN` to retain all customers. |
| Used `LEFT JOIN` yet customers without orders still disappear | `WHERE o.status = ...` drops rows with `o = null`. | Move child filter into `ON` when parents must stay. |
| Added `OR o IS NULL` yet customer with only `CANCELLED` order disappears | `LEFT JOIN` does not emit a null row when a non-matching child exists. | Use `LEFT JOIN ... ON status=...` or `NOT EXISTS`. |
| Same customer repeats multiple times | One-to-many join creates one row per child. | Use `DISTINCT c` for unique parents or aggregate appropriately. |
| `DISTINCT c.id, o.id` still has multiple rows per customer | `DISTINCT` applies to the whole tuple; order IDs differ. | Pick the right projection; use `DISTINCT c` for unique entities. |
| Order count for empty customer shows 1 | Used `COUNT(c)` or `COUNT(*)` after `LEFT JOIN`. | Use `COUNT(o)` or `COUNT(o.id)`. |
| Report drops customers with 0 `PAID` orders | Filtered `o.status` in `WHERE` before `GROUP BY`. | Move predicate to `ON` of `LEFT JOIN`. |
| `SUM` does not return 0 for empty customer | SQL `SUM` over all nulls returns null. | Use `COALESCE` or handle null in DTO. |
| `c.orders.status` is invalid | `orders` is a collection, not a single-valued object. | `JOIN c.orders o` then use `o.status`. |
| JPQL rejects `purchase_orders` | Used SQL table name instead of entity name. | Use `PurchaseOrder` and Java property paths. |
| JPQL rejects `customer_id` | Used SQL FK column name in JPQL path. | Use `o.customer` or `c.orders`. |
| `SELECT c, o` throws NPE reading order | Right-hand alias can be null in `LEFT JOIN`. | Handle null in Java/DTO. |
| Joined to filter, yet accessing collection triggers N+1 | Regular `JOIN` does not force association fetching. | Use fetch join/entity graph/batch/DTO per use case. |
| `INNER FETCH JOIN` drops customers without orders | Inner join semantics still apply to fetch. | Use `LEFT JOIN FETCH` if empty customers must remain. |
| Alias/predicate on fetch join leaves collection incomplete | Standard fetch join has restrictions; provider extensions can partially load collections. | Separate filter and fetch queries; use DTO if only filtered children are needed. |
| Paginating fetch join returns fewer parents than `pageSize` | Collection `JOIN` multiplies SQL rows; row limit != entity limit. | Paginate parent IDs first, then fetch in step two. |
| Abnormally large count/sum results | Joining multiple collections multiplies combinations. | Place `DISTINCT` carefully, use subqueries, or separate aggregates. |
| Downstream `INNER JOIN` drops parents kept by upstream `LEFT JOIN` | Later path requires earlier object to exist. | Use `LEFT JOIN` consistently along every preserved hop. |
| Filtering nullable association via path traversal drops rows | Implicit join has inner semantics. | Use explicit `LEFT JOIN` when nulls must be kept. |
| `WHERE child.field IS NULL` selects rows that do have a child | That field can be null even when the child exists. | Check non-null child ID or use `NOT EXISTS`/`IS EMPTY`. |
| Switching `INNER` to `LEFT` still gives wrong report | Wrong grain, predicate, or projection/aggregation. | Analyze intermediate rows before `GROUP BY`, `WHERE`, and `DISTINCT`. |
| Custom JPQL `ON` fails on older provider | JPQL/provider version lacks desired syntax. | Check version, use subqueries/portable mappings, or native SQL. |
| Query slow when `LEFT JOIN`ing many children | Large graph, missing indexes, unnecessary fetching. | Use projections, FK indexes, right-grain pagination, and inspect execution plans. |

## 33. Workflow for Choosing a JOIN Type in a Use Case

Before writing JPQL, answer in order:

**Step 1 — Which entity is the root set?**

For example, `Customer` is the root if listing all customers. `PurchaseOrder` is the root if listing all orders.

**Step 2 — Must root entities be retained even when the relationship is empty?**

- No -> `INNER JOIN` may fit.
- Yes -> start with `LEFT JOIN`.

**Step 3 — Does the predicate filter the parent or the joined child?**

- Filter parent -> usually `WHERE c...`.
- Select only matching children while still keeping the parent -> usually `ON o...` on `LEFT JOIN`.

**Step 4 — Is the result an entity, tuple, or summary?**

- Unique parent -> `SELECT DISTINCT c` or `EXISTS`.
- Parent-child rows -> `SELECT c, o` / DTO.
- Counts -> `COUNT(child)` and `GROUP BY`.
- Non-existence check -> `IS EMPTY` or `NOT EXISTS`.

**Step 5 — Does the collection need to be loaded into the entity?**

- Only filtering/counting -> regular `JOIN` or subquery.
- Need full entity graph -> `JOIN FETCH`/entity graph per use case.

**Step 6 — Is pagination or joining multiple collections involved?**

If yes, analyze row multiplication. Do not assume `setMaxResults` on a collection fetch join paginates parents accurately.

**Step 7 — Test with empty relationships and non-matching children.**

These two cases are the most critical tests to distinguish a proper `LEFT JOIN` from a filter that accidentally turns it into an `INNER JOIN`.

## 34. Short Exercises with Solutions

### Exercise 1: Fetch Only Customers Who Have Orders

**Requirement:** exclude Bình; each customer once.

```sql
SELECT DISTINCT c
FROM Customer c
INNER JOIN c.orders o
```

Result: An, Chi, Dũng.

### Exercise 2: Fetch All Customers and All Orders, Including Empty Customers

```sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o
ORDER BY c.id, o.id
```

Result: 5 joined rows, including `(Bình, null)`.

### Exercise 3: All Customers and Only `PAID` Orders If Any

```sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
ORDER BY c.id, o.id
```

With `PAID`: An–101, Bình–null, Chi–null, Dũng–104.

### Exercise 4: Only Customers with `PAID` Orders

```sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
```

Result: An, Dũng.

### Exercise 5: Customers Who Have Never Placed an Order

```sql
SELECT c
FROM Customer c
WHERE c.orders IS EMPTY
```

Result: Bình.

### Exercise 6: Customers with **No `PAID` Orders** at All

```sql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

Result: Bình, Chi.

### Exercise 7: Count Orders for Every Customer

```sql
SELECT c.name, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id, c.name
```

Result: An 2, Bình 0, Chi 1, Dũng 1.

### Exercise 8: Count `PAID` Orders for Every Customer

```sql
SELECT c.name, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id, c.name
```

Result: An 1, Bình 0, Chi 0, Dũng 1.

### Exercise 9: Load Customers with All Orders, Keeping Empty Customers

```sql
SELECT DISTINCT c
FROM Customer c
LEFT JOIN FETCH c.orders
```

Choose `LEFT JOIN FETCH` because the goal is **loading the collection** while keeping customers without orders. Avoid using directly on large pages without analyzing pagination.

### Exercise 10: Unassigned Support Tickets

Suppose `SupportTicket.assignee` is an optional association.

```sql
SELECT t
FROM SupportTicket t
LEFT JOIN t.assignee a
WHERE a.id IS NULL
```

Retrieves only tickets without an assignee. You can also use a direct path check `t.assignee IS NULL` when supported by your provider/JPQL mapping; the main point remains **not using `INNER JOIN`** when searching for an absent relationship.

## 35. Self-Check Questions

**1. What does `JOIN` without `INNER` or `LEFT` mean?**

In JPQL association joins, `JOIN` without a modifier means **inner join**.

**2. Does `LEFT JOIN` always produce one row per parent?**

No. It keeps at least one row per parent when no child matches, yet parents with multiple children produce multiple joined rows.

**3. Why does Bình not appear with `INNER JOIN c.orders`?**

Because Bình has no orders, so there is no matching customer–order pair to retain.

**4. In `LEFT JOIN c.orders o`, what is alias `o` when a customer has no orders?**

It represents an absent right-hand side in the preserved row; expressions like `o.id` evaluate to null.

**5. Why can `WHERE o.status = PAID` make `LEFT JOIN` lose Bình?**

Because comparing an attribute of a null alias does not evaluate to TRUE, so `WHERE` drops the preserved row.

**6. How do you fix it so every customer appears while joining only `PAID` orders?**

`LEFT JOIN c.orders o ON o.status = :paid`.

**7. Why does adding `OR o IS NULL` in `WHERE` still fail to keep Chi?**

Because Chi has a `CANCELLED` order, so `LEFT JOIN` creates a row where `o` is non-null, which fails `PAID`; no null-padded fallback row is generated.

**8. Do `INNER JOIN` and `LEFT JOIN` always make Hibernate/JPA providers fetch the collection?**

No. Regular `JOIN`s serve querying; `JOIN FETCH` or an equivalent fetch plan is needed to actually load the association.

**9. To fetch orders while keeping Bình, use `JOIN FETCH` or `LEFT JOIN FETCH`?**

Use `LEFT JOIN FETCH c.orders`.

**10. Why can `COUNT(c)` return `1` for Bình in a `LEFT JOIN`?**

Because Bình's customer row still exists even though the order alias is null; `COUNT(c)` counts non-null customers, not orders.

**11. Which expression counts orders accurately in a left join?**

`COUNT(o)` or `COUNT(o.id)`, with `GROUP BY` on the parent.

**12. Does `SELECT DISTINCT c, o` guarantee each customer appears once?**

No. Two tuples with the same customer and different orders are still distinct. For unique parents, project the parent and deduplicate accordingly.

**13. When joining two independent collections, what can happen?**

Row multiplication: the number of combinations can equal the product of both collection sizes for the same parent, skewing `COUNT`/`SUM` and increasing overhead.

**14. Is `c.orders.status` valid syntax to filter status?**

No, because `orders` is a collection-valued relationship. You need `JOIN c.orders o` and then `o.status`.

**15. When might `NOT EXISTS` be more appropriate than `JOIN`?**

When you only need to test whether matching children exist or not, without needing child data in the projection.

**16. Does `JOIN c.orders o` join the `purchase_orders` table by SQL name?**

JPQL joins via the **`orders` association property** in JPA metadata; the provider determines actual SQL table and column names.

**17. Can a downstream `INNER JOIN` drop parents previously kept by an upstream `LEFT JOIN`?**

Yes. For instance, `LEFT JOIN c.orders o JOIN o.lines l` can exclude parents without orders or orders without lines.

**18. Should you use a collection `JOIN FETCH` and paginate directly?**

Be very careful; joining multiplies SQL rows, which can prevent pagination from matching parent count. Usually paginate parent IDs first, then fetch separately.

## 36. Summary

**`INNER JOIN` and `LEFT JOIN` in JPQL differ in whether the left-hand entity is preserved when the association has no matching elements.**

Two fundamental templates:

```sql
-- Only customers with orders:
SELECT DISTINCT c
FROM Customer c
INNER JOIN c.orders o
```

```sql
-- All customers, including those without orders:
SELECT DISTINCT c
FROM Customer c
LEFT JOIN c.orders o
```

When there is a condition on the child side, remember to distinguish:

```sql
-- Only customers with PAID orders:
SELECT DISTINCT c
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :paid
```

versus:

```sql
-- Keep all customers, join PAID orders if any:
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
```

This is **the most common error-prone distinction** in reports that must retain parents with zero counts.

Principles to remember:

1. **`INNER JOIN` drops parents without matching children; `LEFT JOIN` keeps those parents with a null child alias.**
2. **`WHERE` on a child alias can filter out null rows**, preventing `LEFT JOIN` from retaining all parents in the final output.
3. **`ON` restricts joined children while preserving parents** when using `LEFT JOIN`.
4. **Collection joins can produce multiple rows per parent**; choose `DISTINCT`, `COUNT(child)`, `GROUP BY`, or `EXISTS` according to exact requirements.
5. **`JOIN` and `JOIN FETCH` have different purposes**. Fetch joins load associations, yet require care around pagination and multiple collections.
6. **JPQL joins along entity associations**, not SQL table names; implicit joins during association traversal can also carry inner semantics.
7. **Test parents without children and parents whose children all fail the filter**. These two cases validate `LEFT JOIN + ON/WHERE` semantics.

Core question before choosing:

> **If an entity on the left has no related object matching the condition, does the business requirement still want it to appear?**

If the answer is **no**, think `INNER JOIN` or `EXISTS`. If the answer is **yes**, think **`LEFT JOIN`**, and carefully check `ON`/`WHERE` predicates so you do not lose the records you meant to keep.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1 — Query Language](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html#query-language)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Jakarta Persistence API — `JoinType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/jointype)
- [Jakarta Persistence API — Criteria `Join`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/join)
