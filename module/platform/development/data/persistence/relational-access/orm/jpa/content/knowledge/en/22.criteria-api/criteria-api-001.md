# When to Build Dynamic Queries with Criteria API in JPA

In a JPA application, many queries have a fixed structure: finding an order by ID, retrieving all paid orders, or listing products by category. For such requirements, JPQL is usually concise and easy to read.

The situation changes when a user opens an **advanced search** screen. Some users only select the order status; others also filter by a date range; still others enter a customer name, a total amount range, a product present in the order, and a sort order. Conditions can appear or be absent independently.

If you try to write a separate JPQL query for every combination, the number of variants grows rapidly. If you concatenate JPQL strings arbitrarily, the application easily produces hard-to-maintain code, incorrect conditions, inconsistent pagination, and risks when handling dynamic input.

The **Criteria API** is a standard Jakarta Persistence API that helps build a query expression tree in Java instead of constructing all JPQL as text strings. It is a very suitable tool when **the query shape depends on runtime conditions**, especially when there are many optional filters and predicate-building logic needs to be reused.

This lesson focuses on the question of **when to use the Criteria API**, while guiding you through building dynamic queries in a structured way: adding optional conditions, combining AND/OR, JOIN, EXISTS, date ranges, LIKE searches, sorting, pagination, COUNT, projections, and testing. The goal is not to replace every JPQL query with Criteria, but to know how to **choose a tool whose complexity matches the business requirements**.

## 1. Starting from the Problem: Order Search Screen

Suppose an e-commerce system has an order search screen with the following fields:

- Status: NEW, PAID, CANCELLED.
- Customer: filter by ID.
- Created date from and to.
- Minimum and maximum total amount.
- Keyword to search by order number or customer name.
- Product appearing in at least one line of the order.
- With or without order lines.
- Sort by creation date, total amount, or order number.
- Pagination by page number and page size.

Users do not have to fill in everything. For example:

~~~text
Request A:
  status = PAID
  page = 0
  size = 20

Request B:
  customerId = 42
  createdFrom = 2026-01-01T00:00:00Z
  createdTo   = 2026-02-01T00:00:00Z
  minTotal = 500000
  sort = TOTAL_DESC

Request C:
  keyword = "nguyen"
  productId = 17
  hasLines = true
~~~

For each request, the actual `WHERE` structure differs:

~~~sql
-- Request A
WHERE status = 'PAID'
~~~

~~~sql
-- Request B
WHERE customer_id = 42
  AND created_at >= :from
  AND created_at < :to
  AND total_amount >= 500000
~~~

~~~sql
-- Request C, conceptual
WHERE (
    LOWER(order_number) LIKE :keyword
    OR LOWER(customer_name) LIKE :keyword
)
AND EXISTS (
    SELECT 1
    FROM order_line l
    WHERE l.order_id = o.id
      AND l.product_id = 17
)
~~~

The system may add new filters over time. This is the **practical motivation** for using the Criteria API: building query structures from conditional components rather than maintaining a large set of JPQL variants.

### 1.1. How Does the Number of Condition Combinations Grow?

If there are \(n\) independent filters and each filter has two states — provided or not — then theoretically there are up to:

\[
2^n
\]

presence/absence combinations. With 8 filters, there are up to 256 combinations; with 10 filters, up to 1,024 combinations.

That does **not** mean you have to write 1,024 JPQL queries, because there are alternatives such as null-parameter conditions or query builders. However, it illustrates why handling every combination manually with `if/else` can become very difficult to control.

The Criteria API lets you create **a single query-building pipeline** where each filter contributes a `Predicate` when needed.

## 2. Cases Where Criteria API Is Not Needed

You should not use Criteria just because the application uses JPA.

For example, a fixed query:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status " +
        "ORDER BY o.createdAt DESC",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
~~~

In this case, JPQL is clear, short, and easy to review. The equivalent Criteria version is usually longer:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(root)
  .where(cb.equal(root.get("status"), OrderStatus.PAID))
  .orderBy(cb.desc(root.get("createdAt")));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
~~~

Both snippets express the same goal. If a query has no significant dynamic parts, Criteria adds extra code without clear benefit.

### 2.1. Initial Selection Rules

| Use case characteristics | Usually consider |
|---|---|
| Query with fixed structure, few conditions | JPQL or named query |
| One or two parameters always present | JPQL with `setParameter` |
| Many filters that can be omitted, added/removed independently | Criteria API |
| Nested AND/OR conditions driven by configuration | Criteria API or a suitable query DSL |
| Need to compose multiple shared predicate groups | Criteria API, Specification, or predicate builder |
| JOIN/EXISTS clauses change depending on filters | Criteria API is worth considering |
| Very specialized SQL query with CTE/window/vendor features | Native SQL, jOOQ, or a suitable solution |
| Only need to fetch an entity by primary key | `EntityManager.find` / repository |
| Fixed reporting query, simple projection | JPQL constructor expression may be shorter |
| Project uses Spring Data with optional filters | Specification built on Criteria may be convenient |

**The decision criterion is not "Criteria is faster than JPQL", but "does building the query dynamically in Java reduce complexity and bugs?"** Both JPQL and Criteria are translated into SQL by the provider; performance mainly depends on the generated SQL, data, indexes, and execution plan.

## 3. Four Core Components of the Criteria API

The main API resides in `jakarta.persistence.criteria`.

~~~java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Predicate;
~~~

A typical query is built using:

1. **`CriteriaBuilder`**: factory for creating expressions, predicates, operations, and queries.
2. **`CriteriaQuery<T>`**: query tree with result type `T`.
3. **`Root<T>`**: root entity in the FROM clause, equivalent to an alias in JPQL.
4. **`Predicate`**: conditional expression used in WHERE/HAVING.

Example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Predicate paid =
    cb.equal(order.get("status"), OrderStatus.PAID);

cq.select(order);
cq.where(paid);

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
~~~

Equivalent JPQL:

~~~sql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
~~~

In the Criteria example, `OrderStatus.PAID` is a value in the Criteria expression; the provider is responsible for translating it to SQL and binding it according to its mechanism.

### 3.1. CriteriaQuery Differs from TypedQuery

These two lines are often confused:

~~~java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
~~~

~~~java
TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);
~~~

`CriteriaQuery` is the **structural description of the query**. It has not executed any SQL yet. `TypedQuery` is the JPA object used to set runtime options such as pagination, hints, and lock mode, and to execute via `getResultList()`.

You can visualize it as:

~~~text
CriteriaBuilder
       |
       v
CriteriaQuery<T>  -- builds expression tree
       |
       +-- Root<T>
       +-- Predicate
       +-- Selection
       +-- Order
       +-- GroupBy
       |
       v
EntityManager.createQuery(criteriaQuery)
       |
       v
TypedQuery<T>
       |
       +-- setFirstResult(...)
       +-- setMaxResults(...)
       +-- setParameter(...)
       +-- setHint(...)
       |
       v
getResultList() / getSingleResult()
       |
       v
JPA provider -> SQL -> Database
~~~

### 3.2. Criteria Does Not Operate on SQL Directly

`root.get("status")` accesses the **Java entity attribute**, not the SQL column name. The JPA provider maps that attribute to `status` or the column name declared via annotations.

Similarly, `root.join("customer")` works with the entity relationship and does not necessarily produce a SQL JOIN with the exact same Java syntax in every configuration.

## 4. Entity Model Used Throughout the Lesson

Suppose we have the entities `Customer`, `Product`, `PurchaseOrder`, and `OrderLine`.

### 4.1. Status Enum

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

### 4.2. Customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

### 4.3. Product

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 50)
    private String sku;

    protected Product() {
    }

    public Long getId() {
        return id;
    }
}
~~~

### 4.4. PurchaseOrder

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(name = "order_number", nullable = false,
            unique = true, length = 40)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }
}
~~~

### 4.5. OrderLine

~~~java
package com.example.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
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

    private int quantity;

    protected OrderLine() {
    }
}
~~~

The entities are simplified to illustrate Criteria. In a real project, you need to add business constructors, validation, migrations, methods, and appropriate constraints.

Main relationships:

~~~text
Customer (1) ---- (N) PurchaseOrder
                           |
                           | 1
                           v
                      OrderLine (N) ---- (1) Product
~~~

## 5. Defining a Filter Container Object

Before writing Criteria, you should group search parameters into a clear data type instead of passing ten separate parameters.

Java record example:

~~~java
package com.example.shop.search;

import com.example.shop.domain.OrderStatus;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderSearchFilter(
    OrderStatus status,
    Long customerId,
    Instant createdFromInclusive,
    Instant createdToExclusive,
    BigDecimal minTotal,
    BigDecimal maxTotal,
    String keyword,
    Long productId,
    Boolean hasLines,
    int page,
    int size,
    OrderSort sort,
    boolean descending
) {}
~~~

Sort enum:

~~~java
package com.example.shop.search;

public enum OrderSort {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}
~~~

**Important point:** Null fields represent filters that are **not applied**. Specifically, `page`, `size`, and `sort` should be normalized and validated before the repository builds the query.

Example:

~~~text
OrderSearchFilter:
    status                 = PAID
    customerId             = null
    createdFromInclusive   = 2026-01-01T00:00:00Z
    createdToExclusive     = 2026-02-01T00:00:00Z
    minTotal               = 500000
    maxTotal               = null
    keyword                = "hanoi"
    productId              = null
    hasLines               = null
    page                   = 0
    size                   = 20
    sort                   = CREATED_AT
    descending             = true
~~~

In this case, the repository does not create conditions for `customerId`, `maxTotal`, `productId`, or `hasLines`.

### 5.1. Distinguishing Null, Empty, and Valid Values

Some rules should be decided at the input layer:

- `status = null`: do not filter by status.
- `keyword = null` or blank: do not filter by keyword.
- `minTotal = 0`: **can be a valid condition** and must not be ignored just because it is zero.
- `hasLines = false`: **has business meaning**, completely different from null.
- `customerId = 0`: may be invalid and should not be automatically treated as "no filter".
- `page < 0` or `size <= 0`: must be rejected or normalized according to the API contract.

A good query builder does not arbitrarily interpret every "falsy" value as absent.

## 6. How to Build a Dynamic Predicate List

The foundational technique is to create a `List<Predicate>`, add a condition when a filter value is present, and then combine them all with `cb.and(...)`.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

List<Predicate> predicates = new ArrayList<>();

if (filter.status() != null) {
    predicates.add(
        cb.equal(root.get("status"), filter.status())
    );
}

if (filter.customerId() != null) {
    predicates.add(
        cb.equal(
            root.get("customer").get("id"),
            filter.customerId()
        )
    );
}

if (filter.minTotal() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            root.get("totalAmount"),
            filter.minTotal()
        )
    );
}

cq.select(root);
cq.where(predicates.toArray(Predicate[]::new));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
~~~

When a filter is not provided, **there is no corresponding predicate**. The resulting SQL has a cleaner set of conditions instead of trying to use a large number of null expressions.

### 6.1. Why Is `List<Predicate>` a Good Pattern?

Each `if` block has a single responsibility:

~~~text
status present?       ---> add status = ?
customerId present?   ---> add customer_id = ?
minTotal present?     ---> add total_amount >= ?
keyword present?      ---> add LIKE condition group
productId present?    ---> add EXISTS subquery
~~~

With n filters, the code tends to grow linearly with n rather than having to write each combination separately.

### 6.2. What If the Predicate List Is Empty?

~~~java
cq.where(predicates.toArray(Predicate[]::new));
~~~

When there are no predicates, passing an empty array means there is no restriction. Note: the `where` method replaces any previously set restrictions; do not call `where` multiple times thinking it automatically joins them with AND every time.

Example with **wrong expectation**:

~~~java
cq.where(cb.equal(root.get("status"), OrderStatus.PAID));
cq.where(cb.equal(root.get("customer").get("id"), 42L));
~~~

The second `where` call **replaces** the restriction set by the first call; it does not automatically become:

~~~sql
status = 'PAID' AND customer_id = 42
~~~

The right way is to combine them:

~~~java
cq.where(
    cb.and(
        cb.equal(root.get("status"), OrderStatus.PAID),
        cb.equal(root.get("customer").get("id"), 42L)
    )
);
~~~

or collect predicates into a list and call `where` once.

## 7. `cb.conjunction()` and `cb.disjunction()`

There are cases where a query builder needs an initial predicate.

~~~java
Predicate all = cb.conjunction();
~~~

`cb.conjunction()` represents a **true** condition when it has no operands. It is useful when starting to build a set of ANDs:

~~~java
Predicate combined = cb.conjunction();

if (filter.status() != null) {
    combined = cb.and(
        combined,
        cb.equal(root.get("status"), filter.status())
    );
}
~~~

Similarly:

~~~java
Predicate none = cb.disjunction();
~~~

`cb.disjunction()` with no operands means **false**; it can be used as a starting point for a set of ORs.

### 7.1. Do Not Confuse an Empty AND with an Empty OR

Logically:

~~~text
AND with 0 conditions -> TRUE
OR  with 0 conditions -> FALSE
~~~

Therefore, if the requirement is "has at least one status in the list" but the status list is empty, returning all records is a completely different decision from returning no records.

The application must define the semantics of an empty collection according to business rules, rather than accidentally letting a query builder fall back to a broader result than expected.

## 8. Combining AND and OR in Clear Groups

Scenario:

> Retrieve PAID orders, and the keyword must match **either the order number or the customer name**.

Desired logic:

~~~text
status = PAID
AND (
    orderNumber LIKE keyword
    OR customer.name LIKE keyword
)
~~~

Criteria:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);

Path<String> orderNumber =
    root.get("orderNumber");

Path<String> customerName =
    customer.get("name");

String pattern = "%hanoi%";

Predicate matchOrderNumber =
    cb.like(cb.lower(orderNumber), pattern);

Predicate matchCustomerName =
    cb.like(cb.lower(customerName), pattern);

Predicate keywordGroup = cb.or(
    matchOrderNumber,
    matchCustomerName
);

Predicate finalFilter = cb.and(
    cb.equal(root.get("status"), OrderStatus.PAID),
    keywordGroup
);

cq.where(finalFilter);
~~~

Conceptual SQL:

~~~sql
WHERE status = 'PAID'
  AND (
      LOWER(order_number) LIKE '%hanoi%'
      OR LOWER(customer.name) LIKE '%hanoi%'
  )
~~~

### 8.1. Operator Precedence Pitfall

If accidentally expressed as:

~~~text
(status = PAID AND orderNumber LIKE keyword)
OR customerName LIKE keyword
~~~

a CANCELLED order could also appear just because the customer name matches the keyword.

When building Criteria, use `cb.and` and `cb.or` with a clear structure to avoid misplacing parentheses in a JPQL string.

### 8.2. OR Between Multiple Condition Groups

For example, retrieve:

- PAID orders with a total amount of one million or more; **or**
- NEW orders created on the current day.

~~~java
Predicate paidHighValue = cb.and(
    cb.equal(root.get("status"), OrderStatus.PAID),
    cb.greaterThanOrEqualTo(
        root.get("totalAmount"),
        new BigDecimal("1000000.00")
    )
);

Predicate newToday = cb.and(
    cb.equal(root.get("status"), OrderStatus.NEW),
    cb.greaterThanOrEqualTo(root.get("createdAt"), dayStart),
    cb.lessThan(root.get("createdAt"), nextDayStart)
);

cq.where(cb.or(paidHighValue, newToday));
~~~

Equivalent to:

~~~text
(PAID AND total >= 1_000_000)
OR
(NEW AND createdAt >= dayStart AND createdAt < nextDayStart)
~~~

This is where Criteria is beneficial when logical groups are toggled on/off or nested based on application configuration.

## 9. Filtering Numeric Ranges and Time Ranges

A common requirement:

> Total amount from min to max, creation time from from to to.

### 9.1. Numeric Range

~~~java
if (filter.minTotal() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            root.get("totalAmount"),
            filter.minTotal()
        )
    );
}

if (filter.maxTotal() != null) {
    predicates.add(
        cb.lessThanOrEqualTo(
            root.get("totalAmount"),
            filter.maxTotal()
        )
    );
}
~~~

If both are present, validation is needed:

~~~java
if (minTotal != null && maxTotal != null
        && minTotal.compareTo(maxTotal) > 0) {
    throw new IllegalArgumentException(
        "minTotal must be <= maxTotal"
    );
}
~~~

You should not silently swap min and max because doing so can hide input errors or alter the user's intent.

### 9.2. Half-Open Time Interval

An easy-to-manage approach:

~~~java
if (filter.createdFromInclusive() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            root.get("createdAt"),
            filter.createdFromInclusive()
        )
    );
}

if (filter.createdToExclusive() != null) {
    predicates.add(
        cb.lessThan(
            root.get("createdAt"),
            filter.createdToExclusive()
        )
    );
}
~~~

The filter:

~~~text
createdAt >= 2026-01-01T00:00:00Z
createdAt <  2026-02-01T00:00:00Z
~~~

selects exactly the instants in January in UTC. The half-open interval `[from, to)` avoids having to construct "23:59:59.999999" and avoids depending on the precision of the timestamp column.

### 9.3. Local Date and Time Zone

If the UI sends `2026-01-01` in the business time zone, the service must convert the local date into the appropriate `Instant` before passing it to Criteria.

Conceptual example:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant from = LocalDate.of(2026, 1, 1)
    .atStartOfDay(businessZone)
    .toInstant();

Instant toExclusive = LocalDate.of(2026, 2, 1)
    .atStartOfDay(businessZone)
    .toInstant();
~~~

Do not directly use a local date as if it always corresponds to 00:00 UTC. Time zone rules must belong to the data/API contract, rather than letting the Criteria repository guess.

## 10. Dynamic LIKE Search and the Wildcard Issue

For example, a user enters a keyword and wants to search in the order number or customer name.

~~~java
String keyword =
    filter.keyword().trim().toLowerCase(Locale.ROOT);

String pattern = "%" + keyword + "%";

Predicate matched = cb.or(
    cb.like(cb.lower(root.get("orderNumber")), pattern),
    cb.like(cb.lower(customerJoin.get("name")), pattern)
);
~~~

This is the basic form. However, `%` and `_` have special meanings in SQL LIKE:

- `%` matches any sequence of characters.
- `_` matches exactly one character.

If the user types `10%` expecting to find a **literal % sign**, the code above will accidentally treat it as a wildcard.

### 10.1. Escape Wildcards If Business Logic Searches for Literal Strings

An escape character can be used:

~~~java
private static String escapeLike(String input) {
    return input
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
~~~

Then:

~~~java
String normalized =
    filter.keyword().trim().toLowerCase(Locale.ROOT);

String pattern = "%" + escapeLike(normalized) + "%";

Predicate matchesOrder = cb.like(
    cb.lower(root.get("orderNumber")),
    pattern,
    '\\'
);
~~~

`CriteriaBuilder.like` has an overload that accepts an escape character. The backslash in the example is an illustrative choice; the database/driver/provider must translate the escaping appropriately. If the provider/dialect has limitations, verify with an integration test using inputs containing `%`, `_`, and `\`.

### 10.2. LIKE and SQL Injection Are Not Entirely the Same Problem

When Criteria uses input values as expression operands:

~~~java
cb.equal(root.get("status"), userStatus)
~~~

the provider has an appropriate parameter binding mechanism, avoiding direct concatenation of input into JPQL syntax. However, **LIKE wildcards** are a semantic issue: users can cause conditions to match more broadly if the application does not escape them.

At the same time, Criteria **does not automatically protect** parts that the application manually concatenates into JPQL/native SQL or when choosing path/sort expressions from client-supplied names without validation.

### 10.3. Performance of Searches Without a Fixed Prefix

The condition:

~~~sql
LOWER(name) LIKE '%abc%'
~~~

can hardly take advantage of typical B-tree indexes. If data volume is large, you may need a search index, full-text search, or DB-specific features. Criteria helps **build expressions**; it does not solve the query execution plan by itself.

## 11. Filtering by a List with IN

Requirement:

> Find orders whose status is either NEW or PAID.

~~~java
List<OrderStatus> statuses =
    List.of(OrderStatus.NEW, OrderStatus.PAID);

Predicate statusFilter =
    root.get("status").in(statuses);

cq.where(statusFilter);
~~~

Equivalent JPQL:

~~~sql
WHERE o.status IN (:statuses)
~~~

### 11.1. The Empty List Case

You should not assume:

~~~java
root.get("status").in(Collections.emptyList())
~~~

will be translated by every provider into valid SQL in the same way. Some DBs do not accept `IN ()`.

Define the semantics explicitly:

- If the list is absent/null, meaning no filter → do not add a Predicate.
- If an empty list means no results → use `cb.disjunction()` or return an empty list as permitted by business logic.
- If an empty list is invalid input → return a validation error.

Example:

~~~java
if (filter.statuses() != null) {
    if (filter.statuses().isEmpty()) {
        predicates.add(cb.disjunction());
    } else {
        predicates.add(
            root.get("status").in(filter.statuses())
        );
    }
}
~~~

This snippet assumes a different DTO that has a `statuses()` collection; the record used throughout the lesson only has a single `status()`. This is an extended example showing how to add a multi-value filter.

### 11.2. Very Large IN Lists Are Not Always Good

If a client sends tens of thousands of IDs, Criteria can generate a SQL statement with too many parameters, exceeding provider/driver/DB limits or producing a poor query plan. You may need to:

- Limit the list size.
- Split into batches according to business logic.
- Use a temporary table or reference table.
- JOIN to a table storing the filter values.
- Use native SQL or a vendor-specific mechanism where appropriate.

Do not treat Criteria's ability to build an IN Predicate as a guarantee that the query will always be efficient.

## 12. When Dynamic JOINs Are Needed

If filtering on an attribute of a related entity, a JOIN can be added only when the filter is present.

Example searching by Customer name:

~~~java
if (filter.keyword() != null
        && !filter.keyword().isBlank()) {

    Join<PurchaseOrder, Customer> customer =
        root.join("customer", JoinType.INNER);

    String pattern =
        "%" + filter.keyword().trim().toLowerCase(Locale.ROOT) + "%";

    predicates.add(
        cb.like(
            cb.lower(customer.get("name")),
            pattern
        )
    );
}
~~~

The JOIN only needs to be created when the condition involves Customer. With a required relationship from Order to Customer, INNER JOIN is usually appropriate.

### 12.1. Choosing INNER vs. LEFT JOIN

- **INNER JOIN:** keeps only Orders that have a matching Customer row.
- **LEFT JOIN:** keeps Orders even when there is no corresponding Customer, if the mapping/conditions allow it.

If Customer is an optional association but the filter only matches customer name, INNER JOIN might be right because you want to exclude Orders without a Customer. If the query needs to **return Orders without a Customer as well** and includes additional OR logic, LEFT JOIN may be necessary.

Example:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.LEFT);
~~~

However, placing the condition:

~~~java
cb.equal(customer.get("name"), "A")
~~~

in WHERE may exclude rows without a Customer due to SQL NULL semantics. Therefore, **LEFT JOIN alone does not guarantee keeping the root row** if WHERE restricts columns on the right side.

### 12.2. Avoid Creating the Same JOIN Too Many Times

If multiple filters need Customer:

~~~java
root.join("customer", JoinType.INNER);
root.join("customer", JoinType.INNER);
~~~

you should not assume the provider automatically merges all identical JOINs optimally. You can manage a reference:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);
~~~

and reuse it across conditions, projections, or sorting.

A large predicate builder might need a **query context** object holding already-created joins, but only add that level of abstraction when it genuinely reduces duplication.

### 12.3. JOIN Is Not FETCH JOIN

~~~java
root.join("customer", JoinType.INNER);
~~~

is a join for filtering/reading related data. It **does not mean** Customer has been eagerly fetched for use on all returned entities.

If fetching is needed:

~~~java
root.fetch("customer", JoinType.INNER);
~~~

but fetch joins have their own constraints, especially with COUNT queries or pagination. Do not automatically turn every filtering join into a fetch join.

## 13. Filtering Across Collections: JOIN and Duplicate Records

Scenario:

> Find orders that have at least one line with Product #17.

A direct approach:

~~~java
Join<PurchaseOrder, OrderLine> line =
    root.join("lines", JoinType.INNER);

predicates.add(
    cb.equal(line.get("product").get("id"), 17L)
);
~~~

Problem: a PurchaseOrder can have multiple OrderLines matching the condition. The SQL JOIN multiplies the Order row by the number of matching lines.

Example:

~~~text
Order 10 has 2 OrderLines both pointing to Product 17

SQL JOIN can return:
  Order 10 + Line 101
  Order 10 + Line 102
~~~

In some contexts, the root entity result may contain duplicates or require distinct handling. If the query is paginated, row multiplication makes unexpected results even more likely.

### 13.1. Use DISTINCT When Actually Joining To-Many

~~~java
cq.select(root).distinct(true);
~~~

This requests deduplicating the root entity in the query result. However, DISTINCT can make SQL/DB processing more expensive, especially when combined with ORDER BY, paging, or multiple collections.

### 13.2. COUNT with a To-Many JOIN

If you use:

~~~java
countQuery.select(cb.count(countRoot));
~~~

after a to-many JOIN, each Order may be counted multiple times.

You need to consider:

~~~java
countQuery.select(cb.countDistinct(countRoot));
~~~

when the query logic is to count **distinct Orders** and there is a multiplying join. However, COUNT DISTINCT has a cost, so sometimes designing the filter with EXISTS instead of JOIN is even more natural.

## 14. Using EXISTS When You Only Need to Know "There Is at Least One Child"

For the filter where a Product appears in an OrderLine, the application only wants to know whether **at least one line matches the condition**, rather than retrieving each line.

An EXISTS subquery fits well:

~~~java
Subquery<Integer> subquery =
    cq.subquery(Integer.class);

Root<OrderLine> line =
    subquery.from(OrderLine.class);

subquery.select(cb.literal(1));

subquery.where(
    cb.equal(line.get("order"), root),
    cb.equal(line.get("product").get("id"), productId)
);

Predicate hasProduct =
    cb.exists(subquery);

predicates.add(hasProduct);
~~~

Conceptual SQL:

~~~sql
SELECT o.*
FROM purchase_order o
WHERE EXISTS (
    SELECT 1
    FROM order_line l
    WHERE l.order_id = o.id
      AND l.product_id = ?
);
~~~

**Logical advantage:** EXISTS does not multiply Order rows in the outer query; each Order appears once in the root selection if there are no other to-many joins.

### 14.1. EXISTS Fits Parent-Dependent Existence Conditions

Use EXISTS when:

- "Has at least one order line with Product X".
- "Has at least one successful payment".
- "Has at least one active subscription".
- "Has at least one line violating a condition".

Use NOT EXISTS when:

- "Has no order lines".
- "Has no successful payment yet".
- "Has no active child records".

~~~java
Predicate noMatchingLine =
    cb.not(cb.exists(subquery));
~~~

### 14.2. EXISTS Differs from JOIN FETCH

EXISTS only checks existence. It does not instruct the provider to load the `lines` collection of each Order. If the UI truly needs the contents of the lines, a fetch plan or separate query is required.

### 14.3. EXISTS Is Not Always Faster Than JOIN

The DB's query optimizer can rewrite both into a semi-join or an equivalent plan. Actual performance depends on indexes, row counts, and data statistics. Choose EXISTS first for **semantics and avoiding root multiplication**, then verify the SQL plan.

## 15. Filtering Empty or Non-Empty Collections

CriteriaBuilder provides operators on collections:

~~~java
Predicate hasNoLines =
    cb.isEmpty(root.get("lines"));
~~~

~~~java
Predicate hasAtLeastOneLine =
    cb.isNotEmpty(root.get("lines"));
~~~

Example:

~~~java
if (Boolean.TRUE.equals(filter.hasLines())) {
    predicates.add(
        cb.isNotEmpty(root.get("lines"))
    );
} else if (Boolean.FALSE.equals(filter.hasLines())) {
    predicates.add(
        cb.isEmpty(root.get("lines"))
    );
}
~~~

Important point:

- `hasLines = null`: do not filter.
- `hasLines = true`: only Orders with at least one Line.
- `hasLines = false`: only Orders with no Lines.

This is a classic example where a nullable boolean represents three states. Do not write:

~~~java
if (filter.hasLines()) {
    ...
}
~~~

because it can throw a `NullPointerException` when the filter is not provided.

### 15.1. isEmpty and EXISTS

Logically, `isNotEmpty(root.get("lines"))` is close to an EXISTS on OrderLine. The provider decides the executed SQL. If specific conditions on each line are needed (e.g., Product ID, minimum quantity), an explicit EXISTS subquery is more flexible.

## 16. Safe Dynamic Sorting

The screen allows sorting by:

- Created date.
- Total amount.
- Order number.

Do not accept arbitrary field names from the client and pass them directly into:

~~~java
root.get(userSuppliedSortField)
~~~

For security and API stability, use a whitelist:

~~~java
public enum OrderSort {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}
~~~

Map the enum to allowed paths:

~~~java
private static Path<?> selectSortPath(
        Root<PurchaseOrder> root,
        OrderSort sort) {

    OrderSort effective =
        sort == null ? OrderSort.CREATED_AT : sort;

    return switch (effective) {
        case CREATED_AT -> root.get("createdAt");
        case TOTAL_AMOUNT -> root.get("totalAmount");
        case ORDER_NUMBER -> root.get("orderNumber");
    };
}
~~~

Then:

~~~java
Path<?> sortPath = selectSortPath(root, filter.sort());

Order primaryOrder = filter.descending()
    ? cb.desc(sortPath)
    : cb.asc(sortPath);

cq.orderBy(
    primaryOrder,
    cb.desc(root.get("id"))
);
~~~

### 16.1. Why Is a Stable Tie-Breaker Needed?

If two orders have the same `createdAt`, only specifying:

~~~sql
ORDER BY created_at DESC
~~~

leaves the order between two rows with identical timestamps undefined. With offset pagination, an Order can reappear or be skipped when data or the query plan changes.

Adding a deterministic key:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

makes the ordering more deterministic when data does not change. However, in systems with concurrent inserts/updates, offset pagination can still shift positions between pages; keyset pagination may be more suitable for large feeds.

### 16.2. Do Not Pass Raw ORDER BY Strings from the Client

A proper query builder does not allow:

~~~java
String orderBy = request.getSortExpression();
// Directly concatenating orderBy into SQL/JPQL.
~~~

The client only selects a predefined enum value. The repository maps the enum to a Criteria path; ascending/descending direction is also a controlled boolean or enum. As a result, the API does not directly expose entity field names or arbitrary SQL expressions.

### 16.3. Sorting by a Relation Requires an Appropriate JOIN

If sorting by `Customer.name` is allowed, the repository may need a to-one JOIN:

~~~java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);

cq.orderBy(
    cb.asc(customer.get("name")),
    cb.asc(root.get("id"))
);
~~~

You should not sort by a to-many collection such as `lines.quantity` by default assuming it creates a single order per Order; you need to define an appropriate aggregate or criterion.

## 17. Pagination with Criteria

After creating `CriteriaQuery`, use the standard `TypedQuery` API:

~~~java
TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);

query.setFirstResult(page * size);
query.setMaxResults(size);

List<PurchaseOrder> orders =
    query.getResultList();
~~~

Here `page` is zero-based and `size` is the number of Orders per page.

### 17.1. Validating Page and Size

Do not accept arbitrary values:

~~~java
if (filter.page() < 0) {
    throw new IllegalArgumentException("Page must be >= 0");
}

if (filter.size() < 1 || filter.size() > 100) {
    throw new IllegalArgumentException(
        "Page size must be in range 1..100"
    );
}
~~~

Capping the page size prevents an ordinary request from loading too many entities into memory. The limit of 100 is only an example; a real product may choose a different number.

### 17.2. Avoiding Overflow When Computing Offset

~~~java
int offset = Math.multiplyExact(
    filter.page(),
    filter.size()
);

query.setFirstResult(offset);
query.setMaxResults(filter.size());
~~~

`Math.multiplyExact` throws an exception if the multiplication exceeds the Integer range. It can be handled as a validation error at the API layer. Never let a negative offset caused by overflow go straight into the Query.

### 17.3. Spring's Pageable Is Not Standard Criteria API

In Spring Data, there are `Pageable` and `Page<T>`. They are convenient, but they do not belong to `jakarta.persistence.criteria`. When writing plain JPA, you must call `setFirstResult`/`setMaxResults` yourself and build a count query when the total count is needed.

## 18. Separate COUNT Query for Paginated Screens

A paginated results screen usually needs both:

- A list of at most 20 Orders.
- The total number of Orders matching the filter to compute the total number of pages.

Data query:

~~~java
CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

dataQuery.select(dataRoot);
// Build predicates, sort, execute with paging.
~~~

Count query:

~~~java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot));
// Build same logical filter, execute without paging.
~~~

**You cannot arbitrarily reuse a `Predicate` created from `dataRoot` in `countQuery`**, because predicates and paths are tied to a specific query tree and root.

### 18.1. Reuse *Predicate-Building Logic*, Not Predicate Instances

One way to organize this:

~~~java
private Predicate buildWhere(
        CriteriaBuilder cb,
        CriteriaQuery<?> cq,
        Root<PurchaseOrder> root,
        OrderSearchFilter filter) {

    List<Predicate> predicates = new ArrayList<>();

    // Create predicates from the passed root and cq.

    return cb.and(predicates.toArray(Predicate[]::new));
}
~~~

When building the data query:

~~~java
dataQuery.where(
    buildWhere(cb, dataQuery, dataRoot, filter)
);
~~~

When building the count query:

~~~java
countQuery.where(
    buildWhere(cb, countQuery, countRoot, filter)
);
~~~

Each call creates **new Criteria objects bound to the corresponding query and root**. This design is easy to reuse and avoids many errors from trying to copy an expression tree.

### 18.2. Count Query Should Not Contain Fetch Joins

If the data query needs:

~~~java
dataRoot.fetch("customer", JoinType.INNER);
~~~

do not blindly do the exact same thing on the count query. COUNT only needs to count Orders; fetching an association into a query returning Long is usually nonsensical, and some providers will throw an error because the fetch owner is not in the selection.

Separate:

- **Shared filter part**.
- **Selection/fetch/sort/paging part for the data query**.
- **`count()` or `countDistinct()` part for the count query**.

This is a very important principle when designing a predicate builder.

### 18.3. Count with a To-Many JOIN

If the filter uses a JOIN to `lines`, you may need:

~~~java
countQuery.select(cb.countDistinct(countRoot));
~~~

to count unique Orders. If the filter uses EXISTS instead of a to-many JOIN, the outer query usually does not multiply rows and can use `cb.count(countRoot)`.

## 19. Complete Repository Example: Reusable Builder

This section combines the techniques into a plain JPA repository.

### 19.1. Result Wrapper

~~~java
package com.example.shop.search;

import java.util.List;

public record SearchPage<T>(
    List<T> items,
    long totalElements,
    int page,
    int size
) {}
~~~

This is an application-layer result DTO, not a JPA interface.

### 19.2. Repository

~~~java
package com.example.shop.search;

import com.example.shop.domain.Customer;
import com.example.shop.domain.OrderLine;
import com.example.shop.domain.PurchaseOrder;

import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Order;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Subquery;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class OrderSearchRepository {

    private final EntityManager em;

    public OrderSearchRepository(EntityManager em) {
        this.em = em;
    }

    public SearchPage<PurchaseOrder> search(
            OrderSearchFilter filter) {

        validate(filter);

        CriteriaBuilder cb = em.getCriteriaBuilder();

        // 1. Data retrieval query.
        CriteriaQuery<PurchaseOrder> dataCq =
            cb.createQuery(PurchaseOrder.class);

        Root<PurchaseOrder> dataRoot =
            dataCq.from(PurchaseOrder.class);

        dataCq.select(dataRoot);
        dataCq.where(
            buildWhere(cb, dataCq, dataRoot, filter)
        );

        Path<?> sortPath =
            selectSortPath(dataRoot, filter.sort());

        Order primaryOrder = filter.descending()
            ? cb.desc(sortPath)
            : cb.asc(sortPath);

        dataCq.orderBy(
            primaryOrder,
            cb.desc(dataRoot.get("id"))
        );

        TypedQuery<PurchaseOrder> dataQuery =
            em.createQuery(dataCq);

        int offset = Math.multiplyExact(
            filter.page(), filter.size()
        );

        dataQuery.setFirstResult(offset);
        dataQuery.setMaxResults(filter.size());

        List<PurchaseOrder> items =
            dataQuery.getResultList();

        // 2. Count query, creating separate Root/Predicate.
        CriteriaQuery<Long> countCq =
            cb.createQuery(Long.class);

        Root<PurchaseOrder> countRoot =
            countCq.from(PurchaseOrder.class);

        countCq.select(cb.count(countRoot));
        countCq.where(
            buildWhere(cb, countCq, countRoot, filter)
        );

        long totalElements =
            em.createQuery(countCq).getSingleResult();

        return new SearchPage<>(
            items,
            totalElements,
            filter.page(),
            filter.size()
        );
    }

    private static Predicate buildWhere(
            CriteriaBuilder cb,
            CriteriaQuery<?> cq,
            Root<PurchaseOrder> root,
            OrderSearchFilter filter) {

        List<Predicate> parts = new ArrayList<>();

        if (filter.status() != null) {
            parts.add(
                cb.equal(root.get("status"), filter.status())
            );
        }

        if (filter.customerId() != null) {
            parts.add(
                cb.equal(
                    root.get("customer").get("id"),
                    filter.customerId()
                )
            );
        }

        if (filter.createdFromInclusive() != null) {
            parts.add(
                cb.greaterThanOrEqualTo(
                    root.get("createdAt"),
                    filter.createdFromInclusive()
                )
            );
        }

        if (filter.createdToExclusive() != null) {
            parts.add(
                cb.lessThan(
                    root.get("createdAt"),
                    filter.createdToExclusive()
                )
            );
        }

        if (filter.minTotal() != null) {
            parts.add(
                cb.greaterThanOrEqualTo(
                    root.get("totalAmount"),
                    filter.minTotal()
                )
            );
        }

        if (filter.maxTotal() != null) {
            parts.add(
                cb.lessThanOrEqualTo(
                    root.get("totalAmount"),
                    filter.maxTotal()
                )
            );
        }

        if (filter.keyword() != null
                && !filter.keyword().isBlank()) {

            Join<PurchaseOrder, Customer> customer =
                root.join("customer", JoinType.INNER);

            String normalized = filter.keyword()
                .trim()
                .toLowerCase(Locale.ROOT);

            String pattern =
                "%" + escapeLike(normalized) + "%";

            Path<String> orderNumber =
                root.get("orderNumber");

            Path<String> customerName =
                customer.get("name");

            Predicate matchesOrderNumber = cb.like(
                cb.lower(orderNumber),
                pattern,
                '\\'
            );

            Predicate matchesCustomerName = cb.like(
                cb.lower(customerName),
                pattern,
                '\\'
            );

            parts.add(
                cb.or(
                    matchesOrderNumber,
                    matchesCustomerName
                )
            );
        }

        if (filter.productId() != null) {
            Subquery<Integer> sq =
                cq.subquery(Integer.class);

            Root<OrderLine> line =
                sq.from(OrderLine.class);

            sq.select(cb.literal(1));
            sq.where(
                cb.equal(line.get("order"), root),
                cb.equal(
                    line.get("product").get("id"),
                    filter.productId()
                )
            );

            parts.add(cb.exists(sq));
        }

        if (Boolean.TRUE.equals(filter.hasLines())) {
            parts.add(
                cb.isNotEmpty(root.get("lines"))
            );
        } else if (Boolean.FALSE.equals(filter.hasLines())) {
            parts.add(
                cb.isEmpty(root.get("lines"))
            );
        }

        return cb.and(parts.toArray(Predicate[]::new));
    }

    private static Path<?> selectSortPath(
            Root<PurchaseOrder> root,
            OrderSort sort) {

        OrderSort effective = sort == null
            ? OrderSort.CREATED_AT
            : sort;

        return switch (effective) {
            case CREATED_AT -> root.get("createdAt");
            case TOTAL_AMOUNT -> root.get("totalAmount");
            case ORDER_NUMBER -> root.get("orderNumber");
        };
    }

    private static String escapeLike(String value) {
        return value
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_");
    }

    private static void validate(OrderSearchFilter filter) {
        if (filter == null) {
            throw new IllegalArgumentException(
                "Search filter is required"
            );
        }

        if (filter.page() < 0) {
            throw new IllegalArgumentException(
                "page must be non-negative"
            );
        }

        if (filter.size() < 1 || filter.size() > 100) {
            throw new IllegalArgumentException(
                "size must be between 1 and 100"
            );
        }

        if (filter.minTotal() != null
                && filter.maxTotal() != null
                && filter.minTotal().compareTo(
                    filter.maxTotal()
                ) > 0) {
            throw new IllegalArgumentException(
                "minTotal is greater than maxTotal"
            );
        }

        if (filter.createdFromInclusive() != null
                && filter.createdToExclusive() != null
                && !filter.createdFromInclusive().isBefore(
                    filter.createdToExclusive()
                )) {
            throw new IllegalArgumentException(
                "createdFrom must precede createdTo"
            );
        }

        // Check offset overflow before querying.
        Math.multiplyExact(filter.page(), filter.size());
    }
}
~~~

### 19.3. Rationale Behind the Design

The repository has three clearly separated parts:

**Part 1 — Data query:** creates `CriteriaQuery<PurchaseOrder>`, applies filters, sorting, and pagination.

**Part 2 — Count query:** creates a new `CriteriaQuery<Long>`, applies the same filter logic, without fetching and without paginating.

**Part 3 — Predicate builder:** accepts `CriteriaBuilder`, the query, and the current root, then builds all `Predicate`s corresponding to the present filters.

This separation helps:

- Avoid duplicating large condition blocks between data and count queries.
- Avoid reusing Predicates from a different root.
- Add new conditions in a single shared place.
- Avoid writing separate JPQL queries for every combination.
- Limit duplicate roots via EXISTS when filtering by OrderLine.
- Ensure sorting only uses whitelisted fields.
- Ensure the query has deterministic ordering using ID as a tie-breaker.

### 19.4. Limitations of the Example

This is an illustrative repository demonstrating how to build queries. A production system also needs:

- Data authorization by tenant/customer.
- Limiting the total number of records when the user provides no filters.
- Transaction configuration and EntityManager lifecycle management.
- DTO projection instead of returning entities at the API boundary.
- Indexes for frequently used conditions.
- Full-text search mechanisms if keywords are complex.
- Testing of filter combinations and query plans.
- A consistent pagination policy when data changes concurrently.

Do not treat a syntactically valid query builder as the entirety of what is required to implement a safe search endpoint.

## 20. Every Condition Needs Clear Semantics

When adding a new filter, first write out the business statement.

Example:

> "Filter orders that have Product X, and take only orders that have not been cancelled."

Condition:

~~~text
EXISTS line with product X
AND status <> CANCELLED
~~~

Some might write:

~~~java
if (productId != null) {
    // Add JOIN OrderLine.
}

if (includeCancelled == false) {
    // Add status != CANCELLED.
}
~~~

But you need to ask:

- If Product X does not exist, should it return empty or an error?
- Should cancelled or soft-deleted OrderLines be included?
- If an Order is CANCELLED while its Lines still remain, is it excluded?
- If an Order has multiple Lines with Product X, are duplicates returned?
- If Product X is not entered, should lines still be joined?
- If the client does not send `includeCancelled`, what is the default?

Criteria makes **assembling expressions** easier, but it does not define these rules on its own.

### 20.1. Security Predicates Must Not Be Optional

A multi-tenant endpoint usually must include:

~~~java
parts.add(
    cb.equal(root.get("tenantId"), currentTenantId)
);
~~~

even when the request does not send a tenantId. This is a mandatory predicate obtained from server identity/authorization, not an optional filter that the client can omit.

Do not design it as:

~~~java
if (filter.tenantId() != null) {
    // Only check tenant when the client sends it!
}
~~~

That can leak data from another tenant when the request omits the filter.

You must distinguish:

- **Data protection predicates:** always present, derived from server-side authorization.
- **Optional business predicates:** added according to validated input.
- **Optimization predicates:** assist the query plan without altering the scope of permitted data.

## 21. Criteria API and Type Safety: Useful, Not Absolute

Some people say:

> "Criteria is completely type-safe because it is a Java API."

This is only true when types are used properly and string field names are avoided.

Example:

~~~java
root.get("createdAt");
~~~

still contains a String. If you rename `createdAt` to `createdOn` without updating the String, the Java compiler may not detect it.

### 21.1. Static Metamodel

JPA supports a metamodel for accessing attributes via compile-time generated members.

Entity example:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private Instant createdAt;

    private BigDecimal totalAmount;
}
~~~

The generated metamodel can conceptually look like:

~~~java
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {
    public static volatile SingularAttribute<
        PurchaseOrder, Long
    > id;

    public static volatile SingularAttribute<
        PurchaseOrder, Instant
    > createdAt;

    public static volatile SingularAttribute<
        PurchaseOrder, BigDecimal
    > totalAmount;
}
~~~

Criteria code:

~~~java
Path<Instant> created =
    root.get(PurchaseOrder_.createdAt);

Predicate laterThan =
    cb.greaterThanOrEqualTo(created, from);
~~~

If an annotation processor is configured properly to generate the metamodel, renaming a property can trigger compile errors in code referencing the old name.

### 21.2. Trade-off: The Build Requires Processor Configuration

Depending on the stack/provider, the project may need an annotation processor such as Hibernate JPAModelGen or an equivalent tool to generate metamodel classes.

Do not write metamodels manually when a suitable generator is available; ensure that:

- The processor uses the appropriate Jakarta namespace.
- Generated sources are included in compilation.
- The IDE recognizes the generated source roots properly.
- The CI build runs the generator consistently.
- Old `javax.persistence` metamodels are not mixed with new `jakarta.persistence` entities.

### 21.3. Metamodel Does Not Fix All Logic Bugs

Even when the path compiles:

~~~java
cb.greaterThanOrEqualTo(root.get(
    PurchaseOrder_.totalAmount
), new BigDecimal("1000"))
~~~

the application can still be wrong because of:

- Using `>=` when business logic requires `>`.
- Misplacing OR outside AND.
- Using INNER JOIN and losing optional rows.
- Counting duplicates during a to-many JOIN.
- Missing the tenant predicate.
- Using the wrong time zone.

Type safety helps reduce one class of bugs, but it does not replace semantic testing.

## 22. Reusing Predicates with Specification in Spring Data JPA

If the project uses Spring Data JPA, `Specification<T>` is a popular abstraction built on top of the Criteria API.

Example:

~~~java
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {

    private OrderSpecifications() {}

    public static Specification<PurchaseOrder> hasStatus(
            OrderStatus status) {

        return (root, query, cb) ->
            status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    public static Specification<PurchaseOrder> createdFrom(
            Instant from) {

        return (root, query, cb) ->
            from == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                    root.get("createdAt"), from
                );
    }

    public static Specification<PurchaseOrder> minTotal(
            BigDecimal value) {

        return (root, query, cb) ->
            value == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                    root.get("totalAmount"), value
                );
    }
}
~~~

Repository configuration:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
~~~

Usage:

~~~java
Specification<PurchaseOrder> spec =
    Specification.where(
        OrderSpecifications.hasStatus(filter.status())
    )
    .and(
        OrderSpecifications.createdFrom(
            filter.createdFromInclusive()
        )
    )
    .and(
        OrderSpecifications.minTotal(filter.minTotal())
    );

Page<PurchaseOrder> page =
    repository.findAll(spec, pageable);
~~~

**Version compatibility note:** Some newer Spring Data versions have changed the recommended way to use `Specification.where(...)`; you should use the current initialization/composition API appropriate for your version. The example illustrates the pattern; check against your actual version.

### 22.1. When Specification Is Beneficial

- Multiple modules need reusable filters.
- Search queries are compositions of AND/OR conditions.
- The system already uses Spring Data repositories.
- Integration with framework-managed pageable/sort and count queries is desired.
- Individual specifications have independent tests.

### 22.2. When Specification Can Cause Difficulties

- A specification arbitrarily adds a fetch join into the count query.
- One spec assumes a join already exists while another creates a duplicate join.
- Specs modify `orderBy`, `distinct`, or selection and conflict with each other.
- Permission logic is placed into an optional spec that callers can accidentally omit.
- Filters contain complex subqueries/correlations whose constraints are obscured by the abstraction.

If a query is already very complex, an explicit Criteria builder repository may be easier to understand than a long chain of nested specifications.

### 22.3. Do Not Treat Specification as Standard JPA

`Specification<T>` and `JpaSpecificationExecutor` are **Spring Data JPA** APIs. Standard JPA provides `CriteriaBuilder`, `CriteriaQuery`, `Predicate`, and related types. In applications not using Spring, you can write your own predicate builder interface or use a suitable query DSL library.

## 23. Dynamic Fetch Plans in Criteria: Be Careful with COUNT and Pagination

A detail page might need Customer:

~~~java
root.fetch("customer", JoinType.INNER);
~~~

However, a paginated list page might only need the customer code or name. If you fetch the entire collection:

~~~java
root.fetch("lines", JoinType.LEFT);
~~~

the query can produce many SQL rows for a single Order. With `setFirstResult`/`setMaxResults`, paginating by root entity can become difficult or force the provider to process pagination in memory.

### 23.1. Do Not Use Collection Fetch Directly in a Page Query by Default

Dangerous example:

~~~java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

root.fetch("lines", JoinType.LEFT);

cq.select(root);

TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);

query.setFirstResult(0);
query.setMaxResults(20);
~~~

If an Order has 100 Lines, the SQL JOIN produces 100 rows for a single Order. How the provider handles pagination may not match expectations at the root level.

A generally more stable design:

1. Query a paginated list of Order **IDs**.
2. Execute a second query to load only those Orders on the page along with the required associations.
3. Sort the results according to the determined page order (do not assume IN preserves order).
4. Run a separate COUNT query when needed.

### 23.2. Loading To-One Differs from To-Many

Fetching a to-one association like Customer usually does not multiply the number of root rows because of its 1:1 or N:1 cardinality. Fetching a to-many association like Lines can multiply rows.

This does not mean fetching every to-one is always good; many to-ones can pull in wide joins, increasing payload and latency. Only fetch according to the use case.

### 23.3. Entity Graph Is Another Option

You can use:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);

query.setHint("jakarta.persistence.loadgraph", graph);
~~~

Entity graphs let you specify the fetch plan outside the Criteria structure. However, the provider does not guarantee exactly one SQL statement, and the count query still needs to be designed separately.

## 24. CriteriaQuery Supports Projections When the Full Entity Is Not Needed

A list screen might only need:

- ID.
- Order number.
- Total amount.
- Status.

It is not necessary to load the entire `PurchaseOrder` and its associations.

### 24.1. Using Tuple

~~~java
CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.multiselect(
    root.get("id").alias("id"),
    root.get("orderNumber").alias("orderNumber"),
    root.get("totalAmount").alias("totalAmount")
);

List<Tuple> rows =
    em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    String number =
        row.get("orderNumber", String.class);
    BigDecimal amount =
        row.get("totalAmount", BigDecimal.class);
}
~~~

### 24.2. Constructor Projection

DTO:

~~~java
public record OrderSummary(
    Long id,
    String orderNumber,
    BigDecimal totalAmount
) {}
~~~

Criteria:

~~~java
CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(
    cb.construct(
        OrderSummary.class,
        root.get("id"),
        root.get("orderNumber"),
        root.get("totalAmount")
    )
);

List<OrderSummary> rows =
    em.createQuery(cq).getResultList();
~~~

`cb.construct` requires a constructor with compatible parameter types and count. A Java record provides a matching canonical constructor as in the example.

### 24.3. Projections Do Not Need an Entity Graph

When a query only selects a few scalar/DTO columns, a fetch graph meant for entity loading usually offers no corresponding benefit. Choose **projection** when the read requirement is specific fields; use entity fetch when managed entities need to be processed.

### 24.4. Sorting and Filtering Still Share Criteria

You can reuse filter logic with projection queries if the helper accepts the corresponding root and query. However, do not assume every predicate or join fits every selection; rebuild the expression tree for the target query.

## 25. Criteria with Dynamic GROUP BY and HAVING

Another use case:

> Report total order count per Customer, optionally filtered by status, taking only Customers with at least N orders.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

Path<Long> customerId =
    root.get("customer").get("id");

Expression<Long> orderCount =
    cb.count(root);

cq.multiselect(
    customerId.alias("customerId"),
    orderCount.alias("orderCount")
);

cq.groupBy(customerId);

if (status != null) {
    cq.where(
        cb.equal(root.get("status"), status)
    );
}

if (minimumOrders != null) {
    cq.having(
        cb.greaterThanOrEqualTo(
            orderCount,
            minimumOrders
        )
    );
}
~~~

`WHERE` filters **input rows before grouping**; `HAVING` filters **groups after aggregation**.

### 25.1. Criteria Does Not Make Complex Reports Simple

With grouping, CTEs, window functions, rollups, or many DB-specific calculations, Criteria can become verbose and harder to read than a clearly written SQL or named query.

If a report is fixed, JPQL or specialized native SQL may be better. Choose Criteria when **the condition/aggregation structure is truly dynamic**, not simply because the query is long.

### 25.2. COUNT in GROUP BY Differs from Total Record COUNT

`cb.count(root)` in GROUP BY counts the number of Orders in each Customer group. It is different from the COUNT query used to compute the total number of Orders matching a filter for paginating an Order list. Do not confuse the two purposes in a repository.

## 26. CriteriaUpdate and CriteriaDelete Are Not Variants of Regular SELECT Queries

JPA also provides bulk Criteria operations:

~~~java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.CANCELLED);

update.where(
    cb.equal(root.get("status"), OrderStatus.NEW)
);

int changed =
    em.createQuery(update).executeUpdate();
~~~

And:

~~~java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> root =
    delete.from(PurchaseOrder.class);

delete.where(
    cb.lessThan(root.get("createdAt"), cutoff)
);

int deleted =
    em.createQuery(delete).executeUpdate();
~~~

These are **bulk DML** operations. They differ from iterating over managed entities and calling setters or `remove`:

- They do not automatically update the state of already-managed entities in the persistence context.
- They may bypass typical entity-level lifecycle callbacks and cascades.
- They may not automatically apply optimistic locking like updating a managed entity does.
- They are still subject to DB foreign keys and constraints.
- They require an appropriate transaction.
- After bulk DML, the persistence context can become stale.

Therefore, **you should not reuse a SELECT predicate builder and arbitrarily turn it into a bulk DELETE** without examining data lifecycle semantics.

## 27. Criteria Does Not Solve Every SQL Problem

Criteria API is an object-oriented way of describing queries; it does not create indexes, fix schema mismatches, or guarantee fast queries.

For example, the query:

~~~java
cb.like(
    cb.lower(root.get("orderNumber")),
    "%abc%"
)
~~~

may struggle to use a standard index. The query:

~~~java
root.join("lines")
~~~

can multiply rows and cause COUNT to be wrong. The query:

~~~java
cq.orderBy(cb.desc(root.get("createdAt")))
~~~

without a tie-breaker can be unstable during pagination.

Thus, a practical workflow is:

~~~text
Business requirements
   |
   v
Define filters and semantics
   |
   v
Build Criteria predicates/joins/projections
   |
   v
JPA provider translates to SQL
   |
   v
Inspect SQL, EXPLAIN, and indexes
   |
   v
Integration tests and workload benchmarks
~~~

**Logical correctness comes before performance; performance must be measured against real SQL/DB, not inferred from Java source length.**

## 28. When Should String-Based Dynamic JPQL Be Used Instead of Criteria?

Not every query with a few optional conditions requires Criteria. You can write JPQL with nullable parameter conditions:

~~~java
String jpql = """
    SELECT o
    FROM PurchaseOrder o
    WHERE (:status IS NULL OR o.status = :status)
      AND (:customerId IS NULL
           OR o.customer.id = :customerId)
    """;
~~~

Then bind both `status` and `customerId`. This approach can be very compact when the number of filters is small.

However, there are trade-offs:

- A large OR clause can be harder to optimize in some DBs compared to SQL containing only the active conditions.
- Null parameter types may require careful provider/driver handling.
- As more dynamic JOINs and subqueries are added, the query becomes harder to read.
- Combining multiple optional OR groups easily introduces mistakes.
- Reusing subsets of conditions across multiple queries is harder.

**There is no rule saying "always use Criteria whenever there are optional filters".** With 1–3 simple filters, a fixed JPQL query may be the easiest option to maintain. When combinations proliferate, JOIN/EXISTS vary, and query builders are shared, Criteria becomes more worthwhile.

### 28.1. Is String Concatenation of JPQL with if/else Always Wrong?

No. In some cases, JPQL can be constructed safely when:

- Syntax parts are built from fixed fragments controlled by the server.
- Input values are always bound via `setParameter`.
- Sort fields are whitelisted.
- Filter combinations are tested.
- Complexity remains low.

However, once code accumulates spacing hacks, `WHERE 1=1`, AND/OR stitching, and hard-to-track string fragments, Criteria or a dedicated query DSL can help provide cleaner structure.

### 28.2. Criteria Does Not Automatically Eliminate Injection If You Concatenate SQL Manually

If the repository still takes fragments from the client and inserts them into native SQL, using Criteria elsewhere does not make that query safe. You must separate input data from syntax, bind parameters, and allow only explicitly defined expressions.

## 29. Criteria vs. QueryDSL, jOOQ, Specification: Choosing the Right Abstraction Level

There are several tools for dynamic queries:

| Tool | Key characteristics | Suitable when |
|---|---|---|
| JPQL | Entity-oriented query strings, concise for static queries | Conditions are stable and easy to read |
| JPA Criteria API | Standard JPA API, Java-built expression tree | Filters/joins/condition groups are dynamic |
| Spring Data Specification | Composes predicates via an interface based on Criteria | Spring apps with many reusable filters |
| QueryDSL | Typed/fluent query DSL, requires library integration and code generation | Want more readable and type-safe dynamic queries |
| jOOQ | DSL close to SQL with rich DB features | Rich SQL/reporting queries, dependency is acceptable |
| Native SQL | Direct access to database features | CTEs/window/vendor features, manually tuned queries |

JPA Criteria has the advantage of **being part of the JPA standard**, requiring no extra query DSL library. However, the code is verbose, especially when using string field names. QueryDSL or jOOQ may fit some projects better; weigh dependency cost, licensing, build/codegen, and database coupling.

Do not use every tool simultaneously just because they exist. A team should establish conventions: JPQL for static queries, Criteria/Specification for dynamic search, and native SQL/DSL for queries that genuinely require DB-specific features.

## 30. Designing Reusable Predicate Builders with Clear Boundaries

As code grows, it is tempting to build an "all-powerful query builder" with hundreds of fields and options.

An overly generic builder:

~~~java
QueryBuilder builder = new QueryBuilder();
builder.addRawPath(clientPath);
builder.addRawOperator(clientOperator);
builder.addRawValue(clientValue);
builder.addRawJoin(clientJoin);
~~~

can turn into an arbitrary client-driven query language, making security and performance hard to control.

It is usually better to organize by **use case/domain**:

~~~text
OrderSearchFilter
  |
  +-- OrderPredicateBuilder
  |
  +-- OrderSearchRepository

ProductSearchFilter
  |
  +-- ProductPredicateBuilder
  |
  +-- ProductSearchRepository
~~~

### 30.1. Predicate Builders Should Not Hold State Across Requests

Avoid storing `Root`, `CriteriaQuery`, or `List<Predicate>` in singleton fields reused across requests. Those objects are tied to a specific query tree and are not thread-safe shared state.

Better:

~~~java
private Predicate buildFilter(
        CriteriaBuilder cb,
        CriteriaQuery<?> query,
        Root<PurchaseOrder> root,
        OrderSearchFilter filter) {
    // Create all new Predicates scoped to this invocation.
}
~~~

### 30.2. Do Not Reuse a Root from Another Query

Wrong:

~~~java
Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);

// Wrong to attempt reusing dataRoot for countQuery:
countQuery.where(
    cb.equal(dataRoot.get("status"), status)
);
~~~

Right:

~~~java
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.where(
    cb.equal(countRoot.get("status"), status)
);
~~~

### 30.3. Separate Fetch, Order, and Selection from Filters

A helper can return a Predicate:

~~~java
Predicate where = buildFilter(cb, cq, root, filter);
~~~

However, avoid having the helper silently invoke:

~~~java
root.fetch("lines");
cq.orderBy(...);
cq.select(...);
~~~

if it is also used in COUNT queries or projections. **Filters** are the logic that can be shared; **fetch/selection/order/paging** belong specifically to each query's purpose.

## 31. Testing Dynamic Queries by Group Instead of Every Combination

With 10 filters there can be 1,024 presence/absence combinations. You do not necessarily have to manually test all 1,024 cases, but you must test high-risk groups.

### 31.1. A Fixture That Distinguishes Logic Cases

Example test database:

~~~text
Customer A: "Nguyễn An"
Customer B: "Trần Bình"

Order #101:
  status = PAID
  customer = A
  total = 600000
  createdAt = 2026-01-10
  Line Product X

Order #102:
  status = NEW
  customer = A
  total = 200000
  createdAt = 2026-01-20
  Line Product Y

Order #103:
  status = CANCELLED
  customer = B
  total = 700000
  createdAt = 2026-02-01
  No Lines
~~~

The data should include non-matching cases to catch:

- Misplaced OR parentheses.
- Wrong range boundaries.
- Misinterpreted NULL filters.
- LEFT/INNER JOIN dropping rows.
- Wrong EXISTS results.
- Duplicate counts.
- Wrong sort/tie-breaker.
- Missing tenant protection predicates.

### 31.2. Useful Test Categories

| Test group | Objective |
|---|---|
| No filters | Returns authorized data scope, properly paginated |
| Each individual filter | Verifies semantics of each condition |
| Multiple AND filters | Keeps only the intersection of conditions |
| An OR group | Prevents parenthesis errors |
| Keyword with `%`/`_` | Verifies literal escaping |
| Date from/to | Verifies inclusive/exclusive bounds |
| Product EXISTS | No duplicate Orders when multiple Lines match |
| HasLines true/false/null | Verifies tri-state handling |
| Count + page | Total matches the unique root set |
| Sort tie | Deterministic result when sort values are equal |
| Invalid input | Rejects invalid size, page, min/max |
| Permission/tenant | No unauthorized data leaks |
| Query performance | Inspects SQL/indexes and resource bounds |

### 31.3. Integration Testing Against Real DB/Provider

Criteria is translated to SQL by the JPA provider. If you use H2 for tests while production runs PostgreSQL or MySQL, several behaviors may differ:

- LIKE/collation/case sensitivity.
- Timestamp/precision and time zone.
- NULL ordering.
- Pagination.
- JOIN handling.
- SQL syntax for subqueries/aggregations.
- Execution plans and indexes.

Critical use cases should be tested on the target database or a sufficiently compatible environment.

### 31.4. Testing the Count Query Separately

For example, Order #101 has two Lines both matching Product X. When filtering by product X:

~~~text
Expected result:
  items = [Order #101]
  totalElements = 1
~~~

If the data query uses a to-many JOIN and the count query uses `count(root)` without DISTINCT, total may become 2. This is a common bug causing incorrect pagination UI even when the entity list looks correct.

### 31.5. Avoid Tests That Only Check SQL Count and Ignore Content

A query that runs fast and executes a single SQL statement is not necessarily business-correct. You must assert the entity/DTO set, ordering, total count, and access permissions. Once correctness is established, then measure SQL/latency and optimize.

## 32. Performance: Criteria Is Not Inherently Optimal

For the same requirement, Criteria:

~~~java
cb.equal(root.get("status"), OrderStatus.PAID)
~~~

and JPQL:

~~~java
"WHERE o.status = :status"
~~~

can produce similar SQL. There is no general reason to conclude Criteria is faster just because it is a Java API.

### 32.1. Factors That Usually Determine Performance

- Whether columns have appropriate indexes.
- Record count and filter selectivity.
- Whether a to-many JOIN multiplies rows.
- Whether EXISTS has a good plan.
- Whether the query needs a projection or full entity.
- Whether lazy associations cause N+1 queries.
- Whether deep pagination uses OFFSET.
- Whether ORDER BY has many columns or functions on indexed columns.
- Whether the COUNT query is expensive.
- Whether there is transaction/lock contention.

### 32.2. Dynamic Queries Can Produce Many SQL Shapes

One advantage of dynamic Criteria is adding only needed conditions, avoiding OR clauses with many null parameters. However, changing query shapes can also generate many distinct SQL texts, affecting plan caching.

There is no universally optimal choice for every DB. Test common filters, measure in a production-like environment, and record execution plans for the heaviest combinations.

### 32.3. Limits and Timeouts for Broad Searches

If the user sends no filters:

~~~text
status = null
keyword = null
productId = null
...
~~~

the query may scan the entire table. The repository should still cap the page size. For very large tables, you can require at least one criterion or restrict the search date range if business rules allow.

JPA timeout:

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    3000
);
~~~

can serve as an additional guardrail, though applicability depends on the provider/driver/DB. Do not use timeouts as a substitute for bounded query design and proper indexing.

## 33. Common Mistakes When Using the Criteria API

| Error or symptom | Common cause | Remedy |
|---|---|---|
| First condition disappears | Calling `where` multiple times and overwriting restriction | Collect Predicates, call `where` once |
| Query returns CANCELLED even when filtering PAID | Wrong OR/AND grouping | Build group with `cb.or` then AND with status |
| False filter does not work | Handling only `Boolean.TRUE`, ignoring false | Explicitly distinguish true/false/null |
| Count larger than number of Orders | To-many JOIN multiplies rows | Use EXISTS or `countDistinct` |
| Page returns fewer Orders than size | Collection fetch join + pagination | Page IDs first, fetch later |
| JPQL/SQL reports nonexistent field | `root.get("...")` has wrong Java property name | Use exact field or static metamodel |
| Entering `%` returns too many results | LIKE treats `%` as wildcard | Escape if literal search is required |
| Date filter misses last day | Wrong `<= midnight` usage | Half-open interval `[from,to)` |
| Sorting by arbitrary field throws exception | Client passed unmapped field | Whitelist enum/path |
| Negative offset or overflow | Unvalidated page/size | Validate and use `Math.multiplyExact` |
| Count query fails when fetching | Reusing data query's fetch | Do not fetch in count query |
| Reusing Predicate causes root error | Predicate tied to previous query | Rebuild via helper on new root |
| Test passes on H2 but fails in production | Different dialect/collation/timezone | Integration test on target DB |
| Query slow despite concise Criteria | Poor SQL plan/index/payload | EXPLAIN, projections, indexes |
| Duplicate joins created | Each filter creates its own join | Reuse Join in query context |
| Query returns data from another tenant | Permission predicate treated as optional | Add mandatory security predicate |
| N+1 after fetching list | Query loads Orders while DTO accesses LAZY associations | Projection/fetch plan per use case |
| Bulk CriteriaUpdate leaves stale entities | Bulk DML skips managed state synchronization | Controlled flush/clear/refresh |
| Invalid `IN ()` | Empty filter list | Define semantics and handle before creating IN |
| Page results drift under concurrent inserts | Offset pagination on mutating data | Stable sort, consider keyset/cursor |

Do not jump immediately to rewriting as native SQL when encountering these errors. First distinguish **business semantics bugs, Criteria tree bugs, mapping bugs**, and **SQL plan issues**.

## 34. Practical Exercises

### Exercise 1: Choosing JPQL or Criteria

Requirement: always find a Customer by ID, with no other filters.

**Question:** Is it necessary to use the Criteria API?

**Answer:** No. `em.find(Customer.class, id)` or a clear JPQL/repository method is simpler. Criteria is only useful when there is a real need for dynamic query structure.

### Exercise 2: Three Optional Filters

A screen has `status`, `minTotal`, and `customerId`; all three can be null.

**Question:** How should Criteria be designed?

**Suggested answer:** Create a `List<Predicate>`, add `cb.equal` only for present status/customerId and `cb.greaterThanOrEqualTo` for present minTotal; call `cq.where(predicates.toArray(Predicate[]::new))` once.

### Exercise 3: AND/OR Syntax

Business requires:

~~~text
status = PAID AND (orderNumber LIKE x OR customerName LIKE x)
~~~

**Question:** Why do the two condition groups need parentheses?

**Answer:** If written as `(PAID AND orderNumber LIKE x) OR customerName LIKE x`, an Order that is not PAID can still appear because the Customer matches the keyword. Use `cb.and(statusPredicate, cb.or(numberPredicate, namePredicate))`.

### Exercise 4: Two `where` Calls

~~~java
cq.where(cb.equal(root.get("status"), OrderStatus.PAID));
cq.where(cb.equal(root.get("customer").get("id"), 42L));
~~~

**Question:** Are both conditions preserved?

**Answer:** No. The second call replaces the previous restriction. Predicates must be combined before calling `where`.

### Exercise 5: Filtering Product on Order Lines

Order #10 has three Lines, two of which point to Product #17.

**Question:** Why can a direct JOIN cause duplicate roots? What is the alternative?

**Answer:** JOIN returns multiple SQL rows corresponding to the two Lines; DISTINCT can be used. If only checking existence, an EXISTS subquery has clearer semantics and avoids multiplying roots in the outer query.

### Exercise 6: Count Query

The data query is built on `dataRoot`, and the count query is built on `countRoot`.

**Question:** Should a Predicate object from the data query be passed to the count query?

**Answer:** No. Predicates and paths are tied to the source query tree and root. Reuse the **predicate-building function** and invoke it with the new `countRoot`.

### Exercise 7: HasLines with Boolean

Input `hasLines` can be null, true, or false.

**Question:** Interpret the three states.

**Answer:** Null does not filter; true uses `cb.isNotEmpty(root.get("lines"))`; false uses `cb.isEmpty(root.get("lines"))`.

### Exercise 8: Keyword with a Percent Sign

A user searches for order numbers containing the literal string `OFF%20`.

**Question:** Why can concatenating `"%" + keyword + "%"` be wrong?

**Answer:** The `%` inside the input is treated as a wildcard by SQL LIKE. If business logic requires a literal substring match, escape `%`, `_`, and the escape character according to verified dialect rules.

### Exercise 9: Date Range

You want to find orders placed on 2026-11-15 in the business time zone.

**Question:** How should the predicate be created?

**Answer:** Convert start-of-day on Nov 15 and start-of-day on Nov 16 in the business time zone to `Instant`; use `createdAt >= from` and `createdAt < toExclusive`. Do not use `<= 23:59:59` guessing precision.

### Exercise 10: Dynamic Sorting

Client sends `sortField="customer.passwordHash"`.

**Question:** Should it be passed directly to `root.get(sortField)`?

**Answer:** No. Accept only an enum/whitelist of allowed sortable fields, such as CREATED_AT/TOTAL_AMOUNT/ORDER_NUMBER, and map them to Criteria Paths on the server.

### Exercise 11: Fetching a Collection While Paginating

A query uses `root.fetch("lines")` and `setMaxResults(20)`.

**Question:** Why is this risky?

**Answer:** A to-many JOIN can multiply SQL rows per Order; the provider may have to paginate in memory or fail to return the expected number of roots. Consider querying page IDs first and fetching associations afterward.

### Exercise 12: Static Metamodel

The project frequently renames fields, and Criteria code contains many `root.get("fieldName")` calls.

**Question:** How can compile-time safety be improved?

**Answer:** Configure an annotation processor to generate the JPA static metamodel and use `root.get(PurchaseOrder_.createdAt)`. You still must test AND/OR/JOIN/count semantics.

### Exercise 13: Specification in Spring Data

A service has 15 filters and multiple repositories that need to reuse small predicates.

**Question:** Should Specification be considered?

**Answer:** Yes. `Specification<T>` builds on Criteria and supports composition in Spring Data JPA. Keep security predicates clear, avoid specs adding fetches during count queries, and check your Spring Data version.

### Exercise 14: Is Criteria Faster Than JPQL?

Two queries have the same logic, one using JPQL and one using Criteria.

**Question:** Can we conclude Criteria is faster?

**Answer:** No. The provider can generate identical SQL. Performance depends on the SQL, indexes, data distribution, fetch plan, and DB execution plan; measure in practice.

### Exercise 15: Unfiltered Query on a Large Table

The user selects no filters, and the database has 20 million Orders.

**Question:** Should all entities be returned without limits?

**Answer:** No. Cap the page size, use deterministic sorting, check access permissions, and consider requiring mandatory business filters. Criteria does not replace resource control.

### Exercise 16: Bulk Update and the Persistence Context

CriteriaUpdate changes the status of 1,000 Orders in the DB.

**Question:** Are previously managed entities guaranteed to have their fields updated immediately in memory?

**Answer:** No. Bulk Criteria DML can leave the persistence context stale, just like bulk JPQL. Design flush/clear/refresh and transactions appropriately.

## 35. Decision Workflow in Real Projects

When receiving a user story involving data querying, you can follow this sequence of steps:

### Step 1: List All Filters and Their Semantics

For each field:

- Can it be absent?
- What do null, empty, false, and zero mean?
- Is the condition equality, range, list, LIKE, or EXISTS?
- How are AND/OR grouped?
- Are there mandatory access-control filters?

### Step 2: Determine If the Query Shape Is Truly Dynamic

If all variants only differ in parameter values, JPQL may suffice. If the **number or structure of Predicates/JOINs/Subqueries** changes heavily, Criteria is worth considering.

### Step 3: Decide Whether Results Need Entities or DTOs

If the screen only needs 5 columns, a projection may be better than a full entity. Do not assume search queries must return managed entities.

### Step 4: Separate Filter Logic from Selection/Fetch/Sort

Design a predicate helper usable by both data and count queries with separate roots, leaving selection and pagination to each individual query.

### Step 5: Choose Combination Mechanisms

- Predicate list for simple ANDs.
- `cb.or` for keywords and alternative groups.
- `cb.exists` for child-existence checks.
- To-one join for related filters.
- To-many join with awareness of duplicates.
- `cb.isEmpty`/`isNotEmpty` for empty collections.

### Step 6: Validate and Normalize Inputs

Validate page/size, min/max ranges, keyword length, sort enums, and collection sizes. Convert LocalDate/time zones to Instant explicitly.

### Step 7: Build a Separate COUNT Query If Needed

Do not copy Root/Predicate instances from the data query. Do not fetch associations in the count query. Consider `countDistinct` if there is a to-many join.

### Step 8: Design Fetch Plan and Pagination

Do not fetch large collections alongside OFFSET paging by default. You can page IDs first, use entity graphs/to-one fetches, or use projections.

### Step 9: Verify Actual SQL

Enable controlled logging, inspect generated SQL, execution plans, and indexes. Cross-check query results against business requirements.

### Step 10: Test High-Risk Branches

AND/OR, NULL, boolean false, LIKE wildcards, date boundaries, duplicate joins, permissions, counts, and tie-breakers. Do not test only single filters in isolation.

### Step 11: Evaluate Maintenance Cost

If the Criteria builder is longer than the business logic and has few dynamic parts, JPQL may be more reasonable. If you already use Spring Data and have many composable filters, Specification can reduce code. If you need deep DB-specific SQL, consider a query DSL or native SQL.

### Step 12: Monitor When Requirements Change

When adding a new filter:

1. Write clear semantics.
2. Validate input.
3. Add the Predicate to a shared builder.
4. Check data/count consistency.
5. Update integration tests.
6. Check SQL/indexes and request bounds.

Do not update a query by adding a condition in one place while forgetting the count query or security scope elsewhere.

## 36. Final Principles

~~~text
                       QUERY REQUIREMENT
                                |
                                v
                  Is the query structure fixed?
                          /           \
                        Yes            No
                        |                |
                        v                v
                 JPQL / find()    Dynamic filters/JOINs?
                                        |
                              +---------+---------+
                              |                   |
                              v                   v
                         Few variants        Many combinations
                              |                   |
                              v                   v
                         JPQL may still      Criteria API /
                         be suitable         Specification
                                                  |
                                                  v
                                      Reusable predicate builder
                                                  |
                                   +--------------+-------------+
                                   |                            |
                                   v                            v
                              Data query                    Count query
                                   |                            |
                              Sort, paging               Count right root
                                   |                            |
                                   +-------------+--------------+
                                                 |
                                                 v
                                   Verify SQL + DB + tests
~~~

Remember:

1. **The Criteria API is most useful when the query structure changes at runtime**, not merely to replace JPQL syntax with Java.
2. **Optional filters should add Predicates conditionally when present**, rather than writing every combination with `if/else` or hard-to-control string concatenation.
3. **`where(...)` replaces prior restrictions**; combine Predicates with `and`/`or` and call it deliberately.
4. **Group AND/OR according to business semantics**, especially when a keyword filter searches across multiple fields.
5. **To-many JOINs can multiply rows and cause wrong counts.** If only checking child existence, EXISTS usually expresses this better.
6. **Page counting must create a separate CriteriaQuery and Root**, reusing the *predicate-building logic* rather than sharing Predicate instances.
7. **Sort fields must be whitelisted** and should have a tie-breaker so paginated results are more stable.
8. **Half-open time ranges** are usually easier to control than guessing end-of-day timestamps, but time zones must be converted per business contract.
9. **LIKE needs wildcard escaping if literal substring search is desired**; dynamic queries must also validate size, enums, lists, and access permissions.
10. **Static metamodels improve compile-time type safety**, but do not guarantee all query logic is correct.
11. **Spring Data Specification is an abstraction built on Criteria**, useful when many small predicates need reuse; it is not part of standard JPA.
12. **Do not arbitrarily fetch to-many collections in paginated queries**, and do not carry data query fetch joins into count queries.
13. **Criteria is not inherently faster than JPQL.** Actual SQL, indexes, projections, fetch plans, and workload determine performance.
14. **Do not use Criteria just because a query is long.** For fixed queries, clear JPQL or native SQL can be easier to read and maintain.
15. **Test all critical branches thoroughly**: null/false/zero, AND/OR, EXISTS, duplicates, counts, sorting, time zones, and security predicates.

A successful Criteria API choice is one where the code clearly reflects evolving search rules: each filter has explicit semantics, condition groups are assembled structurally, data and counts stay consistent, and SQL is verified against the real database. **Use Criteria when the dynamism of the query truly justifies the level of abstraction it brings.**
