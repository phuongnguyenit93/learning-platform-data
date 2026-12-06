# Writing Subqueries Within Standard JPQL

A **subquery** is a query nested inside another query, allowing the outer query to use its result within a condition. In Java applications using JPA, subqueries are very useful for expressing questions such as:

- Which customers **already have at least one** paid order?
- Which customers **have never** placed an order?
- Which order has the **largest total amount within the same customer group**?
- Which products have a price **higher than every** product in another group?
- Which orders belong to customers meeting a condition determined by a separate query?

JPQL allows writing these kinds of conditions over **Java entities and attributes**, without using SQL table names directly.

However, when speaking of **within standard JPQL**, keep one decisive limitation in mind:

> **In standard JPQL, subqueries are used in conditional clauses `WHERE` and `HAVING`; do not treat subqueries in `FROM` or in the `SELECT` list as portable JPQL syntax.** Some Hibernate HQL versions or database SQL dialects additionally support `FROM (SELECT ...)`, CTEs, lateral joins, or scalar subqueries in SELECT, but those are capabilities that must be separated from the standard JPQL contract.

Beyond subquery placement, you also need to understand **uncorrelated vs correlated subqueries**, `EXISTS`/`NOT EXISTS`, `IN`/`NOT IN`, `ALL`/`ANY`/`SOME`, comparisons with aggregate results, alias scope, NULL handling, parameter binding, and performance implications.

This lesson belongs to the **Advanced JPQL** chapter of the **Data Persistence Relational Access ORM JPA** module. The examples use Jakarta Persistence and an order model to focus on rules portable across multiple JPA providers.

## 1. Reminder: JPQL Works with Entities, Not Tables

Suppose the database has three tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    payment_status VARCHAR(20) NOT NULL,
    paid_amount NUMERIC(19, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

In JPA, these map to entities `Customer`, `PurchaseOrder`, and `Payment`. Example relationships:

```text
Customer (1) ----- (N) PurchaseOrder (1) ----- (N) Payment
   id                        customer_id                  order_id
```

JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id = :customerId
```

uses:

- `PurchaseOrder`: the JPA entity name;
- `o`: entity alias;
- `o.customer.id`: path through Java attributes;
- `:customerId`: named parameter bound from Java.

Do not write SQL directly like `purchase_orders.customer_id` when the query is compiled as JPQL. When adding subqueries, this rule **still applies**.

## 2. Running Entity Model

Example `Customer`:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "active", nullable = false)
    private boolean active;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public boolean isActive() { return active; }
}
```

Example `PurchaseOrder`:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<Payment> payments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
```

Example `Payment`:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "payments")
public class Payment {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Enumerated(EnumType.STRING)
    @Column(name = "payment_status", nullable = false)
    private PaymentStatus paymentStatus;

    @Column(name = "paid_amount", nullable = false)
    private BigDecimal paidAmount;

    protected Payment() {}
}
```

Two enums:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}

public enum PaymentStatus {
    PENDING, SUCCESS, FAILED
}
```

The classes above omit business constructors and many accessors to focus on queries. The JPQL examples use the **exact Java field names** `customer`, `orders`, `payments`, `status`, `paymentStatus`, and `totalAmount`.

## 3. Structure of a Subquery

Example finding customers who already have a `PAID` order:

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

There are two parts:

**Outer query:**

```jpql
SELECT c FROM Customer c
```

Defines the result to return: `Customer` entities.

**Subquery:**

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.customer = c
  AND o.status = :paidStatus
```

Finds `PurchaseOrder` entities satisfying the condition.

In `EXISTS`, the outer query only needs to know **whether the subquery has at least one row**, without needing the list of those order IDs as a final result.

`o.customer = c` forms a **correlated subquery** because alias `c` belongs to the outer query yet is referenced from the subquery.

Diagram:

```mermaid
flowchart TD
    A[Outer query iterates Customer c] --> B[Subquery checks PurchaseOrder o]
    B --> C{o.customer = c and status = PAID?}
    C -->|At least one row exists| D[EXISTS is true: keep c]
    C -->|No rows| E[EXISTS is false: drop c]
```

The exact SQL is determined by the JPA provider, and may be executed by the database optimizer via a semi-join or another strategy. Do not assume every customer necessarily generates a separate SQL statement.

## 4. Portable Limit: Subqueries Only in `WHERE` and `HAVING`

With standard JPQL, typical usage:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

Or:

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
JOIN c.orders o
GROUP BY c.id
HAVING COUNT(o) > (
    SELECT COUNT(x)
    FROM PurchaseOrder x
    WHERE x.status = :status
)
```

Do not treat the following approaches as portable standard JPQL:

```sql
-- Derived table in FROM: SQL/HQL extension, not portable JPQL.
SELECT x.customer_id, x.total
FROM (
    SELECT customer_id, COUNT(*) AS total
    FROM purchase_orders
    GROUP BY customer_id
) x;
```

```sql
-- Scalar subselect in SELECT: may be supported by SQL/HQL,
-- but should not be treated as standard JPQL.
SELECT c.id,
       (SELECT COUNT(*)
        FROM purchase_orders o
        WHERE o.customer_id = c.id)
FROM customers c;
```

```sql
-- CTEs and window functions are common SQL features.
WITH ranked AS (...) SELECT ...
```

The snippets above use SQL syntax to illustrate **syntax forms that cannot be copied verbatim into standard JPQL**.

### Alternatives When Calculations Are Needed in SELECT

If you want customer ID and order count, you can use join and aggregate:

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
```

If a complex query with derived tables, CTEs, or window functions is required, consider:

- rewriting into JPQL `JOIN`/`GROUP BY`/`HAVING` or a subquery in `WHERE`;
- using the Criteria API if dynamic conditions are hard to assemble;
- using **native SQL** for genuinely necessary database-specific capabilities;
- splitting into intentional query steps if cost/transaction boundaries allow.

Do not confuse **Hibernate HQL** with **standard JPQL**. Hibernate may permit extended features in current versions; a query running on Hibernate does not prove portability to EclipseLink or another provider.

## 5. `EXISTS`: Checking for at Least One Result

Classic case: customers with at least one order.

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

Read in business terms:

> "Fetch Customer `c` if there exists a PurchaseOrder `o` belonging to that exact Customer."

With Hibernate/JPA, Java code:

```java
String jpql = """
    select c
    from Customer c
    where exists (
        select o.id
        from PurchaseOrder o
        where o.customer = c
    )
    """;

List<Customer> customers = entityManager
    .createQuery(jpql, Customer.class)
    .getResultList();
```

In `EXISTS`, the specific value of `SELECT o.id` does not determine true/false; **the existence of at least one row** determines it.

### Why Is `EXISTS` Often Better Than Join When Only Checking Existence?

A join alternative:

```jpql
SELECT c
FROM Customer c
JOIN c.orders o
```

A customer with three orders can appear multiple times in the query result at the join-row level. Depending on how the provider materializes results, the application may need `DISTINCT` to obtain a deduplicated customer set.

With `EXISTS`:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o WHERE o.customer = c
)
```

the outer query still has one candidate `c` per customer, and the subquery is merely an existence check. There is no need to multiply rows by order count just to express this condition.

**Do not claim EXISTS is always faster than JOIN.** The database optimizer may transform both into equivalent or different plans depending on indexes, statistics, and cardinality. The primary benefit first and foremost is **clear semantics and avoiding unnecessary result duplication**.

## 6. `EXISTS` with Multiple Conditions and Parameters

Fetch customers with `PAID` orders since a specified date:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
      AND o.createdAt >= :fromTime
)
```

Java:

```java
LocalDateTime from =
    LocalDateTime.of(2026, 1, 1, 0, 0);

TypedQuery<Customer> query = entityManager.createQuery(
    """
    select c
    from Customer c
    where exists (
        select o.id
        from PurchaseOrder o
        where o.customer = c
          and o.status = :paidStatus
          and o.createdAt >= :fromTime
    )
    """,
    Customer.class
);

query.setParameter("paidStatus", OrderStatus.PAID);
query.setParameter("fromTime", from);

List<Customer> result = query.getResultList();
```

Subquery parameters **are bound on the same outer Query/TypedQuery**. There is no separate `Query` object for the parenthesized inner string.

If `:paidStatus` is used in both the outer query and the subquery, it is still the same named parameter within the JPQL statement.

## 7. `NOT EXISTS`: Finding Records Without Matching Links

Fetch customers who have never placed an order:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

Accurate reading: "There does not exist any order with `o.customer = c`."

Contrast with:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status <> :paidStatus
)
```

The second query retrieves customers who have **at least one non-PAID order**, which is completely different from "never had a PAID order".

### Finding Customers Without Any PAID Orders

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
```

Results can include:

- customers with no orders at all;
- customers with only `NEW` or `CANCELLED` orders;
- customers with many orders, none of which are `PAID`.

This is the **anti-existence** pattern, very useful for finding entities where "business activity has not yet occurred".

## 8. A Major Logic Bug: Scoping `NOT EXISTS` Conditions Incorrectly

Wanting to find customers without a PAID order, the correct query:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paidStatus
)
```

An easy mistake:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
AND c.active = true
```

Wrong for the original requirement because it excludes **every customer with any order**, not just customers with PAID orders.

Another wrong query:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :paidStatus
)
```

Missing `o.customer = c`, the subquery becomes uncorrelated. Whenever the database has **any** PAID order, `NOT EXISTS` becomes false for **all** customers. This missing-correlation bug is especially dangerous: the query executes completely validly yet returns wrong business results.

## 9. Uncorrelated vs Correlated Subqueries

### Uncorrelated Subquery

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > (
    SELECT AVG(x.totalAmount)
    FROM PurchaseOrder x
)
```

The subquery computes the average total amount across **all orders**, without referencing outer alias `o`. The average value has the same meaning for every outer query row.

### Correlated Subquery

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > (
    SELECT AVG(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

Here `o.customer` references **the current order in the outer query**. The subquery computes the average of orders **belonging to the same Customer** as the order being evaluated.

Key differences:

| Criterion | Uncorrelated | Correlated |
|---|---|---|
| References outer query alias? | No | Yes |
| Comparison meaning | One independent dataset | Dataset varies by outer row/group |
| Example | Compare order to system-wide average | Compare order to same-Customer average |
| SQL plan | Database can compute subquery independently per plan | Database may decorrelate, semi-join, or evaluate via another strategy |
| Common risk | Forgetting correlation so condition applies uniformly to every row | Wrong alias/relationship correlation, producing unintended logic |

**Correlation is a logical relationship between two query scopes**, not a statement that the Java application will fire N SQL statements for N entities. The database typically receives a single SQL statement translated from JPQL by the provider and optimizes the execution plan itself.

## 10. Alias Scope: Outer Alias and Inner Alias

Valid example:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

Here:

- `c` is declared in the outer query.
- `o` is declared in the inner query.
- The inner query **can reference** `c` in a correlated predicate.
- The outer query **cannot use** alias `o` outside the subquery parentheses, because `o` is scoped only to the subquery.

Invalid example:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
ORDER BY o.id
```

`ORDER BY o.id` uses an alias that only exists inside the subquery, so it is out of scope and invalid.

### Avoid Reusing the Same Alias at Two Levels

Avoid writing things like:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :status
)
```

Even if shadowing/scoping rules are interpreted by some providers, this confuses readers about which `o` is outer or inner and can accidentally drop correlation.

Give distinct aliases:

```jpql
SELECT outerOrder
FROM PurchaseOrder outerOrder
WHERE EXISTS (
    SELECT candidate.id
    FROM PurchaseOrder candidate
    WHERE candidate.customer = outerOrder.customer
      AND candidate.status = :status
)
```

Clear alias names are an effective error-prevention habit when queries have multiple levels.

## 11. `IN (subquery)`: Filtering by a Value Set Computed from Another Query

Suppose you want orders belonging to active customers:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id IN (
    SELECT c.id
    FROM Customer c
    WHERE c.active = true
)
```

The subquery returns **one column of IDs** for active Customers. The outer query retains orders whose `customer.id` is in that set.

This can be written equivalently using join/path navigation:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.active = true
```

Therefore, **do not use a subquery merely to express a simple relationship path traversal**. Subqueries are worth considering when the predicate genuinely requires a meaningful intermediate result set.

### `IN` with Multiple Statuses

```jpql
SELECT c
FROM Customer c
WHERE c.id IN (
    SELECT o.customer.id
    FROM PurchaseOrder o
    WHERE o.status IN :statuses
)
```

Java:

```java
List<Customer> customers = entityManager.createQuery(
    """
    select c
    from Customer c
    where c.id in (
        select o.customer.id
        from PurchaseOrder o
        where o.status in :statuses
    )
    """,
    Customer.class
)
.setParameter(
    "statuses",
    List.of(OrderStatus.NEW, OrderStatus.PAID)
)
.getResultList();
```

There are **two kinds of IN** here:

1. `c.id IN (SELECT ...)`: results from a **subquery**.
2. `o.status IN :statuses`: a **collection parameter** bound from Java.

Both are semantically valid, though the source of the value set and optimization options differ.

### Left-Hand Value Type and Subquery Type Must Be Compatible

If the outer expression is `Long`:

```jpql
c.id IN (SELECT o.customer.id FROM PurchaseOrder o)
```

then the subquery selects an ID of compatible type.

Do not write:

```jpql
c.id IN (
    SELECT o
    FROM PurchaseOrder o
)
```

because the outside is a Long ID while the inside is a PurchaseOrder entity. Choose a type-compatible expression, typically an entity ID or scalar value.

## 12. `EXISTS` or `IN` When Checking Relationships?

Two queries can express the same business meaning "customers with a PAID order":

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
```

```jpql
SELECT c
FROM Customer c
WHERE c.id IN (
    SELECT o.customer.id
    FROM PurchaseOrder o
    WHERE o.status = :status
)
```

Comparison:

| Characteristic | `EXISTS` | `IN (subquery)` |
|---|---|---|
| Condition | Subquery returns at least one row | Outer value is in subquery value set |
| Correlation required? | No, though commonly used in this case | Not required |
| Subquery projection | Does not decide true/false; only row existence matters | **Crucial**, must match type of left-hand expression |
| Can become semijoin? | Database optimizer can do it | Database optimizer can do it |
| NULL risk | `EXISTS` checks row presence, not `IN` NULL matching | `IN` is subject to NULL logic in result set |
| Expressing "has at least one" | Very direct | Works, though sometimes more indirect |

For "customer has at least one order of their own", `EXISTS` is usually easier to read. For filtering against a set of values queried elsewhere, `IN` can feel more natural.

**Do not assume one choice always performs better**: inspect the translated SQL and execution plan on the actual database.

## 13. `NOT IN (subquery)` and the `NULL` Trap

Suppose you want orders without a successful payment:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id NOT IN (
    SELECT p.order.id
    FROM Payment p
    WHERE p.paymentStatus = :success
)
```

If `p.order.id` is always non-NULL per mapping/database and the subquery behaves properly, this can express the requirement.

However, **NOT IN carries a major trap when the subquery set contains NULL**. In SQL three-valued logic, if the result set contains NULL, `x NOT IN (...)` evaluates to UNKNOWN even when `x` equals none of the other values; WHERE filters only retain TRUE.

Illustrative SQL example:

```sql
-- Logically, NOT IN with NULL may fail to return
-- rows that we think are "not in the set".
WHERE order_id NOT IN (10, 20, NULL)
```

In the Payment model above, `p.order` is required and the FK is non-null, so NULL in `p.order.id` is constrained away. Still, in other schemas/mappings or when a subquery selects a nullable scalar, the trap remains.

### `NOT EXISTS` Is Usually Clearer

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT p.id
    FROM Payment p
    WHERE p.order = o
      AND p.paymentStatus = :success
)
```

Accurate reading: "Select order if no SUCCESS payment exists for that order."

Because the comparison is `p.order = o` in a correlated predicate, we avoid relying on `NOT IN` semantics over a scalar set that could contain NULL.

**Rule:** when expressing "no related element satisfies a condition", consider `NOT EXISTS` first; if using `NOT IN`, check nullability of the subquery values.

## 14. Subqueries Returning a Single Value: `MAX`, `MIN`, and `AVG`

A common pattern uses an aggregate so the subquery produces a comparison value.

### Orders Whose Total Amount Equals the Maximum for the Same Customer

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount = (
    SELECT MAX(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

Here:

- Each order `o` has a customer.
- The subquery examines orders `x` of the same customer.
- `MAX(x.totalAmount)` returns a single maximum value.
- The outer query keeps orders whose `totalAmount` equals that maximum.

**If two orders tie for the highest total amount, both are returned.** The query does not automatically pick "a single order" on ties.

### Orders Whose Total Amount Is Higher Than the Same Customer's Average

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > (
    SELECT AVG(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

`AVG` has a return type governed by JPA aggregate rules (usually `Double` for numeric types). The database/provider handles comparing it with the `BigDecimal` field; where strict arithmetic/type precision is required, test the query on the target provider and database.

### Aggregate Return Types

| JPQL Expression | Meaning | Type/Characteristics |
|---|---|---|
| `COUNT(x)` | Record count | `Long` per JPA |
| `MAX(x.totalAmount)` | Maximum value | Type based on attribute, here usually `BigDecimal` |
| `MIN(x.totalAmount)` | Minimum value | Same as `MAX` |
| `AVG(x.totalAmount)` | Average | Typically `Double` |
| `SUM(x.totalAmount)` | Sum | Type per JPA aggregate rules; with `BigDecimal` usually `BigDecimal` |

Note results when no rows match: `COUNT` is normally 0, while `MAX`/`MIN`/`SUM`/`AVG` over an empty set normally produce NULL under SQL aggregate semantics.

## 15. Scalar Subqueries Must Meaningfully Produce One Value

This query is problematic:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount = (
    SELECT x.totalAmount
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

If a customer has multiple orders, the subquery can return **multiple values**, whereas `= (subquery)` requires a single scalar value. The database may throw an error like "subquery returned more than one row" or an equivalent runtime error.

Fixes depending on goal:

- Want to compare with **the maximum value** → use `MAX(...)`.
- Want to compare with **at least one value** → use `= ANY (subquery)` or `IN (subquery)` where appropriate.
- Want to compare with **every value** → use `= ALL` or another operator with ALL.
- Just want to know **whether rows exist** → `EXISTS`.
- Want a single specific order by tie-breaker → consider `NOT EXISTS` with detailed comparison conditions, or a database-specific `ROW_NUMBER` solution.

Do not call `setMaxResults(1)` on the outer query expecting it to limit rows **inside the subquery**. Outer `TypedQuery` pagination does not govern subquery cardinality.

## 16. `ALL`: Comparing Against All Subquery Values

Example: fetch orders with a total amount larger than **every PAID order** of other customers:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > ALL (
    SELECT x.totalAmount
    FROM PurchaseOrder x
    WHERE x.status = :paidStatus
      AND x.customer <> o.customer
)
```

Meaning:

- The subquery returns total amounts of PAID orders belonging to other customers.
- Outer `o` is kept if `o.totalAmount` is greater than **all** returned values.

If the subquery returns an empty set, `> ALL (empty set)` evaluates to TRUE under quantifier semantics over empty sets. This can be surprising: an order may satisfy the condition simply because there are no reference orders.

### Compared with `MAX`

In many cases, the condition:

```jpql
o.totalAmount > ALL (
    SELECT x.totalAmount
    FROM PurchaseOrder x
    WHERE x.status = :paidStatus
)
```

is similar to:

```jpql
o.totalAmount > (
    SELECT MAX(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.status = :paidStatus
)
```

but **not completely identical with empty sets or NULLs**. When the set is empty, `MAX` returns NULL and `> NULL` is UNKNOWN, whereas `> ALL (empty set)` is TRUE. If NULLs exist, semantics must also be checked carefully.

Do not mechanically replace `ALL` with `MAX` if edge-case behavior matters.

### When `ALL` Is Useful

- "Greater than all results in a group."
- "Smaller than every active threshold."
- "Record's value exceeds every benchmark in a dynamic set."

However, `EXISTS`/`NOT EXISTS` with negated predicates are often easier to express when comparisons and specific null rules must be controlled.

## 17. `ANY` and `SOME`: At Least One Value Satisfies Comparison

Example:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > ANY (
    SELECT x.totalAmount
    FROM PurchaseOrder x
    WHERE x.status = :paidStatus
      AND x.customer = o.customer
)
```

Meaning: Order `o` has a total amount greater than **at least one** PAID order of the same customer.

`SOME` has the same quantification meaning as `ANY` in this context:

```jpql
WHERE o.totalAmount > SOME (
    SELECT x.totalAmount FROM PurchaseOrder x
    WHERE x.status = :paidStatus
)
```

Distinctions:

| Operator | Condition is true when |
|---|---|
| `> ALL (subquery)` | Greater than every returned value |
| `> ANY (subquery)` | Greater than at least one returned value |
| `> SOME (subquery)` | Equivalent to `> ANY` |
| `IN (subquery)` | Equal to a value in the set, with IN semantics |
| `EXISTS (subquery)` | Subquery returns at least one row |

### Empty Set Cases

- `ANY(empty)` / `SOME(empty)` is FALSE.
- `ALL(empty)` is TRUE.
- `EXISTS(empty)` is FALSE.
- `NOT EXISTS(empty)` is TRUE.

If values can be NULL, `ALL/ANY/SOME` comparisons follow three-valued logic; UNKNOWN outcomes can prevent WHERE from selecting rows. Do not ignore NULLs just because sample examples use `NOT NULL` columns.

## 18. Handling `NULL` in Subquery Conditions

In SQL/JPQL, there are three logical values: TRUE, FALSE, and UNKNOWN. In `WHERE`, only TRUE predicates retain rows.

Outer example:

```jpql
WHERE o.totalAmount > (
    SELECT MAX(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer.id = :missingCustomerId
)
```

If the subquery finds no orders, `MAX` is typically NULL. Comparing `o.totalAmount > NULL` yields UNKNOWN, so the query selects no rows.

### If You Want a Default Value When an Aggregate Is NULL

JPQL supports `COALESCE`:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > COALESCE(
    (
        SELECT MAX(x.totalAmount)
        FROM PurchaseOrder x
        WHERE x.customer.id = :customerId
    ),
    :defaultAmount
)
```

However, syntax nesting a subquery inside a function call can depend on exact provider grammar/capabilities. When strict portability to a specific standard version is required, use a verified WHERE/HAVING comparison expression, or rewrite with `EXISTS/NOT EXISTS` instead of placing subqueries in expression/function positions that providers might parse differently.

An approach that avoids scalar aggregates is a business decision: if there are no reference rows, should the outer row be kept or dropped? Explicitly choose `NOT EXISTS` or existence checks before comparing rather than implicitly assuming NULL equals 0.

### Comparisons and `NULL` in `NOT EXISTS`

`NOT EXISTS` only cares **whether any row satisfies the predicate**. If the predicate inside the subquery compares a nullable field using `= :value`, rows with NULL do not evaluate to TRUE. Thus results still depend on how predicates are written, even though `NOT EXISTS` avoids the NULL-set trap of `NOT IN`.

## 19. `HAVING` Conditions with Subqueries

`HAVING` filters **groups after aggregation**, whereas `WHERE` filters rows before grouping.

Example: find customers whose total order count exceeds their own PAID order count.

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
JOIN c.orders o
GROUP BY c.id
HAVING COUNT(o) > (
    SELECT COUNT(x)
    FROM PurchaseOrder x
    WHERE x.customer = c
      AND x.status = :paidStatus
)
```

This is a correlated subquery in `HAVING`:

- Outer query groups orders by customer.
- `COUNT(o)` is the customer's total order count in the group.
- The subquery counts that customer's PAID orders.
- HAVING keeps customers having more orders than PAID orders.

If you want to exclude customers with no orders, `JOIN c.orders o` does that. If you want to include customers with zero orders, use `LEFT JOIN` and check `COUNT(o)` semantics.

### Example `HAVING` with Uncorrelated Subquery

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
JOIN c.orders o
GROUP BY c.id
HAVING COUNT(o) >= (
    SELECT COUNT(x)
    FROM PurchaseOrder x
    WHERE x.status = :status
)
```

This query compares each customer's order count against the total number of orders with a given status across the whole system. It illustrates an **uncorrelated** subquery in HAVING; business-wise, consider whether such a condition is genuinely useful.

### Things to Remember When Using `HAVING`

- Fields selected outside aggregates must comply with `GROUP BY` rules of JPQL/provider.
- Correlated subqueries should reference grouping keys or data valid at the group scope.
- Do not select an ungrouped attribute from an outer row assuming it has a unique value for the entire group.
- Use `COUNT(o)` to count non-null entities; `COUNT(*)` is familiar SQL syntax and should not be copied blindly into JPQL.

## 20. Multi-Level Nested Subqueries

A subquery can contain another subquery as long as both stay within standard conditional positions.

Example: find customers who have an order containing at least one SUCCESS payment:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND EXISTS (
          SELECT p.id
          FROM Payment p
          WHERE p.order = o
            AND p.paymentStatus = :success
      )
)
```

Alias scopes:

- `c`: customer of the outer query.
- `o`: order of the middle query.
- `p`: payment of the innermost query.

The innermost subquery references `o` at the enclosing level; the middle subquery references `c` at the outermost level.

Diagram:

```text
Customer c
└── EXISTS (PurchaseOrder o where o.customer = c)
    └── EXISTS (Payment p where p.order = o, status SUCCESS)
```

This semantics can be rewritten into a single `EXISTS` with a join:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    JOIN o.payments p
    WHERE o.customer = c
      AND p.paymentStatus = :success
)
```

The second version is usually shorter and easier to read. **Do not add multiple subquery levels merely because syntax allows it**; pick an expression that is clear and fits data and query plans.

## 21. Top-Per-Group Queries Without Window Functions

Many developers want **the latest order for each customer**. In modern SQL, `ROW_NUMBER() OVER(PARTITION BY ...)` can be used, but window functions are not part of the traditional standard JPQL syntax we are restricting ourselves to here.

A portable JPQL approach is `NOT EXISTS` asserting no newer record exists:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT newer.id
    FROM PurchaseOrder newer
    WHERE newer.customer = o.customer
      AND (
          newer.createdAt > o.createdAt
          OR (
              newer.createdAt = o.createdAt
              AND newer.id > o.id
          )
      )
)
```

Meaning:

> "Keep order `o` if no order for the same customer has a later timestamp; if timestamps match, pick the larger ID as a tie-breaker."

Thanks to the ID condition, each customer with data typically retains one latest order under the `(createdAt, id)` ordering rule.

### Why Is a Tie-Breaker Needed?

If you only compare:

```jpql
newer.createdAt > o.createdAt
```

and two orders share the maximum `createdAt`, the query keeps **both**. That may be right if the business wants all records at that timestamp, but wrong if the goal is one row per customer.

### About Performance

This pattern may need suitable indexes, such as on `(customer_id, created_at, id)`, and execution plan verification. In systems requiring top-per-group over massive datasets, native SQL with window functions may be more optimal, in which case clearly document the database-specific dependency and do not label it standard JPQL.

## 22. Finding Extreme Values Using `NOT EXISTS`

Besides `MAX`, another way to retrieve the highest-total order per customer is:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT competitor.id
    FROM PurchaseOrder competitor
    WHERE competitor.customer = o.customer
      AND competitor.totalAmount > o.totalAmount
)
```

This selects orders having no competitor for the same customer with a larger amount. If **multiple orders share the maximum value**, all are selected.

To get only one order per customer, add an ID tie-breaker:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT x.id
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
      AND (
          x.totalAmount > o.totalAmount
          OR (
              x.totalAmount = o.totalAmount
              AND x.id > o.id
          )
      )
)
```

Compared to `MAX`:

- `MAX` is more concise when only needing "equals the maximum value".
- `NOT EXISTS` fits when composite ordering/tie-breakers are needed.
- SQL plans differ by database; do not conclude one is always better.

Both stay within JPQL WHERE subqueries.

## 23. JPQL `IS EMPTY` and `SIZE`: When Is an Explicit Subquery Unnecessary?

If entity Customer has:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

JPQL supports several collection expressions:

```jpql
SELECT c
FROM Customer c
WHERE c.orders IS EMPTY
```

Meaning "customers with no orders". The provider can implement this via SQL `NOT EXISTS` or another technique.

Common semantic equivalent:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
)
```

Another case:

```jpql
SELECT c
FROM Customer c
WHERE SIZE(c.orders) >= :minimumOrders
```

This is useful only if the collection relationship reflects the exact orders to count. If you only want to count PAID orders, a status-filtered `COUNT` subquery or conditional `EXISTS` is clearer.

### Which Form to Choose?

| Requirement | Syntax to Consider |
|---|---|
| No elements in mapped collection | `IS EMPTY` |
| At least one element regardless of conditions | `IS NOT EMPTY` or `EXISTS` |
| Element count in collection exceeds threshold | `SIZE(collection)` or `COUNT` subquery |
| Has child matching additional conditions | `EXISTS (SELECT ... WHERE ...)` |
| No child matching additional conditions | `NOT EXISTS (SELECT ... WHERE ...)` |

`IS EMPTY` and `SIZE` are JPQL collection expressions, **not Java calls loading the collection into memory**. Providers translate them into database queries per mapping.

## 24. Subquery vs JOIN: Choose by Semantics

To find orders that already have a SUCCESS payment, you can use:

**JOIN:**

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.payments p
WHERE p.paymentStatus = :success
```

**EXISTS:**

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT p.id
    FROM Payment p
    WHERE p.order = o
      AND p.paymentStatus = :success
)
```

Both generally express the same set of orders.

However:

- JOIN can produce multiple rows when an order has multiple SUCCESS payments; `DISTINCT` expresses the requirement of one row per order.
- EXISTS only needs the condition of having at least one payment, making the "has" meaning more direct.
- JOIN fits when payment attributes are needed in projections, combined filters, or ordering/grouping.
- EXISTS fits when payment is used solely as a filter condition.
- `JOIN FETCH` serves the need of **loading associations**, which is a different concern from existence filtering.

**Do not replace every JOIN with a subquery.** A query should reflect the shape of data to return and real conditions, avoiding unnecessary complexity.

## 25. Do Not Use a Subquery in `FROM` to Simulate a Temporary Table

Many SQL tutorials show examples like:

```sql
SELECT customer_id, average_total
FROM (
    SELECT customer_id, AVG(total_amount) AS average_total
    FROM purchase_orders
    GROUP BY customer_id
) t;
```

`FROM (SELECT ...)` is an SQL **derived table** and may be supported in certain extended query languages, but does not belong to **portable JPQL**.

If the goal is simply average total amount per customer, JPQL can be written as:

```jpql
SELECT o.customer.id, AVG(o.totalAmount)
FROM PurchaseOrder o
GROUP BY o.customer.id
```

If you need to filter orders based on the same customer's average:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > (
    SELECT AVG(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

The business requirement dictates whether to rewrite with grouping or a correlated subquery, rather than forcing an SQL `FROM subquery` structure.

## 26. Do Not Put Subqueries in `SELECT` as a Portable Projection

SQL:

```sql
SELECT c.id,
       (SELECT COUNT(*)
        FROM purchase_orders o
        WHERE o.customer_id = c.id) AS order_count
FROM customers c;
```

is very common in SQL, yet **scalar subqueries in the SELECT list should not be treated as a portable standard JPQL feature**.

In JPQL, you can write:

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
```

If you want a DTO:

```java
public record CustomerOrderCount(Long customerId, Long orderCount) {}
```

JPQL projection:

```jpql
SELECT NEW com.example.dto.CustomerOrderCount(c.id, COUNT(o))
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id
```

This example assumes class `com.example.dto.CustomerOrderCount` exists in that exact package with a matching constructor taking `Long, Long`. For a Java record, the canonical constructor can be used per JPQL constructor expression/provider rules.

If a projection demands multiple calculations difficult to express with `JOIN/GROUP BY`, consider native SQL and mapping results to a DTO rather than relying on non-portable extensions.

## 27. `ORDER BY`, `LIMIT`, and `OFFSET` Inside Subqueries

In standard JPQL, a subquery is not a standalone `SELECT` with every clause of a top-level query; do not copy SQL syntax such as:

```sql
SELECT ...
WHERE id = (
    SELECT id
    FROM ...
    ORDER BY created_at DESC
    LIMIT 1
);
```

into JPQL assuming providers will accept it.

Specifically:

- Standard subqueries do not support `ORDER BY` and pagination like top-level queries.
- `LIMIT` / `OFFSET` are SQL/dialect syntax, not portable JPQL constructs to place inside subqueries.
- `setMaxResults()` / `setFirstResult()` apply to the outermost executed query, not a command limiting a subquery inside a JPQL string.
- If you need "latest row per group", use `NOT EXISTS` with timestamp comparisons and tie-breakers as shown earlier.
- If SQL `ROW_NUMBER` is needed explicitly, a native query is usually the more transparent choice.

Do not try to emulate "take top 1" with `= (SELECT id ...)` without guaranteeing the subquery returns exactly one value.

## 28. Parameters Apply Across the Entire Query

Example: find active customers without CANCELLED orders since a given timestamp:

```jpql
SELECT c
FROM Customer c
WHERE c.active = true
  AND NOT EXISTS (
      SELECT o.id
      FROM PurchaseOrder o
      WHERE o.customer = c
        AND o.status = :cancelledStatus
        AND o.createdAt >= :fromTime
  )
```

Java:

```java
TypedQuery<Customer> query = entityManager.createQuery(
    """
    select c
    from Customer c
    where c.active = true
      and not exists (
          select o.id
          from PurchaseOrder o
          where o.customer = c
            and o.status = :cancelledStatus
            and o.createdAt >= :fromTime
      )
    """,
    Customer.class
);

query.setParameter("cancelledStatus", OrderStatus.CANCELLED);
query.setParameter(
    "fromTime",
    LocalDateTime.of(2026, 1, 1, 0, 0)
);

List<Customer> result = query.getResultList();
```

**Bind parameters for the entire query** through `TypedQuery`. Do not create a separate query object for the inner `SELECT o.id ...` segment.

### A Parameter Can Repeat in Outer and Inner Scopes

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
  AND o.totalAmount > (
      SELECT AVG(x.totalAmount)
      FROM PurchaseOrder x
      WHERE x.status = :status
  )
```

A single call:

```java
query.setParameter("status", OrderStatus.PAID);
```

binds the same value to both `:status` positions.

### Positional Parameters Also Work

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = ?1
      AND o.createdAt >= ?2
)
```

Java:

```java
query.setParameter(1, OrderStatus.PAID);
query.setParameter(2, fromTime);
```

Remember JPQL positions start at **1**, and do not mix `:name` and `?1` in one query. For long subqueries, named parameters are usually easier to read and avoid positional mistakes.

## 29. Criteria API: Creating Subqueries with `Subquery<T>`

String-based JPQL fits static queries. When filters are highly dynamic, the JPA Criteria API provides `Subquery<T>` to express subqueries in Java.

Example equivalent to:

```jpql
SELECT c FROM Customer c
WHERE EXISTS (
    SELECT o.id FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
```

Criteria:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.*;
import java.util.List;

CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");

Subquery<Long> sq = cq.subquery(Long.class);
Root<PurchaseOrder> order = sq.from(PurchaseOrder.class);

sq.select(order.get("id"))
  .where(
      cb.equal(order.get("customer"), customer),
      cb.equal(order.get("status"), statusParam)
  );

cq.select(customer)
  .where(cb.exists(sq));

TypedQuery<Customer> query = entityManager.createQuery(cq);

query.setParameter("status", OrderStatus.PAID);

List<Customer> result = query.getResultList();
```

In this snippet:

- `cq` is the outer criteria query.
- `customer` is the root of the outer query.
- `sq` is the subquery created from `cq`.
- `order` is the root of the subquery.
- `cb.equal(order.get("customer"), customer)` expresses correlation.
- `cb.exists(sq)` turns the subquery into an outer WHERE predicate.

Do not create two independent `CriteriaQuery` objects and combine their components arbitrarily. A subquery is part of the parent query structure.

## 30. Criteria API: Using `correlate()` Explicitly

The Criteria API also supports **correlation** via `Subquery.correlate(...)`. Example with the `Customer.orders` association:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);

Root<Customer> customer = cq.from(Customer.class);

Subquery<Long> sq = cq.subquery(Long.class);

Root<Customer> correlatedCustomer = sq.correlate(customer);

Join<Customer, PurchaseOrder> order =
    correlatedCustomer.join("orders");

ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");

sq.select(order.get("id"))
  .where(cb.equal(order.get("status"), statusParam));

cq.select(customer)
  .where(cb.exists(sq));

List<Customer> result = entityManager.createQuery(cq)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Notes:

- `correlate(customer)` creates a correlated root tied to the outer query's root.
- The subquery can join collection `orders` from that correlated root.
- `exists(sq)` still checks whether an order matching status exists.
- Using `correlate()` is especially useful when scope clarity is needed or when outer query joins are involved.

**Do not confuse `sq.from(Customer.class)` with `sq.correlate(customer)`.** `from` creates an independent root inside the subquery; `correlate` expresses binding to an already-existing root/join from the outer query.

Criteria supports `correlate()` for various `From` and `Join` forms; use proper types and collection mappings.

## 31. Criteria API: `IN (subquery)`

Example querying `PurchaseOrder` belonging to active Customers:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id IN (
    SELECT c.id FROM Customer c WHERE c.active = true
)
```

Criteria:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<Customer> customer = sq.from(Customer.class);

sq.select(customer.get("id"))
  .where(cb.isTrue(customer.get("active")));

cq.select(order)
  .where(order.get("customer").get("id").in(sq));

List<PurchaseOrder> result =
    entityManager.createQuery(cq).getResultList();
```

Note the static types of paths:

- `customer.get("id")` is a `Long` ID.
- `order.get("customer").get("id")` also has a compatible ID type.
- `Subquery<Long>` represents a query expression returning Long.

Using the JPA static metamodel, if configured in the project, avoids repeating string field names like `"customer"`, `"id"`, and `"active"`.

## 32. Criteria API: `NOT EXISTS`

Querying customers without orders:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);

Root<Customer> c = cq.from(Customer.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<PurchaseOrder> o = sq.from(PurchaseOrder.class);

sq.select(o.get("id"))
  .where(cb.equal(o.get("customer"), c));

cq.select(c)
  .where(cb.not(cb.exists(sq)));

List<Customer> customers =
    entityManager.createQuery(cq).getResultList();
```

This is the Criteria representation of:

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id FROM PurchaseOrder o WHERE o.customer = c
)
```

Some Criteria expressions also allow `cb.exists(sq).not()`; using `cb.not(cb.exists(sq))` is usually direct and easy to read.

Criteria does not change SQL NULL semantics or relational requirements. It is simply a way to build an expression tree instead of writing JPQL strings.

## 33. Building Subqueries Under Dynamic Conditions

Suppose a Customer search screen has optional filters:

- only active customers;
- only customers with at least one PAID order since a specified date;
- optionally skip order filtering if status is not entered.

A method using Criteria:

```java
public List<Customer> findCustomers(
        Boolean active,
        OrderStatus requiredOrderStatus,
        LocalDateTime fromTime) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);
    Root<Customer> c = cq.from(Customer.class);

    List<Predicate> predicates = new ArrayList<>();

    if (active != null) {
        predicates.add(cb.equal(c.get("active"), active));
    }

    if (requiredOrderStatus != null) {
        Subquery<Long> sq = cq.subquery(Long.class);
        Root<PurchaseOrder> o = sq.from(PurchaseOrder.class);

        List<Predicate> inside = new ArrayList<>();
        inside.add(cb.equal(o.get("customer"), c));
        inside.add(cb.equal(
            o.get("status"),
            requiredOrderStatus
        ));

        if (fromTime != null) {
            inside.add(cb.greaterThanOrEqualTo(
                o.get("createdAt"), fromTime
            ));
        }

        sq.select(o.get("id"))
          .where(inside.toArray(new Predicate[0]));

        predicates.add(cb.exists(sq));
    }

    cq.select(c)
      .where(predicates.toArray(new Predicate[0]));

    return em.createQuery(cq)
             .setMaxResults(100)
             .getResultList();
}
```

This snippet assumes imports of `java.util.ArrayList`, `java.util.List`, `java.time.LocalDateTime`, Criteria types, and an available EntityManager.

Points to distinguish:

- `fromTime` only takes effect when `requiredOrderStatus` is provided in this specific example design. If the business wants time filtering even when status is null, adjust the condition creating the subquery.
- Each Predicate added is part of a **code-controlled query structure**; Java values are handled appropriately by Criteria.
- Do not use dynamic conditions to bypass authorization/tenant isolation.
- Limiting results helps bound the API, though pagination and stable ORDER BY should be chosen for real requirements.

## 34. When Subqueries Become Expensive: Think About Selectivity and Indexes

Consider:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
```

The database may need to look up orders per customer. On large data, an appropriate index can help:

```sql
CREATE INDEX idx_purchase_orders_customer_status
ON purchase_orders(customer_id, status);
```

Another query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT newer.id
    FROM PurchaseOrder newer
    WHERE newer.customer = o.customer
      AND newer.createdAt > o.createdAt
)
```

can be supported by:

```sql
CREATE INDEX idx_purchase_orders_customer_created
ON purchase_orders(customer_id, created_at);
```

However, indexes are not free: insert/update overhead and storage grow too. Column order in a composite index depends on query patterns, selectivity, database, and statistics.

### Do Not Deduce Performance Solely from JPQL Syntax

- The DB optimizer may decorrelate subqueries.
- `EXISTS` may execute as a semi-join.
- `NOT EXISTS` may execute as an anti-join.
- `IN` may become a semi-join/hash/filter.
- Aggregate conditions may require scanning and grouping many rows.
- Comparisons involving functions or NULL values can affect plans.

To evaluate, inspect **provider-generated SQL**, bound parameters, execution plans, and real data volumes.

## 35. Using `EXPLAIN` When Investigating Slow Queries

JPQL does not execute directly inside the database; the provider translates it to SQL. When checking performance:

1. Enable SQL logging in an appropriate environment.
2. Identify the SQL statement along with actual parameters.
3. Retrieve the query plan in the database using tools such as `EXPLAIN` or `EXPLAIN ANALYZE`, noting that `ANALYZE` may execute the actual query.
4. Inspect join strategies, index scans, full scans, and estimated vs actual rows.
5. Adjust queries/indexes after understanding the root cause.
6. Compare `EXISTS`, `JOIN DISTINCT`, and equivalent forms if needed.

PostgreSQL example:

```sql
EXPLAIN
SELECT c.id
FROM customers c
WHERE EXISTS (
    SELECT 1
    FROM purchase_orders o
    WHERE o.customer_id = c.id
      AND o.status = 'PAID'
);
```

This is handwritten SQL to illustrate the plan; actual SQL generated by Hibernate/EclipseLink may differ. Do not copy this into `EntityManager.createQuery(...)` as JPQL because table/column names and `SELECT 1` here belong to SQL.

Using `createNativeQuery(...)` is a separate path carrying database-specific characteristics.

## 36. Subqueries and `fetch join`

A frequent requirement is: "fetch customers with PAID orders, while loading customer data for the screen". If the query returns Customer, filtering can use EXISTS:

```jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :status
)
```

However, returning Customers does not mean the `c.orders` collection is loaded. If subsequent code iterates `customer.getOrders()` across many Customers, N+1 queries may arise.

You can consider a separate fetch plan based on needs: an entity graph, a properly mapped join fetch query, or a DTO/projection. **Do not place `JOIN FETCH` carelessly inside a subquery** just to load associations, because inside a subquery the owner is not a top-level fetched result entity and many providers reject fetch joins in subqueries.

Separate the two concerns:

- **Subquery:** which entities satisfy the existence/comparison condition?
- **Fetch plan:** which related data must be loaded alongside the results?

A query can filter accurately yet still be slow due to N+1 or over-fetching. Solve that by configuring data fetching per use case, not merely switching `EXISTS` to JOIN.

## 37. Pagination and Results from Subqueries

Fetch a page of Customers having at least one PAID order:

```java
TypedQuery<Customer> query = em.createQuery(
    """
    select c
    from Customer c
    where exists (
        select o.id
        from PurchaseOrder o
        where o.customer = c
          and o.status = :status
    )
    order by c.id
    """,
    Customer.class
);

query.setParameter("status", OrderStatus.PAID);
query.setFirstResult(0);
query.setMaxResults(20);

List<Customer> page = query.getResultList();
```

Key points:

- Pagination applies to the **outer result** Customers.
- `ORDER BY c.id` provides stable page ordering by ID.
- The query still filters via EXISTS in the database rather than fetching all Customers and filtering in Java.
- `setFirstResult` / `setMaxResults` do not limit rows inside the subquery.
- For large row counts and high offsets, consider keyset pagination by ID/time, designing matching predicates and sorting.

If the outer query uses a collection JOIN and returns multiplied rows, pagination becomes harder to predict. Using EXISTS for existence checks generally keeps outer result cardinality clear.

## 38. Be Careful with Integrity and Transactions

A JPQL subquery is a query; it does not lock read rows or guarantee state will not change afterward.

Example:

```java
List<Customer> customers = em.createQuery(
    """
    select c from Customer c
    where not exists (
        select o.id from PurchaseOrder o
        where o.customer = c
    )
    """,
    Customer.class
).getResultList();
```

The result at query time is the list of customers with no orders per current snapshot/isolation. Yet before code deletes a Customer, another transaction could create an order.

Therefore, do not treat:

> "NOT EXISTS returned true, so deleting the parent will definitely succeed."

as a guarantee.

- **Foreign keys** must still protect the Customer–PurchaseOrder relationship.
- If strong consistency is required, review transaction isolation/locking.
- For conditional deletes, appropriate DML/constraint strategies can be used, understanding bulk operations and concurrency.
- Do not use subqueries as replacements for authorization, validation, or constraints.

A query reports a condition **when evaluated**; it does not turn that condition into a permanent future invariant.

## 39. Subqueries with Bulk `UPDATE` or `DELETE`

JPQL bulk update/delete statements can have a `WHERE` clause with conditions, and subquery expressions can appear in conditional positions per relevant grammar. However, bulk DML has its own constraints:

- The target of a bulk `UPDATE` or `DELETE` is a single entity abstract schema type.
- Do not use full SELECT join syntax at the top level of bulk DML.
- Bulk DML **does not go through per-entity dirty checking** and generally does not invoke entity lifecycle callbacks as per-entity delete/update does.
- Bulk DML can leave the current persistence context holding stale state.
- Constraint errors and optimistic locking must be managed differently from regular entity updates.

Example illustrating ID filtering via subquery:

```jpql
DELETE FROM PurchaseOrder o
WHERE o.customer.id IN (
    SELECT c.id
    FROM Customer c
    WHERE c.active = false
)
```

This merely illustrates deleting orders of inactive customers; **do not execute it directly in systems with payments, audits, or historical data** if business rules forbid it. Foreign keys from Payment can block the operation, and bulk DELETE does not trigger JPA cascades like `em.remove` per entity.

When using bulk DML with a subquery, verify JPQL syntax against version/provider, generated SQL, FK constraints, transactions, and persistence context effects. That is not a reason to switch unconditionally to native SQL.

## 40. Avoiding Injection When Building Dynamic Subquery Queries

If filters come from clients, never concatenate values directly into JPQL:

```java
String jpql =
    "select c from Customer c where exists (" +
    "select o.id from PurchaseOrder o " +
    "where o.customer = c and o.status = '" +
    inputStatus + "')";
```

This is wrong because `inputStatus` becomes syntactic query content.

Use parameter binding:

```java
String jpql = """
    select c
    from Customer c
    where exists (
        select o.id
        from PurchaseOrder o
        where o.customer = c
          and o.status = :status
    )
    """;

TypedQuery<Customer> query =
    em.createQuery(jpql, Customer.class);

query.setParameter("status", statusEnum);
```

Principles:

- Bind data via `setParameter` or Criteria parameters.
- Parse enum/number/date inputs into appropriate Java types.
- If building dynamic conditions, combine only hardcoded/whitelisted JPQL fragments.
- Parameters cannot replace entity names, attribute names, or JOIN operators.
- Tenant ID/authorization must come from a trusted security context; do not treat parameter binding as solving access control.
- With `LIKE`, parameter binding does not escape wildcard characters `%`/`_` for literal matching.

## 41. Multi-Tenant: Subqueries Must Maintain the Same Data Scope

Suppose another version of the system has `tenantId` on Customer and PurchaseOrder. If the outer query restricts by tenant yet the subquery accidentally reads another tenant's data, results may be wrong or leak information via side channels.

**Illustrative** example (requires real entities to have `tenantId`):

```jpql
SELECT c
FROM Customer c
WHERE c.tenantId = :tenantId
  AND EXISTS (
      SELECT o.id
      FROM PurchaseOrder o
      WHERE o.customer = c
        AND o.tenantId = :tenantId
        AND o.status = :status
  )
```

With consistently designed FKs and mappings, `o.customer = c` may already match the right Customer; adding appropriate tenant predicates can serve as defense-in-depth for multi-tenant models. Security also relies on schemas, row-level security, session filters, soft deletes, and access control across every query path.

**Do not treat `EXISTS` as a security mechanism.** It merely evaluates conditions; if authorization filters are omitted, JPQL will not fix the omission automatically.

## 42. Common Errors with JPQL Subqueries

| Symptom | Possible Cause | Fix |
|---|---|---|
| Provider throws syntax error on `FROM (SELECT ...)` | Derived table is an SQL/HQL extension, not portable JPQL | Rewrite with JOIN/GROUP BY/WHERE subquery or native SQL |
| Scalar subquery in `SELECT` fails on another provider | Outside portable standard JPQL scope | Use aggregate projection + JOIN/GROUP BY or native SQL |
| `LIMIT 1` inside subquery rejected | SQL syntax, not standard JPQL subquery | Use MAX/MIN, NOT EXISTS with tie-breaker, or native SQL |
| `ORDER BY` inside subquery fails | Subquery grammar lacks top-level ORDER BY | Fix logic using aggregates or anti-existence |
| `EXISTS` returns too many customers | Forgot correlation predicate `o.customer = c` | Link subquery to outer alias on proper field |
| `NOT EXISTS` unexpectedly returns empty | Forgot correlation, making subquery independent of outer row | Check alias scope and predicate |
| Query returns duplicate entities on JOIN | To-many JOIN multiplies SQL rows | Use DISTINCT or EXISTS when only checking existence |
| `NOT IN` drops expected rows | Subquery contains NULL, UNKNOWN logic | Consider NOT EXISTS with clear predicate |
| Scalar subquery reports multiple rows | SELECT returns multiple rows with `=` | Use MAX/MIN/COUNT, IN, ANY, or EXISTS |
| Comparison with aggregate gives empty result | MAX/MIN/AVG on empty set produces NULL | Decide empty-set semantics and handle accordingly |
| `> ALL` returns true despite no rows to compare | ALL on empty set is TRUE | Add EXISTS if data presence must be ensured |
| `> ANY` returns false on empty set | ANY/SOME on empty set is FALSE | Review business requirement |
| Subquery references wrong alias | Reused alias name or out of scope | Use distinct aliases clearly scoped per level |
| Query uses SQL column names | JPQL uses Java entities/properties | Check mappings and field names |
| Missing parameter binding | `:status` in subquery left unbound | Bind on outer TypedQuery |
| Binding enum as String | Property is `OrderStatus` | Pass enum constant |
| Subquery slow on large tables | Missing index or suboptimal plan | Inspect SQL, EXPLAIN, statistics |
| `JOIN FETCH` inside subquery fails | Fetch join inappropriate for subquery position/result | Separate filtering and fetch plans |
| Criteria subquery lacks correlation | Created independent root without linking outer root | Use outer predicate or `correlate()` |
| Mistaking Hibernate HQL for portable JPQL | Using single-provider extension | Verify standard, constrain query, or use native SQL intentionally |

## 43. Mini Exercises by Pattern

### Exercise 1: Customers with at Least One PAID Order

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

### Exercise 2: Customers Who Have Never Had a PAID Order

```jpql
SELECT c
FROM Customer c
WHERE NOT EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
```

### Exercise 3: Orders of Active Customers

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id IN (
    SELECT c.id
    FROM Customer c
    WHERE c.active = true
)
```

### Exercise 4: Orders with Customer's Largest Total

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount = (
    SELECT MAX(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.customer = o.customer
)
```

Multiple results are possible on ties.

### Exercise 5: Orders Without a SUCCESS Payment

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT p.id
    FROM Payment p
    WHERE p.order = o
      AND p.paymentStatus = :success
)
```

### Exercise 6: Latest Order per Customer

```jpql
SELECT o
FROM PurchaseOrder o
WHERE NOT EXISTS (
    SELECT newer.id
    FROM PurchaseOrder newer
    WHERE newer.customer = o.customer
      AND (
          newer.createdAt > o.createdAt
          OR (
              newer.createdAt = o.createdAt
              AND newer.id > o.id
          )
      )
)
```

### Exercise 7: Customers with More Orders Than Their Own PAID Orders

```jpql
SELECT c.id, COUNT(o)
FROM Customer c
JOIN c.orders o
GROUP BY c.id
HAVING COUNT(o) > (
    SELECT COUNT(x)
    FROM PurchaseOrder x
    WHERE x.customer = c
      AND x.status = :paid
)
```

All examples here use subqueries **in WHERE/HAVING**, avoiding non-portable derived-table/CTE/window-function syntax.

## 44. Syntax Selection Decision Tree

```mermaid
flowchart TD
    A[Need to express condition using data from another query] --> B{What is the goal?}
    B -->|At least one row exists| C[EXISTS]
    B -->|No matching row exists| D[NOT EXISTS]
    B -->|In a value set| E[IN with subquery]
    B -->|Compare to an aggregate value| F[MAX / MIN / AVG / COUNT]
    B -->|Compare to all values| G[ALL]
    B -->|Compare to at least one value| H[ANY or SOME]
    C --> I[Proper correlation and params]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Check NULL, empty set, and performance]
    J --> K[JPQL subquery in WHERE or HAVING]
```

If combined data from multiple entities needs to be returned, `JOIN` and projections may be better suited. If database-specific SQL syntax such as window functions or derived tables is needed, deliberately choose native SQL rather than labeling it standard JPQL.

## 45. Practical Rules to Remember

1. **Only place subqueries in `WHERE` or `HAVING` if the target is portable standard JPQL.**
2. **`EXISTS` and `NOT EXISTS` test existence**, independent of the specific column values selected inside.
3. **`IN` uses a value set**, so the subquery projection must be compatible with the left-hand expression.
4. **`NOT IN` has a NULL trap**; to express "no matching child satisfies condition", `NOT EXISTS` is usually clearer.
5. **`ALL` requires every value, `ANY/SOME` requires at least one value**; they differ on empty sets and when NULLs exist.
6. **Correlated subqueries use outer query aliases**, and must have predicates matching the business relationship.
7. **Scalar subqueries must return a single value** in scalar comparison contexts; returning multiple rows causes errors.
8. **Aggregates MAX/MIN/AVG on empty sets typically yield NULL**, requiring clear semantics.
9. **Do not use `LIMIT`/`ORDER BY` inside standard JPQL subqueries**; for latest/top-per-group, consider `NOT EXISTS` + tie-breaker.
10. **The Criteria API supports `Subquery<T>` and `correlate()`** for dynamic queries or explicit scope control.
11. **Bind parameters through the outer Query/TypedQuery**, never concatenating user values directly into syntax.
12. **Inspect real SQL and execution plans** when performance matters, rather than guessing from query length.
13. **Separate filtering conditions from fetch plans**, especially with LAZY associations and N+1 risks.
14. **Database constraints and transactions remain essential**; subquery results do not lock or permanently guarantee related state.

## 46. Summary

Subqueries let JPQL express complex conditions without loading data into Java and filtering in loops. The key to **"Writing Subqueries Within Standard JPQL"** is understanding exact syntactic and semantic boundaries:

```jpql
-- At least one related record exists
WHERE EXISTS (
    SELECT x.id FROM SomeEntity x WHERE x.parent = outerAlias
)

-- No related record exists
WHERE NOT EXISTS (
    SELECT x.id FROM SomeEntity x WHERE x.parent = outerAlias
)

-- Belongs to selected value set
WHERE outerAlias.someId IN (
    SELECT x.someId FROM SomeEntity x WHERE ...
)

-- Compared to an aggregate value
WHERE outerAlias.amount > (
    SELECT AVG(x.amount) FROM SomeEntity x WHERE ...
)

-- Compared to all or at least one value
WHERE outerAlias.amount > ALL (SELECT x.amount FROM SomeEntity x)
WHERE outerAlias.amount > ANY (SELECT x.amount FROM SomeEntity x)
```

In the snippets above, `SomeEntity`, `parent`, `someId`, and `amount` are illustrative names to be replaced with actual entities/properties; `outerAlias` must be declared in the outer query, and `...` denotes required conditions.

Using **`EXISTS`, `NOT EXISTS`, `IN`, scalar aggregates, and `ALL/ANY/SOME` in `WHERE/HAVING`**, attaching accurate correlation, verifying NULL/empty-set behavior, and binding strongly typed parameters keeps JPQL queries both readable and portable. When requirements exceed standard bounds—subqueries in `FROM`/`SELECT`, CTEs, window functions, or pagination inside subqueries—change the formulation, use Criteria, or explicitly adopt provider-specific HQL/native SQL.

Mastering these limits and patterns enables you to write business-accurate JPQL subqueries, avoid subtle logic bugs, and proactively select suitable querying strategies as data and application complexity grow.
