# Grouping and Filtering Groups with GROUP BY and HAVING in JPQL

In relational data querying, many requirements do not ask "which records satisfy a condition?" but rather **"how many records are in each group, what is the total value, what is the average, and which groups meet a certain threshold?"**. For example: how many active products are in each category; how many paid orders each customer has; monthly revenue; which categories have an average price exceeding a monetary threshold; which customers have at least three orders in a time period.

In Jakarta Persistence (JPA), we can express those questions in **JPQL (Jakarta Persistence Query Language)** using two important clauses:

- `GROUP BY`: **groups input rows into groups** according to one or more expressions/attributes.
- `HAVING`: **filters groups after grouping and aggregate calculations have been applied**.

Example:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c
JOIN c.products p
WHERE p.status = :status
GROUP BY c.code
HAVING COUNT(p) >= :minCount
ORDER BY COUNT(p) DESC, c.code ASC
~~~

This query does not return a `Product` entity per result row. It returns **one row per qualifying category code**, containing the category code and the counted number of products. `WHERE` eliminates products without the right status before grouping; `HAVING` keeps only categories with enough products after counting.

What must be mastered is that JPQL is written against **Java entities and attributes**, not directly against SQL table and column names. Alongside syntax, you must understand JOIN semantics, NULLs, aggregate functions, JPA result types, and how to avoid miscounts when an entity is multiplied by a JOIN.

## 1. What Problem Do GROUP BY and HAVING Solve?

Suppose a store has data:

| Category | SKU | Status | Price |
| --- | --- | --- | ---: |
| BOOK | BK-01 | ACTIVE | 100,000 |
| BOOK | BK-02 | ACTIVE | 200,000 |
| BOOK | BK-03 | DRAFT | 300,000 |
| TECH | TC-01 | ACTIVE | 900,000 |
| TECH | TC-02 | ACTIVE | 1,100,000 |
| GAME | GM-01 | DRAFT | 400,000 |

Requirement: **Find categories that have at least two ACTIVE products**, along with the count and average price of ACTIVE products.

Expected result:

| Category code | ACTIVE product count | ACTIVE average price |
| --- | ---: | ---: |
| BOOK | 2 | 150,000 |
| TECH | 2 | 1,000,000 |

Category GAME does not qualify because it has no ACTIVE products. We need to:

1. Select ACTIVE products.
2. Group them by category.
3. Count products and compute the average per group.
4. Keep groups with count two or greater.
5. Sort the results if needed.

That is precisely the combined work of **WHERE → GROUP BY → HAVING → ORDER BY**.

### Logical Processing Diagram

~~~text
Entity source and JOINs
            |
            v
WHERE: filter individual input rows
            |
            v
GROUP BY: partition rows into groups
            |
            v
COUNT / SUM / AVG / MIN / MAX: compute per group
            |
            v
HAVING: exclude groups not meeting conditions
            |
            v
SELECT: project group results
            |
            v
ORDER BY, pagination: present/return page
~~~

This is the **logical evaluation order**, not a guarantee of the operator order in the database's physical execution plan. The DBMS is free to optimize SQL into hash aggregation, sort aggregation, index scans, or other plans while preserving query semantics.

## 2. Entity Model Used in This Lesson

We use a catalog and order system:

~~~text
Category (1) ---- (N) Product
   id                  id
   code                sku
   name                price
                       status
                       stockQuantity
                       category_id

Customer (1) ---- (N) PurchaseOrder (1) ---- (N) OrderLine
   id                      id                       id
   email                   customer_id              order_id
                           status                   product_id
                           placedAt                 quantity
                           businessDate             lineTotal
~~~

Example business rules:

- Each product belongs to one category.
- Each order belongs to one customer.
- Each order line belongs to one order and references one product.
- `OrderLine.lineTotal` is the monetary value of the line calculated and stored per business rules, rather than simply using the current Product price to recompute history.
- Revenue reports only sum orders in statuses recognized by the business, such as `PAID`. Refunds, cancellations, or adjustments must be handled in the data model and separate reporting rules.

### 2.1. Category Entity

~~~java
package com.example.shop;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "code", nullable = false, unique = true)
    private String code;

    @Column(name = "name", nullable = false)
    private String name;

    @OneToMany(mappedBy = "category")
    private List<Product> products = new ArrayList<>();

    protected Category() {
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
~~~

### 2.2. Product Entity

~~~java
package com.example.shop;

import jakarta.persistence.*;
import java.math.BigDecimal;

public enum ProductStatus {
    DRAFT, ACTIVE, INACTIVE
}

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private ProductStatus status;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    protected Product() {
    }
}
~~~

In real Java code, `ProductStatus` should be placed in `ProductStatus.java` because it is a top-level public enum. The example groups related types so learners can easily see the mapping structure.

### 2.3. Customer, PurchaseOrder, and OrderLine

~~~java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
    }
}
~~~

~~~java
public enum OrderStatus {
    NEW, PAID, CANCELLED, REFUNDED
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

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Column(name = "business_date", nullable = false)
    private LocalDate businessDate;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }
}
~~~

~~~java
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

    @Column(nullable = false)
    private int quantity;

    @Column(name = "line_total", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal lineTotal;

    protected OrderLine() {
    }
}
~~~

The Customer, PurchaseOrder, and OrderLine snippets assume imports of annotations from `jakarta.persistence`, collections from `java.util`, `java.math.BigDecimal`, and `java.time.Instant` / `LocalDate` as appropriate. Separate public classes/enums must reside in their corresponding Java source files.

### 2.4. Why Does businessDate Exist?

`placedAt` represents an **absolute instant** via `Instant`. `businessDate` represents the **determined business date** according to the store's timezone and rules. When reporting by day using an explicit `LocalDate` attribute, we avoid relying on `DATE()` functions or differing DBMS date extraction by timezone.

In real systems, businessDate must be derived from placedAt and timezone using a consistent business rule. These two fields do not replace each other.

## 3. Recall: JPQL Uses Java Entity and Attribute Names

Correct:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c JOIN c.products p
GROUP BY c.code
~~~

Do not use physical SQL table or column names in place of attribute names:

~~~sql
-- This is SQL, not JPQL:
SELECT c.code, COUNT(p.id)
FROM categories c JOIN products p ON p.category_id = c.id
GROUP BY c.code;
~~~

Differences:

| JPQL | Illustrative Physical SQL |
| --- | --- |
| `Category` | `categories` |
| `Product` | `products` |
| `c.products` | Relationship via FK `products.category_id` |
| `p.stockQuantity` | `products.stock_quantity` |
| `o.businessDate` | `purchase_orders.business_date` |
| `ol.lineTotal` | `order_lines.line_total` |

The JPA provider translates relationship paths and attributes into SQL. This is why the same JPQL can run on different DBMSs when mappings and used features are supported.

## 4. A Minimal GROUP BY Query

Count products by category:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

Execute via EntityManager:

~~~java
TypedQuery<Object[]> query = em.createQuery(
    "SELECT c.code, COUNT(p) " +
    "FROM Product p JOIN p.category c " +
    "GROUP BY c.code",
    Object[].class
);

List<Object[]> rows = query.getResultList();

for (Object[] row : rows) {
    String categoryCode = (String) row[0];
    Long productCount = (Long) row[1];
    System.out.println(categoryCode + ": " + productCount);
}
~~~

Meaning:

- `Product p` represents the product entities.
- `JOIN p.category c` traverses the many-to-one relationship.
- `GROUP BY c.code` creates one group per category code value.
- `COUNT(p)` counts the products in the group.
- The results are **scalar** values, not managed Category/Product entities.

**Important:** `COUNT` in JPQL returns type `Long`. Do not use `Integer` just because the table currently has little data.

### A GROUP BY Attribute Is a Grouping Key

If there are three products in BOOK and two products in TECH:

~~~text
Input rows:
(BOOK, Product#1)
(BOOK, Product#2)
(BOOK, Product#3)
(TECH, Product#4)
(TECH, Product#5)

After GROUP BY c.code:
BOOK -> [#1, #2, #3]
TECH -> [#4, #5]

After COUNT(p):
(BOOK, 3)
(TECH, 2)
~~~

In this grouping, all Products sharing the same category code form one group, regardless of the order in which input rows are read.

## 5. GROUP BY Multiple Attributes

A report may need to count by **category and status**:

~~~jpql
SELECT c.code, p.status, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code, p.status
ORDER BY c.code ASC, p.status ASC
~~~

With BOOK having ACTIVE and DRAFT, these are **two different groups**:

~~~text
BOOK + ACTIVE  -> 2
BOOK + DRAFT   -> 1
TECH + ACTIVE  -> 2
GAME + DRAFT   -> 1
~~~

Rules:

- Each combination of values of the grouping expressions defines a group.
- The same category with different statuses appears on separate result rows.
- To combine all statuses of a category, **do not** include `p.status` in GROUP BY; or use conditional aggregation if you need counts per status on one row.

Java example:

~~~java
TypedQuery<Object[]> q = em.createQuery(
    "SELECT c.code, p.status, COUNT(p) " +
    "FROM Product p JOIN p.category c " +
    "GROUP BY c.code, p.status " +
    "ORDER BY c.code ASC, p.status ASC",
    Object[].class
);

for (Object[] row : q.getResultList()) {
    String code = (String) row[0];
    ProductStatus status = (ProductStatus) row[1];
    Long count = (Long) row[2];
    System.out.println(code + " " + status + ": " + count);
}
~~~

Parameters and enums use Java types per mapping; `@Enumerated(EnumType.STRING)` affects DB storage, not making JPQL return the SQL string `"ACTIVE"` instead of the Java enum in an entity-attribute projection.

## 6. Aggregate Functions in JPQL

Typical aggregates:

| Function | Meaning | Typical Result Type |
| --- | --- | --- |
| `COUNT(x)` | Count non-null values of expression x | `Long` |
| `COUNT(DISTINCT x)` | Count distinct non-null values of x | `Long` |
| `SUM(x)` | Sum non-null numeric values | Depends on numeric type of x |
| `AVG(x)` | Average of non-null numeric values | `Double` per JPQL |
| `MIN(x)` | Minimum non-null value | Type of attribute x |
| `MAX(x)` | Maximum non-null value | Type of attribute x |

With `Product.price` being `BigDecimal`:

~~~jpql
SELECT c.code,
       COUNT(p),
       MIN(p.price),
       MAX(p.price),
       AVG(p.price),
       SUM(p.price)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

The values:

- `COUNT(p)`: `Long`.
- `MIN(p.price)` and `MAX(p.price)`: `BigDecimal`.
- `AVG(p.price)`: `Double`.
- `SUM(p.price)`: `BigDecimal`.

### SUM Result Type Rules

In JPQL, the result type of `SUM` depends on the numeric type of the evaluated expression:

- Standard integer types: typically `Long`.
- `BigInteger`: `BigInteger`.
- `BigDecimal`: `BigDecimal`.
- Standard floating-point types: `Double`.

`AVG` returns `Double` under JPQL rules, even when the source is `BigDecimal`. If the business requires an **exact monetary average under a specific rounding policy**, determine an appropriate calculation method and numeric type; do not assume `AVG(price)` always returns `BigDecimal`.

### SUM on int Quantity

Entity has:

~~~java
private int stockQuantity;
~~~

You should use:

~~~java
TypedQuery<Long> q = em.createQuery(
    "SELECT SUM(p.stockQuantity) " +
    "FROM Product p WHERE p.status = :status",
    Long.class
);
~~~

With `int`/`Integer`, the sum can exceed int range so `Long` is suitable. Note that if the entire dataset is empty, `SUM` does not default to 0 (see the NULL section).

## 7. How Do WHERE and HAVING Differ?

**WHERE filters individual rows before grouping. HAVING filters groups after aggregates are computed.**

Count ACTIVE products per category and keep categories with at least two ACTIVE products:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
WHERE p.status = :status
GROUP BY c.code
HAVING COUNT(p) >= :minCount
~~~

Here:

- `WHERE p.status = :status` excludes DRAFT/INACTIVE Products from the count input.
- `GROUP BY c.code` creates category groups from the remaining ACTIVE Products.
- `COUNT(p)` counts ACTIVE Products in each group.
- `HAVING COUNT(p) >= :minCount` removes groups without enough items.

### Walkthrough with Data

~~~text
Before WHERE:
BOOK: ACTIVE, ACTIVE, DRAFT
TECH: ACTIVE, ACTIVE
GAME: DRAFT

After WHERE status=ACTIVE:
BOOK: ACTIVE, ACTIVE
TECH: ACTIVE, ACTIVE
GAME: no rows left

GROUP BY / COUNT:
BOOK=2, TECH=2

HAVING COUNT>=2:
BOOK=2, TECH=2
~~~

**GAME does not automatically appear with COUNT=0** in a query starting from Product and using INNER JOIN; to show empty categories as well, you need to start from Category and use LEFT JOIN appropriately.

## 8. Why Do Aggregates Not Belong in WHERE?

The following query is invalid in grouping semantics and syntax:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
WHERE COUNT(p) >= 2
GROUP BY c.code
~~~

`WHERE` is applied to input rows before grouping, so group aggregates like `COUNT(p)` cannot be used directly in a WHERE predicate in the same query block.

Correct approach:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
HAVING COUNT(p) >= 2
~~~

### Can Non-Aggregate Conditions Be Placed in HAVING?

Some conditions on the grouping key can be expressed in HAVING, e.g. `HAVING c.code <> :excludedCode`. However, when a condition **does not need aggregate results**, it should usually be written in WHERE:

~~~jpql
WHERE c.code <> :excludedCode
GROUP BY c.code
HAVING COUNT(p) >= :minCount
~~~

Pre-filtering clarifies intent and often gives the database an opportunity to reduce input data. Do not use HAVING instead of WHERE out of habit.

## 9. A Complete TypedQuery Example with WHERE and HAVING

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public List<Object[]> findLargeCategories(
        EntityManager em,
        ProductStatus status,
        long minCount) {

    if (minCount < 1) {
        throw new IllegalArgumentException(
                "minCount must be >= 1");
    }

    TypedQuery<Object[]> query = em.createQuery(
        "SELECT c.code, COUNT(p) " +
        "FROM Product p JOIN p.category c " +
        "WHERE p.status = :status " +
        "GROUP BY c.code " +
        "HAVING COUNT(p) >= :minCount " +
        "ORDER BY COUNT(p) DESC, c.code ASC",
        Object[].class
    );

    return query
        .setParameter("status", status)
        .setParameter("minCount", minCount)
        .getResultList();
}
~~~

Notable points:

1. `COUNT(p)` has type `Long`, so `minCount` can use `long`.
2. `TypedQuery<Object[]>` suits selecting multiple scalar expressions.
3. Named parameters `:status`, `:minCount` are bound separately; do not concatenate input into JPQL.
4. `ORDER BY COUNT(p) DESC, c.code ASC` includes a tie-breaker to sort groups with equal counts.
5. If no group qualifies, `getResultList()` returns an empty list, not `null`.

## 10. SELECT Rules When Using GROUP BY

When a query has GROUP BY, expressions in SELECT must be consistent with the meaning **one result per group**.

Valid example:

~~~jpql
SELECT c.code, COUNT(p), MAX(p.price)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

`c.code` is the grouping key. `COUNT(p)` and `MAX(p.price)` are per-group aggregates.

Invalid or non-portable example:

~~~jpql
SELECT c.code, p.sku, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

Because a category can contain multiple SKUs, **which SKU would be returned to represent the whole group?** No unique choice is determined by GROUP BY `c.code`.

### How to Fix

If you want to **count per SKU**:

~~~jpql
SELECT c.code, p.sku, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code, p.sku
~~~

If you want the **lexicographically smallest SKU** of each category:

~~~jpql
SELECT c.code, MIN(p.sku), COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

If you want a **representative product by complex criteria** (such as most expensive product, breaking ties by lowest ID), design a subquery or separate query step; do not pick an arbitrary `p.sku` from a group.

### Do Not Rely on "Permissive" SQL Modes

Some DBMSs/SQL modes allow selecting columns not in GROUP BY or aggregates and return indeterminate values. That is not a safe/portable JPQL rule. Write queries so that **every selected expression has a deterministic meaning for a group**.

## 11. GROUP BY Identifier Keys and Display Attributes

In practice, categories have:

~~~text
id=1, code=BOOK, name=Books
id=2, code=TECH, name=Equipment
~~~

If a report needs `id`, `code`, and `name`:

~~~jpql
SELECT c.id, c.code, c.name, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.id, c.code, c.name
ORDER BY c.code ASC
~~~

Advantages:

- `c.id` is the primary key identifying the category.
- `c.code` and `c.name` are display information.
- All three non-aggregate attributes appear in GROUP BY, making query intent clear.
- `LEFT JOIN` keeps categories with no products, counted as 0.

### Is Grouping Only by Name Enough?

Not necessarily. Two categories might accidentally share the same display name:

~~~text
id=10, code=BOOK-VN, name=Books
id=11, code=BOOK-EN, name=Books
~~~

If you only `GROUP BY c.name`, these two categories get merged into the same group. When the reporting target is **each category entity**, use an identifier key or a truly unique business key. A display name is not always a key.

### GROUP BY Entire Entity

Some JPQL syntax allows grouping by an entity under certain conditions, but translation/support scope has limitations related to mappings and providers. For portability, especially with eager relationships or LOB/serialized types, **explicitly grouping by scalar key and selected attributes** is usually clearer than `GROUP BY c`.

## 12. INNER JOIN Can Make Empty Groups Disappear

The query:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c JOIN c.products p
GROUP BY c.code
~~~

uses **INNER JOIN**. For category GAME with no products, there are no matching join rows, so no GAME group appears in the result.

To report all categories, including categories without Products:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
ORDER BY c.code ASC
~~~

With LEFT JOIN:

~~~text
Category BOOK  -> Product#1, Product#2, Product#3
Category TECH  -> Product#4, Product#5
Category EMPTY -> NULL on Product side
~~~

Result:

~~~text
BOOK  -> 3
TECH  -> 2
EMPTY -> 0
~~~

`COUNT(p)` counts **non-null** `p` values, so the category group without products returns 0.

### Why Is `COUNT(c)` Different from `COUNT(p)`?

When starting from Category, even the EMPTY category has a Category row on the left side of LEFT JOIN:

~~~jpql
SELECT c.code, COUNT(c), COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
~~~

For EMPTY:

~~~text
COUNT(c) = 1
COUNT(p) = 0
~~~

For BOOK with three Products, `COUNT(c)` can be 3 because Category is repeated across three join rows. **Which side to count is a reporting-semantics decision**, not just swapping variable names.

## 13. Filtering LEFT JOIN in the Wrong Place Loses Empty Groups

Suppose you want to show **every category and its ACTIVE product count**, including categories with 0 ACTIVE products.

An easy-to-write but problematic query:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c LEFT JOIN c.products p
WHERE p.status = :active
GROUP BY c.code
~~~

For a category with no products, `p` is NULL and `p.status = :active` does not hold true. That row is dropped by WHERE, so LEFT JOIN **loses its effect of preserving empty categories** for this specific query.

### The Right Way to Count Matching Elements While Preserving Categories

Use a condition on the JOIN:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c
LEFT JOIN c.products p ON p.status = :active
GROUP BY c.code
ORDER BY c.code ASC
~~~

Explanation:

- Category is the left set.
- LEFT JOIN attaches only ACTIVE Products.
- A Category without ACTIVE Products still retains a row with `p = NULL`.
- `COUNT(p)` equals 0 for that category.

`JOIN ... ON` is JPQL syntax supported in modern JPA versions; confirm your project's Jakarta Persistence/provider version if working with an older stack. `WITH` syntax in HQL is a provider-specific variant and should not be mistaken for a standard JPQL keyword replacing `ON`.

### Comparison

| Query | Does a Category with 0 ACTIVE Products appear? |
| --- | --- |
| `JOIN c.products p WHERE p.status = :active` | No |
| `LEFT JOIN c.products p WHERE p.status = :active` | No, because WHERE drops NULL rows |
| `LEFT JOIN c.products p ON p.status = :active` | Yes, with COUNT(p)=0 |

This is a very common error when writing grouped reports that need to show groups **without child records**.

## 14. HAVING Combined with LEFT JOIN: Selecting Groups with at Least One Element

When already using LEFT JOIN:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
HAVING COUNT(p) >= :minCount
~~~

- `minCount = 0`: can keep empty categories as well.
- `minCount = 1`: keeps only categories with at least one Product.
- `minCount = 3`: keeps only categories with at least three Products.

If you want **only categories with no products**:

~~~jpql
SELECT c.code
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
HAVING COUNT(p) = 0
~~~

This can also be expressed via a subquery with `NOT EXISTS`:

~~~jpql
SELECT c.code
FROM Category c
WHERE NOT EXISTS (
    SELECT p.id FROM Product p
    WHERE p.category = c
)
~~~

Both expressions share the same business meaning in this model but may yield different query plans. You cannot assert one is always faster without inspecting the DBMS execution plan on real data.

## 15. NULL Values in COUNT, SUM, AVG, MIN, and MAX

General rule: standard aggregate functions **ignore NULL values of the input expression**, aside from the difference between counting forms.

Suppose a group has revenue values:

~~~text
100.00
NULL
300.00
~~~

Results:

| Expression | Value |
| --- | ---: |
| `COUNT(x)` | 2 |
| `SUM(x)` | 400.00 |
| `AVG(x)` | 200.00 |
| `MIN(x)` | 100.00 |
| `MAX(x)` | 300.00 |

`AVG` divides by **the count of non-NULL values**, not the total number of rows in the group.

### COUNT on Nullable Values

If an attribute like `p.optionalExternalCode` can be null, then `COUNT(p.optionalExternalCode)` counts Products with a non-null code, whereas `COUNT(p)` counts valid Product entities in the group. The two counts answer two different questions.

### A Group Without Matching Numeric Values

With LEFT JOIN having no child rows, `COUNT(child)` returns 0, whereas `SUM(child.amount)` or `AVG(child.amount)` typically returns **NULL**, rather than automatically returning 0.

This affects Java return types and HAVING conditions:

~~~jpql
HAVING SUM(ol.lineTotal) >= :threshold
~~~

Groups with NULL SUM will not pass this condition. If you want to represent 0 for empty groups, use `COALESCE` with explicit result types.

## 16. COALESCE to Represent Zero Sums When a Group Has No Data

Suppose a revenue report by Customer keeps customers without orders:

~~~jpql
SELECT c.id, COALESCE(SUM(ol.lineTotal), :zero)
FROM Customer c
LEFT JOIN c.orders o
LEFT JOIN o.lines ol
GROUP BY c.id
~~~

Java:

~~~java
TypedQuery<Object[]> query = em.createQuery(
    "SELECT c.id, COALESCE(SUM(ol.lineTotal), :zero) " +
    "FROM Customer c " +
    "LEFT JOIN c.orders o " +
    "LEFT JOIN o.lines ol " +
    "GROUP BY c.id " +
    "ORDER BY c.id",
    Object[].class
);

List<Object[]> rows = query
    .setParameter("zero", BigDecimal.ZERO)
    .getResultList();
~~~

With `OrderLine.lineTotal` typed as `BigDecimal`, `SUM` matches this monetary type. Binding `BigDecimal.ZERO` explicitly communicates the fallback branch type.

**However, this is not yet a complete "paid revenue" query.** It currently sums all lines across all Orders regardless of status; for PAID-order revenue only, filtering must be placed in the right spot (on JOIN or using conditional aggregate expressions), and refunds/discounts/taxes must be defined per business rules.

### COALESCE Does Not Change the Nature of NULL

Some reports need to distinguish:

- **No data**: SUM/AVG is NULL.
- **Data exists and sums to 0**: SUM actually equals 0.

If you collapse both into 0 with COALESCE, that distinction is lost. Choose presentation per report requirements rather than automatically applying COALESCE to every aggregate.

## 17. HAVING Using Multiple Aggregate Conditions

Example: find categories having:

- At least five ACTIVE products.
- ACTIVE average price over 500,000.

~~~jpql
SELECT c.code, COUNT(p), AVG(p.price)
FROM Product p JOIN p.category c
WHERE p.status = :active
GROUP BY c.code
HAVING COUNT(p) >= :minCount
   AND AVG(p.price) > :minAvgPrice
ORDER BY AVG(p.price) DESC, c.code ASC
~~~

Java:

~~~java
TypedQuery<Object[]> query = em.createQuery(
    "SELECT c.code, COUNT(p), AVG(p.price) " +
    "FROM Product p JOIN p.category c " +
    "WHERE p.status = :active " +
    "GROUP BY c.code " +
    "HAVING COUNT(p) >= :minCount " +
    "AND AVG(p.price) > :minAverage " +
    "ORDER BY AVG(p.price) DESC, c.code ASC",
    Object[].class
);

List<Object[]> rows = query
    .setParameter("active", ProductStatus.ACTIVE)
    .setParameter("minCount", 5L)
    .setParameter("minAverage", 500000.0)
    .getResultList();

for (Object[] row : rows) {
    String code = (String) row[0];
    Long count = (Long) row[1];
    Double avg = (Double) row[2];
}
~~~

In the example `AVG` returns `Double`; the threshold passed is `Double` compatible with the aggregate expression. For financial domains, pay attention to calculation precision and rounding policies when comparing average prices. If strict financial calculation precision is required, use numeric types and SQL approaches suited to the domain.

### Using OR in HAVING

~~~jpql
HAVING COUNT(p) >= :minCount
    OR MAX(p.price) >= :premiumPrice
~~~

Meaning: keep the group if **it has enough count or at least one maximum price meets the threshold**. Use parentheses when combining complex AND/OR to avoid misreading logical precedence.

## 18. COUNT(DISTINCT ...) to Avoid Double Counting from JOIN

A common source of bugs is **JOIN creating multiple rows from the same root entity**.

For example, Customer C1 has:

~~~text
Order O1:
  Line L1
  Line L2
  Line L3

Order O2:
  Line L4
~~~

Query:

~~~jpql
SELECT c.id, COUNT(o)
FROM Customer c
JOIN c.orders o
JOIN o.lines ol
GROUP BY c.id
~~~

Due to joining OrderLine, the input rows for C1 are:

~~~text
C1 O1 L1
C1 O1 L2
C1 O1 L3
C1 O2 L4
~~~

`COUNT(o)` may return **4**, even though C1 only has **2 Orders**.

### How to Count Orders Correctly

~~~jpql
SELECT c.id, COUNT(DISTINCT o.id)
FROM Customer c
JOIN c.orders o
JOIN o.lines ol
GROUP BY c.id
~~~

The result is 2 distinct Orders.

| What needs to be counted? | Suitable Expression |
| --- | --- |
| Number of OrderLine rows | `COUNT(ol)` |
| Number of distinct Orders | `COUNT(DISTINCT o.id)` |
| Number of distinct Customers after JOIN | `COUNT(DISTINCT c.id)` |
| Number of distinct SKUs, if SKU is a unique business key | `COUNT(DISTINCT p.sku)` |

**COUNT DISTINCT is not a cure-all for every broken query.** It only solves cases needing counts of distinct values/entities; monetary sums doubled by JOINs can still be wrong unless the query structure is fixed.

## 19. Fan-out When Joining Two Collections: Risk of Multiplying Revenue

Suppose an Order has:

- 3 OrderLines.
- 2 PaymentAttempts.

If the entity has both collections and we write a query joining both simultaneously:

~~~jpql
SELECT o.id, SUM(ol.lineTotal)
FROM PurchaseOrder o
JOIN o.lines ol
JOIN o.paymentAttempts pa
GROUP BY o.id
~~~

`paymentAttempts` is only an illustrative relation if the actual entity defines it. The JOIN creates a Cartesian product:

~~~text
3 OrderLine x 2 PaymentAttempt = 6 join rows
~~~

Each `lineTotal` can appear twice in the input set, causing `SUM(ol.lineTotal)` **to be doubled**. Changing `COUNT(o)` to `COUNT(DISTINCT o.id)` does not fix the multiplied `SUM`.

### Do Not Fix with SUM(DISTINCT lineTotal) If Values Can Repeat

Suppose two OrderLines both have `lineTotal=100.00`. `SUM(DISTINCT ol.lineTotal)` adds 100.00 only once, even though they are **two genuinely separate order lines**.

The right solution must follow **row identity**, not rely on accidental distinctness of monetary values.

### How to Handle It

1. **Simplify JOINs:** remove collections not needed for the calculation.
2. **Split into independent aggregate queries** when multiple metrics from different collections are needed.
3. **Pre-aggregate then join aggregated results** using derived tables/CTEs in native SQL when needed and DBMS-supported.
4. **Use correlated subqueries** where JPQL permits (especially WHERE/HAVING) when report structure fits.
5. Build a managed read model/materialized view if this is a heavy, frequently queried report.

**Principle:** before doing SUM or COUNT, you must know **what one row in the JOIN set represents**.

## 20. Total Revenue by Customer

For PAID orders, compute total `OrderLine.lineTotal` by customer:

~~~jpql
SELECT c.id, SUM(ol.lineTotal)
FROM Customer c
JOIN c.orders o
JOIN o.lines ol
WHERE o.status = :paid
GROUP BY c.id
ORDER BY SUM(ol.lineTotal) DESC, c.id ASC
~~~

Java:

~~~java
TypedQuery<Object[]> q = em.createQuery(
    "SELECT c.id, SUM(ol.lineTotal) " +
    "FROM Customer c " +
    "JOIN c.orders o " +
    "JOIN o.lines ol " +
    "WHERE o.status = :paid " +
    "GROUP BY c.id " +
    "ORDER BY SUM(ol.lineTotal) DESC, c.id ASC",
    Object[].class
);

List<Object[]> rows = q
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();

for (Object[] row : rows) {
    Long customerId = (Long) row[0];
    BigDecimal totalRevenue = (BigDecimal) row[1];
    System.out.println(customerId + " -> " + totalRevenue);
}
~~~

In this model, each OrderLine belongs to one Order and each Order belongs to one Customer. When joining strictly along one Customer → Order → OrderLine branch, each OrderLine appears once in the input set, so SUM of `lineTotal` reflects the sum of paid lines, **provided** lineTotal data and PAID status are consistently managed by the domain.

### Revenue and Current Product Price

You should not compute historical revenue as:

~~~jpql
SUM(ol.quantity * p.price)
~~~

if `p.price` is the **current price**, because Product price can change after the customer purchases. Calculate from the finalized price/lineTotal recorded on OrderLine or an appropriate ledger/invoice structure. This is a matter of **correct business data source**, not just aggregate syntax.

## 21. HAVING Filtering Customers by Order Count and Revenue

Want to find customers with **at least three PAID orders** and total revenue from 1,000,000:

~~~jpql
SELECT c.id,
       COUNT(DISTINCT o.id),
       SUM(ol.lineTotal)
FROM Customer c
JOIN c.orders o
JOIN o.lines ol
WHERE o.status = :paid
GROUP BY c.id
HAVING COUNT(DISTINCT o.id) >= :minOrders
   AND SUM(ol.lineTotal) >= :minRevenue
ORDER BY SUM(ol.lineTotal) DESC, c.id ASC
~~~

Why is `COUNT(DISTINCT o.id)` needed?

Because an Order can have multiple OrderLines. After JOIN, an Order appears repeated across multiple rows. Using `COUNT(o)` would count OrderLines attached to Orders, not Orders.

Binding example:

~~~java
List<Object[]> rows = em.createQuery(
        "SELECT c.id, COUNT(DISTINCT o.id), SUM(ol.lineTotal) " +
        "FROM Customer c " +
        "JOIN c.orders o JOIN o.lines ol " +
        "WHERE o.status = :paid " +
        "GROUP BY c.id " +
        "HAVING COUNT(DISTINCT o.id) >= :minOrders " +
        "AND SUM(ol.lineTotal) >= :minRevenue " +
        "ORDER BY SUM(ol.lineTotal) DESC, c.id ASC",
        Object[].class)
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("minOrders", 3L)
    .setParameter("minRevenue", new BigDecimal("1000000.00"))
    .getResultList();
~~~

### An Implicit Limitation of INNER JOIN

Only Orders with **at least one OrderLine** appear in the JOIN. If a PAID Order has no lines yet (usually anomalous data per domain), it is not counted in `COUNT(DISTINCT o.id)` in this query. If the report needs to count every PAID Order regardless of lines, use LEFT JOIN to lines or split the query so semantics are exact.

## 22. Filtering by Time Before Grouping

Example: PAID revenue by Customer within a time interval:

~~~jpql
SELECT c.id, SUM(ol.lineTotal)
FROM Customer c
JOIN c.orders o
JOIN o.lines ol
WHERE o.status = :paid
  AND o.placedAt >= :fromInclusive
  AND o.placedAt < :toExclusive
GROUP BY c.id
~~~

Java:

~~~java
Instant from = Instant.parse("2027-05-01T00:00:00Z");
Instant to = Instant.parse("2027-06-01T00:00:00Z");

TypedQuery<Object[]> q = em.createQuery(
    "SELECT c.id, SUM(ol.lineTotal) " +
    "FROM Customer c JOIN c.orders o JOIN o.lines ol " +
    "WHERE o.status = :paid " +
    "AND o.placedAt >= :from " +
    "AND o.placedAt < :to " +
    "GROUP BY c.id",
    Object[].class
);

List<Object[]> rows = q
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("from", from)
    .setParameter("to", to)
    .getResultList();
~~~

Using a **[from, to)** interval (inclusive start, exclusive end) is usually more convenient than guessing `"23:59:59.999"` of the last day, because timestamp precision can differ across Java, JDBC, and the database.

### Reporting Period Timezone

If the business period is **a month in Vietnam time** or another specific timezone, convert the day/month boundaries of that zone into the proper `Instant` before binding. Do not use UTC 00:00 as the start of every business day if the domain defines days in a different zone.

## 23. Grouping by Day/Month: Portable and DB-Specific Approaches

With a `LocalDate` `businessDate` field:

~~~jpql
SELECT o.businessDate, COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
GROUP BY o.businessDate
ORDER BY o.businessDate ASC
~~~

This is a simple and relatively portable way to count Orders by **stored business date**.

### What If You Want to Group by Month?

There are several options:

1. **Add normalized attributes**, such as `businessMonth` (YearMonth is not a portable JPA basic type in all versions; you can store `LocalDate` as first day of month or two fields `businessYear`/`businessMonthNumber`).
2. Use date/time functions supported by the JPQL/provider version and verify mapping down to the DBMS.
3. Use database functions via `FUNCTION(...)` or native SQL when accepting dialect dependency.
4. Use a calendar/date dimension table in a read model for large reports.

Normalized attributes example:

~~~java
@Column(name = "business_year", nullable = false)
private int businessYear;

@Column(name = "business_month", nullable = false)
private int businessMonth;
~~~

JPQL:

~~~jpql
SELECT o.businessYear, o.businessMonth, COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :paid
GROUP BY o.businessYear, o.businessMonth
ORDER BY o.businessYear, o.businessMonth
~~~

This snippet assumes the actual PurchaseOrder has the two new fields mapped and populated consistently; the initial example model did not declare them.

### Using FUNCTION When Accepting Provider/DBMS Dependency

Sketch example:

~~~jpql
SELECT FUNCTION('date_trunc', 'month', o.placedAt), COUNT(o)
FROM PurchaseOrder o
GROUP BY FUNCTION('date_trunc', 'month', o.placedAt)
~~~

`date_trunc` is a PostgreSQL function; how providers infer the result type and support GROUP BY on a FUNCTION expression can differ. Do not treat this query as portable JPQL across all databases.

If complex functions/CTEs must be used, you can choose native SQL and DTO projection, accompanied by DBMS-specific tests.

## 24. DTO Projection for Grouped Results

Returning `Object[]` works but is error-prone when adding or reordering SELECT expressions. For long-lived queries, you can use a **constructor expression**.

DTO:

~~~java
package com.example.shop.dto;

public class CategoryProductStats {

    private final Long categoryId;
    private final String categoryCode;
    private final Long productCount;
    private final Double averagePrice;

    public CategoryProductStats(
            Long categoryId,
            String categoryCode,
            Long productCount,
            Double averagePrice) {
        this.categoryId = categoryId;
        this.categoryCode = categoryCode;
        this.productCount = productCount;
        this.averagePrice = averagePrice;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public String getCategoryCode() {
        return categoryCode;
    }

    public Long getProductCount() {
        return productCount;
    }

    public Double getAveragePrice() {
        return averagePrice;
    }
}
~~~

Query:

~~~java
TypedQuery<CategoryProductStats> query = em.createQuery(
    "SELECT NEW com.example.shop.dto.CategoryProductStats(" +
    "c.id, c.code, COUNT(p), AVG(p.price)) " +
    "FROM Category c LEFT JOIN c.products p " +
    "GROUP BY c.id, c.code " +
    "ORDER BY c.code ASC",
    CategoryProductStats.class
);

List<CategoryProductStats> stats = query.getResultList();
~~~

### Important Points

- `COUNT(p)` returns `Long`, so the constructor accepts Long.
- `AVG(p.price)` returns `Double`; for a category without Products it can be `null`, so the DTO uses `Double` rather than primitive `double`.
- If the category name is needed in the DTO, add `c.name` to SELECT and GROUP BY; the constructor must also change to match.
- DTO results **are not managed entities**. Modifying DTO fields does not trigger dirty checking to update the database.

If a public API requires number formatting and rounding policies, convert the average `Double` to an appropriate representation at the reporting layer; avoid formatting numbers too early inside JPQL if further calculation is desired.

## 25. Should You Group by an Entity?

Some queries write:

~~~jpql
SELECT c, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c
~~~

This may be supported by some providers, but has portability limitations regarding how JPA/DBMSs interpret entire entities in GROUP BY, especially with eager relationships, LOBs, or complex mappings.

For stable reporting, it is usually clearer to write:

~~~jpql
SELECT c.id, c.code, c.name, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.id, c.code, c.name
~~~

If the application genuinely needs full `Category` entities, you can:

1. Run a grouped query returning IDs and aggregates.
2. Use those IDs to load Category with a separate fetch plan.
3. Combine data into DTOs by ID.

The two-step approach incurs an extra query cost but clarifies **aggregate composition** and **entity state/lifecycle**, especially in complex reports.

## 26. HAVING with a Subquery: Comparing Groups Against a System-Wide Baseline

Requirement: **which categories have an average ACTIVE product price higher than the average price of all ACTIVE products**?

This can be expressed as:

~~~jpql
SELECT c.code, AVG(p.price)
FROM Product p JOIN p.category c
WHERE p.status = :active
GROUP BY c.code
HAVING AVG(p.price) > (
    SELECT AVG(p2.price)
    FROM Product p2
    WHERE p2.status = :active
)
ORDER BY AVG(p.price) DESC
~~~

The subquery in HAVING returns the average across the entire ACTIVE Product set; the outer query aggregate returns the average **per category**.

Java:

~~~java
TypedQuery<Object[]> query = em.createQuery(
    "SELECT c.code, AVG(p.price) " +
    "FROM Product p JOIN p.category c " +
    "WHERE p.status = :active " +
    "GROUP BY c.code " +
    "HAVING AVG(p.price) > (" +
    "  SELECT AVG(p2.price) FROM Product p2 " +
    "  WHERE p2.status = :active" +
    ") ORDER BY AVG(p.price) DESC, c.code ASC",
    Object[].class
);

List<Object[]> rows = query
    .setParameter("active", ProductStatus.ACTIVE)
    .getResultList();
~~~

### Subquery Usage Rules

In portable JPQL, subqueries are used in **WHERE** and **HAVING**. Do not assume every database subquery written in `FROM` or an arbitrary `SELECT` expression is also valid JPQL; those cases may be HQL extensions or native SQL.

If a group has NULL AVG, comparison against the global AVG can also yield UNKNOWN. When empty groups must appear, establish NULL/COALESCE logic beforehand.

## 27. HAVING with Correlated Queries

A deeper example: find customers whose PAID order count exceeds **the average PAID order count per customer**, when the domain includes customers with no orders.

Instead of trying to write one giant JPQL query with nested GROUP BYs in FROM, you can:

1. Query each customer's PAID order count using LEFT JOIN + ON.
2. Compute the baseline in a separate query within an appropriate consistent boundary.
3. Filter customers whose COUNT exceeds the threshold using HAVING.

Third-step example:

~~~jpql
SELECT c.id, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id
HAVING COUNT(o) > :averagePaidOrders
~~~

`:averagePaidOrders` is a parameter computed by the application from another statistic per exact definition. **Do not automatically assume two separate queries read a consistent snapshot**; if point-in-time reporting is required, use appropriate transactions/isolation or read models.

With a **correlated** subquery directly on each Customer, you can express certain subset conditions in WHERE:

~~~jpql
SELECT c
FROM Customer c
WHERE (
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
) >= :minOrders
~~~

This counts orders per Customer **without needing GROUP BY in the outer query**. It can fit requirements that only need to return Customer entities meeting a threshold. Performance depends on subquery optimization, indexes, and the DBMS.

### Choosing GROUP BY or Correlated Subquery?

| Requirement | Usually Clear Expression |
| --- | --- |
| Return counts/aggregates for every group | GROUP BY |
| Only get entities meeting a related aggregate condition | GROUP BY + HAVING or correlated subquery in WHERE |
| Need multiple distinct metrics from multiple collections | Split aggregation, avoid fan-out |
| Need derived table/CTE to optimize large reports | Native SQL/read model when needed |

Neither is universally faster. When a query is genuinely slow, inspect the generated SQL and execution plan with representative data.

## 28. Conditional Aggregation: Counting Multiple Statuses on the Same Row

Report requirement: each Category has:

- Total Products.
- Number of ACTIVE Products.
- Number of DRAFT Products.

Instead of `GROUP BY c.code, p.status` creating multiple rows per Category, you can use a CASE expression inside SUM:

~~~jpql
SELECT c.code,
       COUNT(p),
       SUM(CASE WHEN p.status = :active THEN 1 ELSE 0 END),
       SUM(CASE WHEN p.status = :draft THEN 1 ELSE 0 END)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
ORDER BY c.code
~~~

Meaning: `CASE WHEN` turns each row into 1 if it matches the status, otherwise 0, and `SUM` adds them per group. In many modern Jakarta Persistence/Hibernate stacks, this form of conditional aggregation is supported; when strict portability to older providers/versions is required, check CASE syntax inside aggregates and actual return types.

### Empty Groups with LEFT JOIN

For a Category with no Products, `CASE WHEN p.status = ... THEN 1 ELSE 0 END` takes the ELSE 0 branch on the LEFT JOIN row, so SUM yields 0 in this typical model. However, when writing more complex aggregates with nullable values, verify COALESCE and null semantics carefully.

### Do Not Let Status Conditions Leak into WHERE Unintentionally

If you add:

~~~jpql
WHERE p.status = :active
~~~

then before GROUP BY, all DRAFT Products are already filtered out; the Draft count will always be 0 and categories with only Draft products may disappear. When needing **multiple conditional metrics per group**, appropriate conditions belong inside CASE rather than WHERE.

## 29. DISTINCT in SELECT vs DISTINCT in COUNT

Two queries:

~~~jpql
SELECT DISTINCT c.code
FROM Product p JOIN p.category c
~~~

and:

~~~jpql
SELECT c.code, COUNT(DISTINCT p.id)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

serve two different goals:

- `SELECT DISTINCT c.code` returns only unique category codes in the result set; it provides no counts.
- `COUNT(DISTINCT p.id)` counts distinct Product identities in **each group**.

With:

~~~jpql
SELECT DISTINCT c.code, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

`DISTINCT` over the entire result row typically adds no benefit if `GROUP BY c.code` already produces one row per category code; it **does not fix COUNT(p) inflated by other JOINs**.

Place DISTINCT at the right semantic level. If the problem is overcounting Orders when joining lines, use `COUNT(DISTINCT o.id)` rather than simply adding an outer `SELECT DISTINCT`.

## 30. ORDER BY on Grouped Results and Stable Ordering

Example:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
ORDER BY COUNT(p) DESC, c.code ASC
~~~

This sorts by product count descending, then category code ascending when counts are tied.

### Why Is a Tie-Breaker Needed?

If BOOK and TECH both have two Products, `ORDER BY COUNT(p) DESC` alone does not define which comes first. Under pagination, unstable ordering can cause duplicate or skipped groups across queries, even when data has not meaningfully changed.

### Using Aggregate Aliases in ORDER BY

Some JPQL expressions can declare result variables:

~~~jpql
SELECT c.code AS categoryCode, COUNT(p) AS productCount
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
ORDER BY productCount DESC
~~~

Referencing a result variable in ORDER BY has JPQL-supported semantics. However, **do not assume a SELECT alias can replace an aggregate expression inside HAVING across all providers**, because DBMSs/providers differ. The safe, clear approach in HAVING is to repeat `COUNT(p)` or `SUM(...)`.

## 31. Paginating GROUP BY/HAVING Results

For a query returning many groups, you can use:

~~~java
int page = 0;
int size = 20;

List<Object[]> rows = em.createQuery(
        "SELECT c.code, COUNT(p) " +
        "FROM Category c LEFT JOIN c.products p " +
        "GROUP BY c.code " +
        "HAVING COUNT(p) >= :minCount " +
        "ORDER BY COUNT(p) DESC, c.code ASC",
        Object[].class)
    .setParameter("minCount", 2L)
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();
~~~

In this example, `setFirstResult` skips **result groups**, not input Products. You must determine the total number of qualifying groups if the API needs `totalPages`.

### Counting Groups with Complex HAVING Is Not Like COUNTing Products

With:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c JOIN c.products p
GROUP BY c.code
HAVING COUNT(p) >= 5
~~~

`SELECT COUNT(p) FROM Product p` does not return the number of groups; it returns the number of Products. Even `COUNT(DISTINCT c.code)` only counts all categories having products if missing the "COUNT Product >= 5" condition.

Portable JPQL does not share the same ability to use a grouped subquery as a derived table in FROM as many SQL dialects. Practical options:

1. With few groups, retrieve the list of group keys and count in the application layer (unsuitable for very large reports).
2. Build an equivalent group-counting query using a correlated subquery in WHERE.
3. Use native SQL with a CTE/derived table when complex group counting must be efficient.
4. Create a read model/materialized view if statistics are large and require repeated pagination.

### A Way to Count Groups Meeting a Threshold via Correlated Subquery

~~~jpql
SELECT COUNT(c)
FROM Category c
WHERE (
    SELECT COUNT(p)
    FROM Product p
    WHERE p.category = c
) >= :minCount
~~~

This is the count of Categories with at least `minCount` Products by this definition, including empty categories when `minCount=0`. Ensure **every filter condition matches** the page query. If the page query counts only ACTIVE, the count subquery must also count only ACTIVE.

## 32. GROUP BY with Native SQL and JPQL Limits

JPQL supports common grouping cases using entity paths. For complex reports, DBMSs may additionally support:

- CTEs (`WITH ...` in SQL).
- Derived tables in FROM.
- Window functions such as `ROW_NUMBER() OVER (...)` or `SUM(...) OVER (...)`.
- `ROLLUP`, `CUBE`, `GROUPING SETS`.
- Percentiles, median, statistical aggregates.
- Filtered aggregates such as `COUNT(*) FILTER (WHERE ...)`.
- Materialized views.

These features **should not be treated as portable JPQL syntax** just because the DBMS supports them. You can use native SQL or provider extensions as required.

PostgreSQL example counting groups satisfying HAVING using a CTE:

~~~sql
WITH category_counts AS (
    SELECT c.id, COUNT(p.id) AS product_count
    FROM categories c
    LEFT JOIN products p ON p.category_id = c.id
    GROUP BY c.id
)
SELECT COUNT(*)
FROM category_counts
WHERE product_count >= :min_count;
~~~

This is **illustrative native SQL**, not JPQL. Named parameter syntax in native queries is supported by many providers, though the most portable parameter style/types for native SQL must adhere to the API and provider in use.

### When Should You Switch to Native SQL?

When DB-specific features offer clear benefits in business expressiveness or performance, and the project accepts dialect dependency costs. Do not rewrite every report in native SQL just because you encounter `GROUP BY`; simple groupings in JPQL still have the advantage of tracking entity mappings and supporting multiple DBMSs.

## 33. Performance of GROUP BY and HAVING

Aggregates can consume significant CPU, I/O, memory, or temporary storage on large datasets. A query:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
WHERE p.status = :active
GROUP BY c.code
HAVING COUNT(p) >= :minCount
~~~

over a few hundred records behaves very differently than over hundreds of millions of Products.

### 33.1. Filter Early with WHERE

If only ACTIVE is needed, filtering:

~~~jpql
WHERE p.status = :active
~~~

before GROUP BY usually reduces input row counts. Do not move non-aggregate predicates into HAVING when they do not depend on aggregated results.

### 33.2. Index Filtering and Joining Columns

For example, the Product schema has:

~~~sql
CREATE INDEX idx_products_status_category
ON products(status, category_id);
~~~

This index can assist certain queries filtering by status and grouping/joining by category. However, there is no single "best" index for every condition:

- What percentage of Products are ACTIVE?
- Does the query usually filter by tenant, date, or category first?
- Does the DBMS use an index-only scan?
- Does the price column need to be covered for AVG/SUM?
- Is grouping performed via hash aggregate or sort aggregate?

Use `EXPLAIN`/execution plans and measure on representative data rather than picking indexes solely from the JPQL string.

### 33.3. Avoid Unnecessary JOINs

If Product has a `category_id` FK and the goal is only to count by category identity, the provider/SQL may have better optimization options if not forced to JOIN to fetch category names. In JPQL, using relationship paths and mapping conditions must still remain portable. For heavy queries, evaluate the generated SQL and decide whether FK projection, navigation, or native SQL is appropriate.

### 33.4. Check Row Counts After JOIN

Before optimizing COUNT/SUM, check the **cardinality** of each JOIN. A fan-out from multiple collections can produce vast intermediate rows that are both slow and numerically wrong. This is usually a more severe query design bug than a missing index.

### 33.5. Pre-Aggregation and Read Models

For frequently read monthly revenue reports, a summary table can be used:

~~~text
monthly_revenue
------------------------------------
business_year | business_month | revenue
~~~

This is a dedicated read model, updated by batch/events or reconciled data streams. When choosing this approach, define **acceptable statistical latency**, and do not claim the summary table is always real-time.

## 34. Grouped Results and Transaction Isolation

Suppose the query:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c LEFT JOIN c.products p
GROUP BY c.code
~~~

runs twice inside a transaction while another transaction inserts a new Product and commits.

Whether the result changes depends on:

- DBMS isolation level (e.g. READ COMMITTED vs snapshot modes).
- When the statement acquires its snapshot.
- Whether pending changes exist in the persistence context and which flush mode applies.
- Whether the provider uses a query cache.
- Whether the queries execute in the same transaction/connection.

**GROUP BY does not automatically provide a consistent snapshot across multiple queries.** If an API runs a page query and a separate COUNT query, INSERT/DELETE/UPDATEs in between can alter the results.

### Does the First-Level Cache Keep All Aggregates Fixed?

No. The JPA identity map manages **entity instances**, whereas `COUNT`/`SUM` are scalar aggregates computed from query results and transactional visibility. Having a managed Product entity does not mean a subsequent `SELECT COUNT(p)` returns an old cached number from the first-level cache.

### AUTO Flush and Pending Changes

If a transaction just added a new Product or changed a managed Product's status, and then runs JPQL GROUP BY with `FlushModeType.AUTO`, JPA must ensure pending changes that could affect query results are reflected per specification rules. The provider may flush before the query.

With `FlushModeType.COMMIT`, the impact of unsynchronized changes on queries before commit is not defined identically to AUTO. **Do not confuse flush mode with database isolation level.**

## 35. Grouping and Data Access Permissions

An aggregate query can **leak information** even if it only returns COUNT:

~~~jpql
SELECT c.code, COUNT(p)
FROM Category c JOIN c.products p
GROUP BY c.code
~~~

If a multi-tenant application does not restrict data by tenant, users can observe product counts of other tenants. A query does not have to return detailed names or IDs to constitute a leak.

When an entity has a `tenantId` field, the query must apply the proper filter:

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
WHERE p.tenantId = :tenantId
GROUP BY c.code
~~~

This assumes Product is extended with `tenantId`; the simple model at the beginning of the lesson did not declare that field.

### Security Principles

- Apply tenant/authorization filters **before aggregation** at the data source.
- Do not filter only final group results after input data from different tenants has been mixed.
- If a category is shared across tenants, clarify whether grouping is by tenant and category identity or by system-wide category code.
- Check both page queries and group-count queries.
- For native SQL or bulk jobs, verify whether row-level security/filters still apply.

`TypedQuery<Object[]>` or DTOs only provide type safety; they **do not automatically enforce authorization**.

## 36. Aggregate Queries as a Reusable Service

Let us write a DTO for reporting ACTIVE product counts per category:

~~~java
package com.example.shop.dto;

public class ActiveCategoryCount {

    private final Long categoryId;
    private final String categoryCode;
    private final Long activeCount;

    public ActiveCategoryCount(
            Long categoryId,
            String categoryCode,
            Long activeCount) {
        this.categoryId = categoryId;
        this.categoryCode = categoryCode;
        this.activeCount = activeCount;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public String getCategoryCode() {
        return categoryCode;
    }

    public Long getActiveCount() {
        return activeCount;
    }
}
~~~

Service:

~~~java
package com.example.shop;

import com.example.shop.dto.ActiveCategoryCount;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public class CategoryReportService {

    private final EntityManager em;

    public CategoryReportService(EntityManager em) {
        this.em = em;
    }

    public List<ActiveCategoryCount> findCategories(
            long minActiveCount, int maxResults) {

        if (minActiveCount < 0) {
            throw new IllegalArgumentException(
                    "Count threshold must be >= 0");
        }
        if (maxResults < 1 || maxResults > 200) {
            throw new IllegalArgumentException(
                    "maxResults must be in [1, 200]");
        }

        TypedQuery<ActiveCategoryCount> q = em.createQuery(
            "SELECT NEW com.example.shop.dto.ActiveCategoryCount(" +
            "c.id, c.code, COUNT(p)) " +
            "FROM Category c " +
            "LEFT JOIN c.products p ON p.status = :active " +
            "GROUP BY c.id, c.code " +
            "HAVING COUNT(p) >= :minCount " +
            "ORDER BY COUNT(p) DESC, c.id ASC",
            ActiveCategoryCount.class
        );

        return q
            .setParameter("active", ProductStatus.ACTIVE)
            .setParameter("minCount", minActiveCount)
            .setMaxResults(maxResults)
            .getResultList();
    }
}
~~~

### Why Is the Service Designed This Way?

1. **Starts from Category** so categories without products can be preserved.
2. **LEFT JOIN ... ON** attaches only ACTIVE Products without dropping empty categories.
3. **COUNT(p)** counts attached Products, returning 0 when none exist.
4. **GROUP BY c.id, c.code** clearly identifies each category.
5. **HAVING** enforces the threshold condition at the group level.
6. **ORDER BY COUNT DESC, c.id ASC** provides a stable order when counts tie.
7. **DTO constructor** specifies result types without requiring `Object[]` casts.
8. **Parameter binding** keeps values outside the query structure.
9. **setMaxResults** prevents returning unbounded result sets.

Read-only methods still require defining EntityManager boundaries, transaction/isolation, data access permissions, and persistence context lifetime per usage environment. Do not share the same EntityManager across threads.

## 37. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `COUNT(p)` in WHERE | Aggregates are invalid at row-level filtering | Move to HAVING |
| SELECT `p.sku` while only GROUP BY `c.code` | Unclear which SKU represents the group | Group by SKU too or use a proper aggregate |
| GROUP BY `c.name` when names are not unique | Merges different categories | Group by ID/real business key |
| Using INNER JOIN when wanting empty groups | Categories without Products disappear | Start from Category, use LEFT JOIN |
| LEFT JOIN with `p.status=:active` in WHERE | Eliminates NULL rows, losing categories with 0 ACTIVE | Put condition in ON or use conditional aggregation |
| Using `COUNT(c)` to count Products in LEFT JOIN | Category is still counted when it has no Products | Use `COUNT(p)` |
| Using `COUNT(o)` after joining OrderLine | Counts each Order multiple times | `COUNT(DISTINCT o.id)` |
| Using `SUM(DISTINCT lineTotal)` against fan-out | Drops distinct lines having the same monetary amount | Fix JOIN or aggregate by identity |
| Assuming AVG of BigDecimal returns BigDecimal | Wrong DTO/TypedQuery type | AVG returns Double per JPQL |
| Assuming empty SUM returns 0 | Receives NULL, risking NPE | Accept NULL or use COALESCE |
| Using `COUNT(*)` out of SQL habit in JPQL | Non-portable syntax/style in JPQL queries | Use `COUNT(p)` or `COUNT(p.id)` with proper alias |
| Concatenating input into HAVING/ORDER BY | Query injection, syntax errors | Bind values, whitelist structure |
| Using `GROUP BY p.createdAt` to group by day | Groups by exact timestamp, many groups per day | Group by businessDate or supported date function |
| Grouping by day ignoring timezone | Wrong business-day numbers | Normalize businessDate in business zone |
| Paginated query has HAVING but count query just does COUNT Product | Wrong total page count | Count groups matching the same conditions |
| Using JPQL subquery in FROM like SQL CTE | Not portable JPQL syntax | Use correlated subquery in WHERE/HAVING or native SQL |
| Using HAVING to filter plain row conditions | Harder to read, may waste processing | Prefer WHERE when aggregates aren't needed |
| Omitting tenant filter before GROUP BY | Aggregates mix tenant data | Filter/restrict access at source |
| Expecting JPQL GROUP BY to always be real-time | Query depends on transactions/caches/replication | Define consistency policy |
| Choosing indexes just from GROUP BY names | May fail to improve query plan | EXPLAIN and measure on real data |

## 38. Process for Designing a GROUP BY/HAVING Report

When receiving an aggregation requirement, proceed in order:

1. **Identify the entity being counted/summed:** Product, Order, OrderLine, or Customer?
2. **Identify the grouping key:** a Category entity, status, business date, or multi-attribute combination?
3. **Identify the metric unit:** COUNT of records, SUM of line amounts, AVG product price, MAX stock?
4. **Identify the right data source:** price at purchase time or current price; PAID status or settled?
5. **Design JOINs:** what unit does one post-JOIN row represent, and is there fan-out?
6. **Decide if empty groups are needed:** if yes, examine LEFT JOIN and ON condition placement.
7. **Write WHERE:** filter only valid input rows for aggregation.
8. **Write GROUP BY:** group by real keys, avoiding non-unique display names.
9. **Write SELECT:** non-aggregate scalars must match the grouping key.
10. **Write HAVING:** retain groups based on COUNT/SUM/AVG/MIN/MAX.
11. **Handle NULLs:** COUNT=0 differs from SUM/AVG=NULL; use COALESCE if domain requires it.
12. **Choose Java types:** Long for COUNT, Double for AVG, BigDecimal for SUM of BigDecimal money, DTO when needed.
13. **Explicit ORDER BY:** tie-breaker when groups have equal metrics.
14. **Pagination and group counting:** total group count differs from source row count.
15. **Protect data:** tenant/authorization filters before aggregation.
16. **Check performance and consistency:** SQL plan, indexes, isolation, report timestamp.

A quick self-check flow:

~~~text
"How many" of WHAT do I want?
              |
              v
After JOIN, is one row actually one of those "things"?
        |                         |
       Yes                       No
        |                         |
        v                         v
   Pick COUNT/SUM           Fix JOIN, DISTINCT right
        |                   target, or split queries
        +------------+------------+
                     |
                     v
        Group by which key?
                     |
                     v
        Filter rows with WHERE
                     |
                     v
        GROUP BY -> aggregate
                     |
                     v
        HAVING -> filter groups
                     |
                     v
        DTO / ORDER BY / page
~~~

## 39. Practice Exercises

### Exercise 1 — Count Products by Category

Write JPQL returning category code and Product count for each category.

**Hint:**

~~~jpql
SELECT c.code, COUNT(p)
FROM Product p JOIN p.category c
GROUP BY c.code
~~~

### Exercise 2 — Filter Categories with Five or More Products

From Exercise 1, keep only categories with Product count five or higher.

**Hint:** add `HAVING COUNT(p) >= :minCount` and bind `5L`.

### Exercise 3 — Count Only ACTIVE

Requirement: count only ACTIVE Products in each category. Should `p.status=:active` be placed in WHERE or HAVING?

**Hint:** WHERE if only reporting categories that have ACTIVE Products; if categories with 0 ACTIVE must be kept, use LEFT JOIN ... ON.

### Exercise 4 — Keep Groups with 0 Products

Want every Category to appear, including Categories with no Products yet. Which entity should you start from and which JOIN should you use?

**Hint:** `FROM Category c LEFT JOIN c.products p`, then `COUNT(p)`.

### Exercise 5 — LEFT JOIN and WHERE

Why does `LEFT JOIN c.products p WHERE p.status=:active` fail to keep categories without ACTIVE Products?

**Hint:** WHERE eliminates rows with `p=NULL`. Move the filter into ON.

### Exercise 6 — Two Grouping Attributes

Write a query counting Products by `Category.code` and `Product.status`.

**Hint:** `GROUP BY c.code, p.status`, select both attributes and COUNT(p).

### Exercise 7 — HAVING and AVG

Find Categories whose average ACTIVE Product price is above 500,000.

**Hint:** `WHERE p.status=:active GROUP BY c.code HAVING AVG(p.price)>:threshold`. Remember AVG type is Double.

### Exercise 8 — Counting Orders When Joining Multiple Lines

A customer has two Orders, each with five OrderLines. What result does a query joining OrderLine and using `COUNT(o)` produce?

**Hint:** it may return 10. To count Orders, use `COUNT(DISTINCT o.id)`.

### Exercise 9 — Doubled Revenue

An Order has 3 lines and 2 payment attempts. What happens when a query joins both collections simultaneously and runs SUM(lineTotal)?

**Hint:** fan-out multiplies rows, so revenue can be double-counted. Fix the JOIN source or split aggregation; do not arbitrarily use SUM(DISTINCT amount).

### Exercise 10 — SUM with Empty Groups

A Customer has no OrderLines yet. With LEFT JOIN and `SUM(ol.lineTotal)`, how should the result be handled?

**Hint:** SUM can be NULL; use `COALESCE(SUM(...), :zero)` if the report wants to display 0.

### Exercise 11 — DTO Constructor

Query selects `c.id, c.code, COUNT(p), AVG(p.price)`. What parameter types does the DTO constructor need?

**Hint:** `Long, String, Long, Double`; Double needs to be nullable for empty categories.

### Exercise 12 — GROUP BY and Selected Fields

Why does `SELECT c.code, p.sku, COUNT(p) ... GROUP BY c.code` fail to properly represent one row per category?

**Hint:** each Category can have multiple SKUs, so there is no single representative SKU.

### Exercise 13 — Paginating Groups

A `GROUP BY c.code HAVING COUNT(p)>=5` query is paginated. Can `SELECT COUNT(p)` be used for total number of pages?

**Hint:** no, you need to count **the number of groups matching HAVING**, not the total number of Products.

### Exercise 14 — Reporting Period in Local Time

The system stores `placedAt` as Instant, and the business wants daily revenue in Vietnam time. Why can grouping directly by UTC date be wrong?

**Hint:** times near UTC midnight may fall on a different date in Vietnam timezone; you need businessDate or zone-aligned timestamp boundaries.

### Exercise 15 — Tenant Scoping

A multi-tenant application runs a GROUP BY query without a tenant condition. Even though it only returns COUNT, is there a data leakage risk?

**Hint:** yes. Aggregates also reveal information; filter data at the source before GROUP BY.

### Exercise 16 — Subquery in HAVING

Want to retrieve categories whose average price is higher than the system-wide average. Can a `SELECT AVG(p2.price)` subquery be placed inside HAVING?

**Hint:** yes, where JPQL allows subqueries in WHERE/HAVING. Keep the same ACTIVE filter if comparing against the ACTIVE set.

### Exercise 17 — DISTINCT at the Wrong Level

A query joins Order and OrderLine and runs `SELECT DISTINCT c.id, COUNT(o)`. Why can COUNT(o) still be too large?

**Hint:** outer SELECT DISTINCT only deduplicates final result rows; it does not fix COUNT values already calculated over multiplied JOIN rows. Use COUNT(DISTINCT o.id).

### Exercise 18 — Reading a Report Twice

A COUNT-by-category query runs twice, and another transaction inserts a Product in between. Does merely using `TypedQuery<Object[]>` guarantee identical results?

**Hint:** no. Results depend on isolation/snapshot, flush mode, and data source; TypedQuery only specifies the Java type.

## 40. Mental Formula Summary

| Question | Typical JPQL Tool Needed |
| --- | --- |
| "Only ACTIVE Products?" | `WHERE p.status=:active` |
| "How many Products per category?" | `GROUP BY c.id` + `COUNT(p)` |
| "Only categories with at least N Products?" | `HAVING COUNT(p)>=:n` |
| "Average price per category?" | `AVG(p.price)` |
| "Only categories with high average price?" | `HAVING AVG(p.price)>:minAvg` |
| "Keep categories without Products?" | `LEFT JOIN` + `COUNT(p)` |
| "Count only ACTIVE while keeping empty categories?" | `LEFT JOIN ... ON p.status=:active` |
| "Count Orders after joining OrderLines?" | `COUNT(DISTINCT o.id)` |
| "Total amount of OrderLines?" | `SUM(ol.lineTotal)` with non-multiplying JOIN |
| "Total equals 0 when no lines exist?" | `COALESCE(SUM(...), :zero)` |
| "Return type-safe grouped results?" | `SELECT NEW ...DTO(...)` + `TypedQuery<DTO>` |
| "Sort multiple groups tied on COUNT?" | `ORDER BY COUNT(...) DESC, key ASC` |
| "Count total groups after HAVING?" | Equivalent group-counting query or native SQL/CTE |

## Conclusion

**`GROUP BY` and `HAVING` are two core tools for writing aggregate reports in JPQL.** `GROUP BY` partitions rows by a grouping key; `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` compute metrics per group; `HAVING` filters groups whose metrics meet conditions. Conversely, `WHERE` filters individual rows before grouping, so condition placement directly affects the result.

When writing grouped queries in JPA, keep these principles in mind: **use Java entities and attributes instead of SQL table/column names; select scalars compatible with GROUP BY; choose correct aggregate result types; understand how COUNT and SUM treat NULL; use LEFT JOIN and ON if preserving empty groups; avoid data multiplication from JOINs; and apply DISTINCT only to the exact entity being counted**. If queries involve financial figures or multiple collections, verify units and data sources before optimizing syntax.

A good GROUP BY/HAVING query does not merely run: it must **count/sum the right business unit, handle empty data transparently, return strongly typed results, respect authorization, and stay consistent with transactions**. When those guarantees hold, JPQL lets you build most standard grouped reports over the entity model without writing per-DBMS SQL manually.
