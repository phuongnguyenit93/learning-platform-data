# CriteriaBuilder, CriteriaQuery, Root, and Predicate

## 1. Why Do We Need the Criteria API When We Already Have HQL?

Suppose an order management application provides a search screen with many optional conditions:

- Show only orders with status `PAID` or `SHIPPED`.
- Allow entering part of the order number.
- Allow filtering by customer and minimum/maximum amount.
- Allow selecting a creation time range.
- Allow sorting by date or total amount.
- Must return paginated data along with the total result count.

If using HQL, a developer might assemble a query string based on the filters:

```java
String hql = "select o from PurchaseOrder o where 1 = 1";
if (status != null) {
    hql += " and o.status = :status";
}
if (minAmount != null) {
    hql += " and o.totalAmount >= :minAmount";
}
```

This approach can work, but as the number of conditions, `AND`/`OR` groups, association joins, and sorts grows, managing syntax, aliases, and parameters becomes hard to maintain. Directly concatenating user-supplied values into the query also introduces injection risks.

**Jakarta Persistence Criteria API** allows describing a query as a **Java expression tree**. Instead of building an HQL string, you construct a structure representing data selection, attribute paths, filter conditions, and result type.

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Predicate paid = cb.equal(order.get("status"), OrderStatus.PAID);
Predicate enough = cb.greaterThanOrEqualTo(
    order.get("totalAmount"),
    new BigDecimal("100000")
);

cq.select(order).where(cb.and(paid, enough));

List<PurchaseOrder> result =
    entityManager.createQuery(cq).getResultList();
```

This short snippet demonstrates the four core components:

| Component | Role | Corresponding Idea in HQL |
|---|---|---|
| `CriteriaBuilder` | Factory for creating queries, expressions, comparisons, functions, conditions | Syntax like `=`, `AND`, `SUM`, `LIKE`... |
| `CriteriaQuery<T>` | Blueprint of the SELECT query and result type `T` | The entire `SELECT ... FROM ... WHERE ...` |
| `Root<X>` | Root entity in the FROM clause, starting point for attribute paths | `from PurchaseOrder o` |
| `Predicate` | Boolean conditional expression that can be composed with others | `o.status = ... and o.totalAmount >= ...` |

This lesson targets Hibernate ORM through the Jakarta Persistence Criteria API. Examples use `jakarta.persistence.*`, appropriate for Jakarta Persistence 3.x/Hibernate ORM 6.x. Projects using Hibernate 5.x or JPA 2.x typically require the `javax.persistence.*` namespace; do not switch namespaces without checking dependencies and versions.

## 2. Running Example Model

To see the Criteria API in a realistic scenario, we use an order management domain:

```text
Customer (1) -------- (N) PurchaseOrder (1) -------- (N) OrderLine
   id                        id                         id
   name                      orderNumber                quantity
   email                     status                     unitPrice
                             totalAmount
                             createdAt
                             customer_id (FK)
```

### 2.1. Status Enum

```java
package com.example.orders;

public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

### 2.2. Customer

```java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

### 2.3. PurchaseOrder

```java
package com.example.orders;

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

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

### 2.4. OrderLine

```java
package com.example.orders;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;
}
```

The following examples assume these entities are mapped and the database contains suitable data. Standalone Java snippets below may require importing `jakarta.persistence.criteria.*`, `jakarta.persistence.*`, and the corresponding `java.util` types.

## 3. CriteriaBuilder: The Expression Factory

First, obtain `CriteriaBuilder` from `EntityManager`:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
```

`CriteriaBuilder` creates Criteria objects such as:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

CriteriaQuery<Tuple> tupleQuery =
    cb.createTupleQuery();
```

It also creates predicates:

```java
Predicate equalStatus = cb.equal(
    order.get("status"),
    OrderStatus.PAID
);

Predicate enoughAmount = cb.ge(
    order.get("totalAmount"),
    new BigDecimal("100000")
);
```

And many other kinds of expressions:

- Comparisons: `equal`, `notEqual`, `greaterThan`, `lessThan`, `between`.
- Boolean: `and`, `or`, `not`, `conjunction`, `disjunction`.
- Null: `isNull`, `isNotNull`.
- String: `like`, `lower`, `upper`, `concat`, `length`.
- Arithmetic: `sum`, `avg`, `prod`, `diff`, `count`.
- Aggregates: `countDistinct`, `min`, `max`.
- Sorting: `asc`, `desc`.
- Projection: `construct`, `array`, `tuple`.
- Parameters: `parameter`.
- Expressions: `coalesce`, `selectCase`, and other helper functions.

**`CriteriaBuilder` does not run SQL itself.** It constructs nodes in the query tree. SQL is only prepared/executed by Hibernate when creating a `TypedQuery` and calling methods such as `getResultList()` or `getSingleResult()`.

## 4. CriteriaQuery<T>: The Blueprint of a SELECT

`CriteriaQuery<T>` carries the result type `T`:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
```

It accepts clauses such as:

- `from(...)` — source entity to query.
- `select(...)` or `multiselect(...)` — data to return.
- `where(...)` — filter conditions.
- `groupBy(...)` and `having(...)` — grouping.
- `orderBy(...)` — sorting.
- `distinct(true)` — deduplication per query semantics.
- `subquery(...)` — creating a subquery.

Example:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = query.from(PurchaseOrder.class);

query.select(root);
query.where(cb.equal(root.get("status"), OrderStatus.PAID));
query.orderBy(cb.desc(root.get("createdAt")));

TypedQuery<PurchaseOrder> typedQuery =
    entityManager.createQuery(query);

List<PurchaseOrder> orders = typedQuery.getResultList();
```

Equivalent in HQL meaning:

```hql
select o
from PurchaseOrder o
where o.status = :status
order by o.createdAt desc
```

`CriteriaQuery` describes a SELECT statement; it is **distinct from** `TypedQuery`:

| Type | Responsibility |
|---|---|
| `CriteriaQuery<T>` | Builds query structure |
| `TypedQuery<T>` | Sets parameters, pagination, timeout, and executes the query |
| `CriteriaUpdate<T>` | Describes bulk UPDATE, not SELECT |
| `CriteriaDelete<T>` | Describes bulk DELETE, not SELECT |

Do not confuse creating a `CriteriaQuery` with sending SQL. Before `entityManager.createQuery(...)` and execution, it remains an abstract query description.

## 5. Root<X>: Starting Point for Attribute Paths

Creating a root:

```java
Root<PurchaseOrder> order =
    query.from(PurchaseOrder.class);
```

The root corresponds to alias `o` in:

```hql
from PurchaseOrder o
```

From the root, you navigate to attributes:

```java
Path<Long> idPath = order.get("id");
Path<OrderStatus> statusPath = order.get("status");
Path<BigDecimal> amountPath = order.get("totalAmount");
```

With string-based `get("fieldName")`, the Java compiler cannot guarantee the field name is correct. If `totalAmount` is renamed to `grandTotal`, old strings may only fail when the query is built/compiled by the provider at runtime.

### Root Is Not a Loaded Entity Object

`Root<PurchaseOrder>` **is not** a `PurchaseOrder` instance holding actual data. It is an expression representing the rows to be selected:

```text
Root<PurchaseOrder>
  |
  +-- get("id")          -> Path<Long>
  +-- get("status")      -> Path<OrderStatus>
  +-- get("totalAmount") -> Path<BigDecimal>
  +-- get("customer")    -> Path<Customer>/joinable association
```

Do not call `order.get("status")` expecting to receive `OrderStatus.PAID`. The result is just a `Path`, used to assemble predicates and selections.

### Multiple Roots Are Allowed

The Criteria API allows:

```java
Root<PurchaseOrder> order = query.from(PurchaseOrder.class);
Root<Customer> customer = query.from(Customer.class);
```

However, multiple independent roots can produce a **Cartesian product** before joining predicates are applied. If an association like `PurchaseOrder.customer` already exists, you should usually use `join` instead of creating an independent root.

## 6. Predicate: A Composable Condition

`Predicate` belongs to `jakarta.persistence.criteria.Predicate`, not `java.util.function.Predicate` from Java Streams.

Example:

```java
Predicate isPaid = cb.equal(
    order.get("status"),
    OrderStatus.PAID
);

Predicate bigOrder = cb.greaterThan(
    order.get("totalAmount"),
    new BigDecimal("500000")
);

Predicate condition = cb.and(isPaid, bigOrder);
```

Logical meaning:

\[
(\text{status}=\text{PAID}) \land
(\text{totalAmount}>500000)
\]

Equivalent HQL:

```hql
where o.status = :status
  and o.totalAmount > :minimum
```

A `Predicate` is an object representing a boolean expression in the Criteria tree. Operations like `cb.and(...)`, `cb.or(...)`, and `cb.not(...)` create additional expressions in the tree; they do not execute SQL immediately.

### Foundational Methods

| API | Example | Meaning |
|---|---|---|
| `cb.equal(a, b)` | `cb.equal(order.get("status"), PAID)` | Equal |
| `cb.notEqual(a, b)` | `cb.notEqual(order.get("status"), CANCELLED)` | Not equal |
| `cb.greaterThan(a, b)` | Compares `Instant` or `Comparable` numbers | Greater than |
| `cb.greaterThanOrEqualTo(a, b)` | `createdAt >= from` | Greater than or equal |
| `cb.lessThan(a, b)` | `createdAt < until` | Less than |
| `cb.between(a, low, high)` | Closed interval on both ends | From low to high, inclusive |
| `cb.isNull(a)` | `customer == NULL` in SQL | Is NULL |
| `cb.isNotNull(a)` | Not NULL | Has a value |
| `cb.like(a, pattern)` | `%ABC%` | Pattern match |
| `a.in(values)` | `status IN (...)` | In set |
| `cb.and(p1, p2)` | `p1 AND p2` | All true |
| `cb.or(p1, p2)` | `p1 OR p2` | At least one true |
| `cb.not(p)` | `NOT p` | Negation |

## 7. AND, OR, and Logical Parentheses: A Common Source of Bugs

Suppose the requirement is:

> Orders with status PAID **or** SHIPPED, **and** total amount of 500,000 or more.

The required expression is:

\[
(\text{PAID} \lor \text{SHIPPED}) \land
(\text{amount} \ge 500000)
\]

Criteria:

```java
Predicate allowedStatuses = cb.or(
    cb.equal(order.get("status"), OrderStatus.PAID),
    cb.equal(order.get("status"), OrderStatus.SHIPPED)
);

Predicate amountThreshold = cb.ge(
    order.get("totalAmount"),
    new BigDecimal("500000")
);

query.where(cb.and(allowedStatuses, amountThreshold));
```

If written as:

```java
query.where(cb.or(
    cb.equal(order.get("status"), OrderStatus.PAID),
    cb.and(
        cb.equal(order.get("status"), OrderStatus.SHIPPED),
        amountThreshold
    )
));
```

the logic becomes:

\[
\text{PAID} \lor
(\text{SHIPPED} \land \text{amount}\ge500000)
\]

This allows **all** PAID orders, even those under 500,000, to slip through. Criteria does not infer business intent; the `and/or` tree structure determines the parentheses.

### Clear Writing Style

Create predicate groups with names reflecting business meaning:

```java
Predicate matchingStatus = cb.or(paid, shipped);
Predicate matchingAmount = cb.ge(amount, minimum);
Predicate finalFilter = cb.and(matchingStatus, matchingAmount);
```

Clear variable names are much easier to maintain than one overly long nested `cb.and(cb.or(...), ...)` expression.

## 8. Two Special Predicates: conjunction and disjunction

CriteriaBuilder provides:

```java
Predicate alwaysTrue = cb.conjunction();
Predicate alwaysFalse = cb.disjunction();
```

By API semantics:

- `cb.conjunction()` is an unconditional predicate evaluating to **TRUE**.
- `cb.disjunction()` is an unconditional predicate evaluating to **FALSE**.
- `cb.and()` with **0 predicates** evaluates to TRUE.
- `cb.or()` with **0 predicates** evaluates to FALSE.

This is useful when building dynamic filters:

```java
List<Predicate> predicates = new ArrayList<>();

if (status != null) {
    predicates.add(cb.equal(
        order.get("status"), status
    ));
}

Predicate combined =
    cb.and(predicates.toArray(Predicate[]::new));

query.where(combined);
```

If there are no filters, `combined` has TRUE semantics, meaning no extra rows are excluded.

### Do Not Confuse an Empty AND with an Empty OR

Suppose the user selects a list of statuses, and the list is empty:

- If **empty means skip the status filter**, add no predicate.
- If **empty means no status is valid**, add `cb.disjunction()` to return an empty result.

This is a **business decision**, not a syntax error. You must define the meaning of an empty set before constructing Criteria.

## 9. where() Replaces Previous Conditions: Do Not Call Consecutively to Accumulate

A common mistake:

```java
query.where(cb.equal(order.get("status"), OrderStatus.PAID));
query.where(cb.ge(order.get("totalAmount"), minimum));
```

In the Criteria API, a subsequent `where(...)` call **replaces the previous restriction set**, rather than automatically appending with AND. The result may only retain the amount filter.

Accumulate predicates first:

```java
List<Predicate> conditions = new ArrayList<>();

conditions.add(
    cb.equal(order.get("status"), OrderStatus.PAID)
);
conditions.add(
    cb.ge(order.get("totalAmount"), minimum)
);

query.where(cb.and(conditions.toArray(Predicate[]::new)));
```

Or combine them in one call:

```java
query.where(
    cb.equal(order.get("status"), OrderStatus.PAID),
    cb.ge(order.get("totalAmount"), minimum)
);
```

The `where(Predicate...)` overload combines multiple predicates using AND. Calling `where` with an empty array can clear existing restrictions; therefore, a query-building pipeline should construct **all** conditions first and apply them once.

## 10. Dynamic Filters: Example from User Requirements

Design a search command:

```java
public record OrderSearch(
    String orderNumberContains,
    OrderStatus status,
    Long customerId,
    BigDecimal minAmount,
    BigDecimal maxAmount,
    Instant createdFromInclusive,
    Instant createdUntilExclusive
) {}
```

Business rules:

- `null` in a field means **do not apply this filter**.
- Empty or whitespace-only strings are treated as not entered.
- `minAmount > maxAmount` is invalid input and should be rejected before running the query.
- `createdFromInclusive >= createdUntilExclusive` is an invalid range if a positive-duration window is required.

### 10.1. Simple Implementation

```java
public List<PurchaseOrder> search(
        EntityManager em,
        OrderSearch search) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<PurchaseOrder> cq =
        cb.createQuery(PurchaseOrder.class);
    Root<PurchaseOrder> order =
        cq.from(PurchaseOrder.class);

    List<Predicate> predicates = new ArrayList<>();

    if (search.status() != null) {
        predicates.add(cb.equal(
            order.get("status"),
            search.status()
        ));
    }

    if (search.customerId() != null) {
        predicates.add(cb.equal(
            order.get("customer").get("id"),
            search.customerId()
        ));
    }

    if (search.minAmount() != null) {
        predicates.add(cb.ge(
            order.get("totalAmount"),
            search.minAmount()
        ));
    }

    if (search.maxAmount() != null) {
        predicates.add(cb.le(
            order.get("totalAmount"),
            search.maxAmount()
        ));
    }

    if (search.createdFromInclusive() != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            order.get("createdAt"),
            search.createdFromInclusive()
        ));
    }

    if (search.createdUntilExclusive() != null) {
        predicates.add(cb.lessThan(
            order.get("createdAt"),
            search.createdUntilExclusive()
        ));
    }

    cq.select(order).where(
        cb.and(predicates.toArray(Predicate[]::new))
    );
    cq.orderBy(
        cb.desc(order.get("createdAt")),
        cb.desc(order.get("id"))
    );

    return em.createQuery(cq).getResultList();
}
```

This is the core template:

1. Create `CriteriaBuilder`, `CriteriaQuery`, and `Root`.
2. Create a `List<Predicate>`.
3. Add only conditions that are supplied and valid.
4. Combine once with `cb.and(...)`.
5. Select data, order, and execute.

### 10.2. LIKE String Filter

Adding order number search:

```java
String fragment = search.orderNumberContains();

if (fragment != null && !fragment.isBlank()) {
    String term = fragment.strip().toLowerCase(Locale.ROOT);

    predicates.add(cb.like(
        cb.lower(order.get("orderNumber")),
        "%" + term + "%"
    ));
}
```

This is **pattern matching**. If the input contains `%` or `_`, the database may treat them as wildcards rather than literal characters.

If **literal substring matching** is required, escape wildcards according to the dialect or use the `cb.like(expression, pattern, escapeChar)` overload and build an appropriately escaped pattern. For example, SQL LIKE commonly uses `\` as an escape character, though capabilities and interpretation depend on the database/collation. Never concatenate input into SQL yourself; input must still be bound or represented as a value in Criteria.

### 10.3. Case-Insensitive Search Is Not Equivalent to Unicode Normalization

`cb.lower(...)` is a common approach, but case behavior depends on DB collation and the LOWER function. For multilingual data, diacritics, normalization, and locales may require dedicated search strategies (collation, normalized columns, full-text search).

If the filter is used frequently on large tables, applying `LOWER(column)` may require a functional index or a DB-supported search solution; do not judge performance solely by the number of Java lines.

## 11. Time Ranges: BETWEEN or Half-Open?

`between` includes both endpoints in SQL:

```java
Predicate inRange = cb.between(
    order.get("createdAt"),
    from,
    until
);
```

Conceptually equivalent to:

```sql
created_at BETWEEN :from AND :until
```

For timestamps, many APIs use a **half-open** interval:

\[
\text{from} \le \text{createdAt} < \text{until}
\]

Criteria:

```java
Predicate timeWindow = cb.and(
    cb.greaterThanOrEqualTo(
        order.get("createdAt"), from
    ),
    cb.lessThan(
        order.get("createdAt"), until
    )
);
```

Half-open intervals prevent an exact boundary timestamp from appearing in **two** consecutive reporting windows when the end of the previous window equals the start of the next.

If filters come from dates in the user's timezone, convert date boundaries into `Instant` in the proper timezone before binding rather than arbitrarily comparing date strings to timestamps.

## 12. Comparing Against NULL Must Use isNull()/isNotNull()

SQL does not treat `column = NULL` as a normal boolean comparison. Use:

```java
Predicate noCustomer = cb.isNull(
    order.get("customer")
);

Predicate hasCustomer = cb.isNotNull(
    order.get("customer")
);
```

Do not rely on:

```java
cb.equal(order.get("customer"), null);
```

assuming every provider/dialect will always translate it identically to `IS NULL`. SQL NULL semantics should be stated explicitly with `isNull` and `isNotNull`.

### NULL and NOT in SQL

Especially with nullable columns:

```java
cb.not(cb.equal(order.get("status"), OrderStatus.PAID))
```

does not mean rows with `status = NULL` automatically satisfy the condition. SQL uses **three-valued logic**: TRUE, FALSE, and UNKNOWN. A WHERE clause only keeps rows when the expression evaluates to TRUE.

If you want to include NULL values:

```java
Predicate notPaidOrNull = cb.or(
    cb.notEqual(order.get("status"), OrderStatus.PAID),
    cb.isNull(order.get("status"))
);
```

In our example model `status` is non-nullable, but this principle is crucial for other optional fields.

## 13. IN and Dynamic Value Sets

Suppose the API receives a list of statuses:

```java
Set<OrderStatus> statuses =
    Set.of(OrderStatus.PAID, OrderStatus.SHIPPED);
```

You can write:

```java
Predicate statusIn = order.get("status").in(statuses);
```

Meaning:

```sql
status IN (?, ?)
```

Or using CriteriaBuilder:

```java
CriteriaBuilder.In<OrderStatus> in = cb.in(
    order.<OrderStatus>get("status")
);

for (OrderStatus status : statuses) {
    in.value(status);
}

Predicate statusIn = in;
```

### When the List Is Empty

Do not blindly generate `IN ()` SQL, as validity and semantics of an empty set differ across databases/providers.

Define clearly:

- Empty = **do not filter status**: skip the predicate.
- Empty = **no valid status**: use `cb.disjunction()`, equivalent to FALSE.
- Empty input is invalid: reject at the validation layer.

Do not use `IN` on huge lists without measuring impact. Databases can limit the number of bind parameters; batching, temporary tables, or joining against an ID list may be more suitable.

## 14. Stronger Type Safety with the Static Metamodel

When using string attribute names:

```java
order.get("totalAmount");
```

the Java compiler cannot catch typos:

```java
order.get("totlaAmount");
```

The Jakarta Persistence Static Metamodel lets you reference generated attributes:

```java
order.get(PurchaseOrder_.totalAmount);
order.get(PurchaseOrder_.status);
order.get(PurchaseOrder_.createdAt);
```

A metamodel class may take this form:

```java
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {
    public static volatile SingularAttribute<
        PurchaseOrder, BigDecimal> totalAmount;

    public static volatile SingularAttribute<
        PurchaseOrder, OrderStatus> status;

    public static volatile SingularAttribute<
        PurchaseOrder, Instant> createdAt;
}
```

This illustrates the structure, **not a class to write manually**. In practice, an annotation processor (such as Hibernate JPA Metamodel Generator for the corresponding version) generates metamodel classes from entity sources.

Advantages:

- The compiler detects attribute names that no longer exist.
- IDEs provide better autocompletion and refactoring.
- Path types are usually clearer than `get("field")`.

Trade-offs:

- Annotation processing/build must be configured properly.
- Adds generated sources depending on the framework version.
- Not every dynamic query style requires the static metamodel; some projects choose other DSLs.

This lesson continues using string names in many examples for readability, but for large projects with many Criteria queries, the typed metamodel is well worth considering.

## 15. ParameterExpression: Declaring Parameters Instead of Embedding Values

The Criteria API allows creating parameters:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");

cq.select(order).where(
    cb.equal(order.get("status"), statusParam)
);

TypedQuery<PurchaseOrder> query = em.createQuery(cq);
query.setParameter("status", OrderStatus.PAID);

List<PurchaseOrder> result = query.getResultList();
```

Or:

```java
query.setParameter(statusParam, OrderStatus.PAID);
```

`ParameterExpression` makes sense when separating **query shape** from **input values**. The provider determines how bind parameters are created for other values used in Criteria.

### Do Not Pass Untrusted Data as Field Names

Even though the Criteria API avoids concatenating SQL from **values**, it can still be misused:

```java
order.get(userSuppliedPropertyName);
```

Do not let users arbitrarily choose internal paths/attributes. If API sorting/filtering needs field names, use an **allow-list** and map public fields to queryable entity attributes.

## 16. Joining from Root: Navigating Associations Intentionally

Suppose you want orders belonging to customers whose name contains "Nguyen".

You can create a join:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

Predicate customerName = cb.like(
    cb.lower(customer.get("name")),
    "%nguyen%"
);

cq.select(order).where(customerName);
```

Equivalent HQL:

```hql
select o
from PurchaseOrder o
join o.customer c
where lower(c.name) like :customerName
```

### How Do JoinType.INNER and LEFT Differ?

| Join type | Meaning |
|---|---|
| `INNER` | Keeps only roots with a matching association |
| `LEFT` | Can retain roots without a matching association; right-side join attributes are NULL |
| `RIGHT` | Described in the Criteria API, though support can vary across providers/dialects |

In the example model, customer is required. For optional associations, `INNER JOIN` can accidentally drop roots; choose the join type according to business requirements.

### Both Root and Join Provide Paths

`root.get("status")` navigates from the Order entity.

`customer.get("name")` navigates from the joined Customer.

Avoid creating multiple identical Joins unnecessarily across predicate helpers, as SQL may gain extra joins or alter cardinality. You can pass the same `Join` or manage joins by name/path when building complex queries.

## 17. INNER JOIN and LEFT JOIN: The WHERE Row-Loss Trap

Suppose Order has an optional voucher:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Voucher voucher;
```

The application wants **all** orders, along with voucher information if present:

```java
Join<PurchaseOrder, Voucher> voucher =
    order.join("voucher", JoinType.LEFT);
```

If you add:

```java
Predicate activeVoucher = cb.isTrue(
    voucher.get("active")
);
cq.where(activeVoucher);
```

then Orders without a Voucher have `voucher.active` as NULL and will **not** pass WHERE. In effect, the query behaves like an inner join for that condition.

If you need to retain orders without a voucher, express the logic:

```java
Predicate noVoucher = cb.isNull(
    voucher.get("id")
);

Predicate allowed = cb.or(
    noVoucher,
    cb.isTrue(voucher.get("active"))
);
```

Or put the predicate in `Join#on(...)` when the goal is only to restrict joined rows, not filter roots:

```java
voucher.on(cb.isTrue(voucher.get("active")));
```

Placing a predicate in `ON` vs. `WHERE` has different semantics for a LEFT JOIN. Do not use a generic builder helper and arbitrarily move conditions between the two positions.

## 18. To-Many Joins and Duplicate Results

Find Orders that have at least one OrderLine with SKU "SKU-A":

```java
Join<PurchaseOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

cq.select(order).where(
    cb.equal(line.get("sku"), "SKU-A")
);
```

If an order has **two** lines with SKU-A, the SQL join can return two rows for the same order. Depending on selection/provider, query results may repeat entity references or Hibernate may deduplicate in certain cases; do not rely on implicit deduplication without expressing the need explicitly.

You can use:

```java
cq.select(order).distinct(true);
```

to request DISTINCT results per Criteria semantics.

### Do Not Just Enable Distinct and Forget the Query Plan

`DISTINCT` can cause the database to sort/hash many rows, or Hibernate to process results in a way that depends on version and query shape. If you only need to confirm an order **has at least one matching line**, an `EXISTS` subquery can be more appropriate because it does not multiply root rows:

```hql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o and l.sku = :sku
)
```

Next, we will build the same semantics with a Criteria subquery.

## 19. EXISTS Subquery with the Criteria API

Example finding Orders with at least one line matching the target SKU:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<OrderLine> line = sq.from(OrderLine.class);

sq.select(cb.literal(1L));
sq.where(
    cb.equal(line.get("order"), order),
    cb.equal(line.get("sku"), "SKU-A")
);

cq.select(order).where(cb.exists(sq));

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

`order` is referenced from the outer query inside the subquery's predicate, logically creating a **correlated condition**.

If you need to express correlation via explicit API, `Subquery#correlate(...)` has overloads for roots/joins. You can use it when the subquery needs paths from an outer query root/join and you want to express correlation explicitly.

### Why Is EXISTS Better Than JOIN Here?

We only need to know **whether** at least one matching line exists, without returning individual line rows. `EXISTS` expresses that intent and avoids multiplying Order rows in the result shape. The database optimizer still determines the effective SQL plan; measure on real data.

## 20. Dynamic ORDER BY: Do Not Accept Arbitrary Column Names from Clients

Example sorting by `createdAt` or `totalAmount`, ascending or descending:

```java
public enum OrderSortField {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}

public enum SortDirection {
    ASC,
    DESC
}
```

Allow-list mapping function:

```java
private Path<?> sortPath(
        Root<PurchaseOrder> order,
        OrderSortField field) {
    return switch (field) {
        case CREATED_AT -> order.get("createdAt");
        case TOTAL_AMOUNT -> order.get("totalAmount");
        case ORDER_NUMBER -> order.get("orderNumber");
    };
}
```

Applying it:

```java
Path<?> selected = sortPath(order, sortField);

jakarta.persistence.criteria.Order sort =
    direction == SortDirection.ASC
        ? cb.asc(selected)
        : cb.desc(selected);

cq.orderBy(
    sort,
    cb.desc(order.get("id"))
);
```

Note that `jakarta.persistence.criteria.Order` is a sort expression, **not the PurchaseOrder business entity**.

### Why Is Secondary Sorting by ID Needed?

If multiple orders share the same `createdAt` or `totalAmount`, sorting only by that field can produce nondeterministic ordering among tied rows. Adding a unique ID as a tie-breaker makes pagination more stable.

With pagination across multiple requests in a continuously changing dataset, offset pagination can still drift rows even with deterministic sorting. When high stability and large data volumes are required, consider keyset pagination on the appropriate sort key.

## 21. Pagination: setFirstResult and setMaxResults

`CriteriaQuery` determines the **query shape**; pagination is typically applied to `TypedQuery`:

```java
TypedQuery<PurchaseOrder> typed = em.createQuery(cq);

int page = 0;
int size = 25;

typed.setFirstResult(page * size);
typed.setMaxResults(size);

List<PurchaseOrder> rows = typed.getResultList();
```

`page` is 0-based in this example. Production code must validate:

- `page >= 0`.
- `size` is positive and does not exceed API limits.
- `page * size` does not overflow integer bounds.
- Intentional ORDER BY is present.

### Avoid Collection Fetch Joins When Paginating Roots

`root.fetch("lines", JoinType.LEFT)` can produce a result set with multiple rows per Order. Combined with `setMaxResults()`, Hibernate may not apply root-entity pagination cleanly at the database level; some versions/configurations warn or paginate in memory.

If you need to return 25 Orders and their lines:

1. Paginate **IDs/roots** first.
2. Batch-query the lines for that page's set of Orders.
3. Build DTOs inside the transaction.

Do not try to solve N+1 by fetch-joining every collection in a single paged query.

## 22. COUNT Query Must Be Built Separately

A paged response typically needs:

```text
Page<OrderSummary>
  - items: 25 current orders
  - totalElements: total orders matching the filter
```

Data-fetching Criteria:

```java
CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);
```

Count query:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot));
```

### Do Not Reuse Predicate/Root from the Data Query

A `Predicate` referencing `dataRoot` must not be attached directly to `countQuery` with a different `countRoot`. The expression tree is bound to a specific query structure; reusing nodes out of context can cause semantic errors or unexpected SQL.

Build filters via a helper that takes the proper `CriteriaBuilder` and `Root`:

```java
private List<Predicate> buildPredicates(
        CriteriaBuilder cb,
        Root<PurchaseOrder> order,
        OrderSearch filter) {

    List<Predicate> result = new ArrayList<>();

    if (filter.status() != null) {
        result.add(cb.equal(
            order.get("status"), filter.status()
        ));
    }

    if (filter.minAmount() != null) {
        result.add(cb.ge(
            order.get("totalAmount"), filter.minAmount()
        ));
    }

    if (filter.customerId() != null) {
        result.add(cb.equal(
            order.get("customer").get("id"),
            filter.customerId()
        ));
    }

    return result;
}
```

Call the helper once per root:

```java
dataQuery.where(cb.and(
    buildPredicates(cb, dataRoot, filter)
        .toArray(Predicate[]::new)
));

countQuery.select(cb.count(countRoot));
countQuery.where(cb.and(
    buildPredicates(cb, countRoot, filter)
        .toArray(Predicate[]::new)
));
```

**This is an example of properly scoped query construction**, not an optimal count solution for every case. If the helper adds a to-many join, you may need `cb.countDistinct(countRoot.get("id"))` or an `EXISTS` design to avoid duplicate counting.

### Do Not Fetch Associations in the Count Query

`fetch`ing associations to populate entities makes no sense with `count(...)`. A join fetch on a count query may be rejected by Hibernate because the owner of the fetched association is not in the select list.

Keep the count query simple: FROM, filtering predicates/joins, and COUNT. Do not copy `orderBy` or collection fetches from the data query into the count query.

## 23. Projection: Selecting DTOs Instead of an Entity Graph

Not every query needs to return managed entities. If a screen only displays order number, status, and amount:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

Using `cb.construct`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(cb.construct(
    OrderSummary.class,
    order.get("id"),
    order.get("orderNumber"),
    order.get("status"),
    order.get("totalAmount")
));

cq.where(cb.equal(
    order.get("status"), OrderStatus.PAID
));

List<OrderSummary> results =
    em.createQuery(cq).getResultList();
```

Hibernate/JPA locates a constructor matching the order and types of the selections; a Java record has a canonical constructor that can be used for projection when types match.

### Tuple Projection

When flexible reporting is needed:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.multiselect(
    order.get("id").alias("id"),
    order.get("totalAmount").alias("amount")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("id", Long.class);
    BigDecimal amount = row.get("amount", BigDecimal.class);
}
```

DTOs are generally preferable for APIs with stable schemas; `Tuple` is handy for dynamic reports but weaker for refactoring/compile-time typing.

### Why Does Projection Help Optimization?

Projection can avoid hydrating unnecessary fields/associations, avoid passing entity proxies to the JSON layer, and reduce transferred data. Still, if the projection joins many tables or selects many values, you must still inspect the SQL plan; a DTO by itself does not guarantee fast queries.

## 24. Aggregates, GROUP BY, and HAVING

Summarize total amount by status:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Path<OrderStatus> status =
    order.get("status");

Expression<BigDecimal> total =
    cb.sum(order.<BigDecimal>get("totalAmount"));

cq.multiselect(
    status.alias("status"),
    cb.count(order).alias("numberOfOrders"),
    total.alias("totalAmount")
);

cq.groupBy(status);
cq.having(cb.greaterThan(
    total,
    new BigDecimal("1000000")
));

List<Tuple> summary = em.createQuery(cq).getResultList();
```

Equivalent in HQL meaning:

```hql
select o.status, count(o), sum(o.totalAmount)
from PurchaseOrder o
group by o.status
having sum(o.totalAmount) > :minimumTotal
```

### Distinguishing WHERE and HAVING

- `WHERE` filters **source rows** before grouping.
- `HAVING` filters **groups** after aggregation.

For example, summarize only orders created within a month and then keep groups whose total exceeds a threshold:

```java
cq.where(cb.and(
    cb.greaterThanOrEqualTo(order.get("createdAt"), from),
    cb.lessThan(order.get("createdAt"), until)
));
cq.groupBy(status);
cq.having(cb.greaterThan(total, threshold));
```

SQL aggregates may need appropriate indexes and query plans; do not load all `PurchaseOrder` entities into RAM and run Java `groupingBy` when the database does this better.

## 25. Functions, COALESCE, and CASE

CriteriaBuilder provides expression operations to handle nulls or classify values:

### 25.1. COALESCE

Suppose a `discountAmount` field is nullable. To treat NULL as 0:

```java
Expression<BigDecimal> discount =
    cb.coalesce(
        order.<BigDecimal>get("discountAmount"),
        BigDecimal.ZERO
    );
```

This example assumes the entity has a mapped `discountAmount` field. When data is nullable, `COALESCE` picks the first non-NULL value.

### 25.2. CASE

Classify orders by total amount:

```java
Expression<String> category =
    cb.<String>selectCase()
        .when(
            cb.ge(order.get("totalAmount"),
                new BigDecimal("1000000")),
            "LARGE"
        )
        .when(
            cb.ge(order.get("totalAmount"),
                new BigDecimal("300000")),
            "MEDIUM"
        )
        .otherwise("SMALL");
```

The expression is equivalent to `CASE WHEN ... THEN ... ELSE ... END`. Thresholds are evaluated in order; if you swap MEDIUM before LARGE, large orders would be classified as MEDIUM because they match the earlier branch.

### 25.3. Database-Specific Functions

`cb.function("function_name", ReturnType.class, args...)` lets you invoke a database function, though portability and return-type declaration depend on the dialect/provider.

Do not use database functions in `WHERE` if they prevent effective index usage without checking the query plan.

## 26. Predicates in Spring Data JPA Specifications

A popular library built on the Criteria API is **Spring Data JPA** with `Specification<T>`. This is an optional abstraction layer, **not a mandatory part of Jakarta Persistence**.

Example:

```java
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

    public static Specification<PurchaseOrder> minAmount(
            BigDecimal amount) {
        return (root, query, cb) ->
            amount == null
                ? cb.conjunction()
                : cb.ge(root.get("totalAmount"), amount);
    }
}
```

This illustrates the structure of Specification in Spring Data JPA versions with the corresponding API. It receives `Root`, `CriteriaQuery`, and `CriteriaBuilder`, and returns a `Predicate`.

Specifications can be composed using the Spring Data JPA API:

```java
Specification<PurchaseOrder> filter =
    OrderSpecifications.hasStatus(status)
        .and(OrderSpecifications.minAmount(minimum));
```

### Why Should You Understand the Criteria API Before Using Specification?

When a Specification creates a join, calls `distinct`, or modifies `query.orderBy`, it can affect the count query or other Specifications. Understanding `Root`, `Predicate`, and query lifecycle helps debug issues caused by composability, joins, and pagination.

Spring Data JPA versions can change APIs and how null specifications are supported; do not copy an example from another version without verifying.

## 27. Bulk UPDATE and DELETE Do Not Use CriteriaQuery

`CriteriaQuery<T>` is only for SELECT queries. If you need bulk UPDATE:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.CANCELLED);
update.where(cb.equal(
    root.get("status"), OrderStatus.NEW
));

int affected = em.createQuery(update).executeUpdate();
```

Bulk DELETE:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> root =
    delete.from(PurchaseOrder.class);

delete.where(cb.equal(
    root.get("status"), OrderStatus.CANCELLED
));

int affected = em.createQuery(delete).executeUpdate();
```

### Important: Bulk DML Is Not the Same as Updating Managed Entities

- Bulk UPDATE/DELETE executes at the database level without per-entity dirty checking.
- Already-loaded managed entities can retain stale state in the Persistence Context.
- Do not assume entity lifecycle callbacks run for each row.
- `@Version` is not automatically updated according to all standard entity-update rules.
- Foreign keys, cascades, and constraints must be considered at the database level.
- A valid transaction is required to run DML.

After a bulk operation, consider `clear()`, `refresh()`, or running inside a separate Persistence Context to avoid using stale data. Do not run bulk DML in the same context and assume every managed object is synchronized.

## 28. Criteria API vs. HQL: Choosing the Tool by Complexity

| Scenario | Criteria API | HQL |
|---|---|---|
| 8–12 optional filters | Easy to compose conditional predicates | Requires string building or many query variants |
| Short, fixed query | More verbose | Usually easier to read |
| Static metamodel/type safety | Can be stronger | Mostly checked at runtime |
| Report with complex joins/aggregates | Can be verbose | HQL is often concise and clear |
| Query structure from a UI filter builder | Convenient | Needs custom template/DSL |
| Debugging SQL generated by Hibernate | Both need SQL logging | Both need SQL logging |
| Portability across providers | Use standard Criteria subset | HQL may use Hibernate extensions |

The Criteria API **is not inherently faster than HQL**. Both are usually translated by Hibernate into the same query model and SQL processed by the same engine. Performance primarily depends on query shape, indexes, data volume, fetch plan, plan caching, and the database.

If a query is fixed and short, HQL is usually the better choice. If dynamic requirements are complex, Criteria helps reduce string-concatenation errors and creates clearer abstractions.

## 29. Common Mistakes and How to Recognize Them

### 29.1. Calling where() Multiple Times to "Add Conditions"

```java
cq.where(p1);
cq.where(p2);
```

The second call can replace the previous condition. Collect a `List<Predicate>` and call `where(...)` once.

### 29.2. Using java.util.function.Predicate

Java Streams has `java.util.function.Predicate<T>`, whereas Criteria requires `jakarta.persistence.criteria.Predicate`. These two types are not interchangeable.

### 29.3. Accessing a Field by the Wrong Name

`root.get("total_amout")` can fail because Criteria uses the **entity attribute name**, not necessarily the database column name. For a Java field `totalAmount` mapped to column `total_amount`, use `root.get("totalAmount")`.

### 29.4. Using SQL Column Names Instead of Entity Attribute Names

```java
root.get("customer_id"); // Wrong if the entity only has field customer.
```

Criteria is built from the object mapping; use `root.get("customer").get("id")` or join `customer`. The SQL column name is determined by the provider.

### 29.5. Not Handling Empty IN Sets

`in(emptyList)` can generate useless queries or behave differently across DBs. Define the semantics of an empty set first and build the appropriate predicate.

### 29.6. Comparing Against NULL with equal()

SQL NULL requires `isNull`/`isNotNull`. Do not treat NULL as an ordinary equality value.

### 29.7. Not Grouping AND/OR

Wrong logical parentheses can return more rows than intended. Name predicate groups and write truth-table tests.

### 29.8. Using a To-Many Join Without Handling Duplicates

A root with multiple matching children can be multiplied across rows. Consider `distinct(true)`, `countDistinct`, or `EXISTS`.

### 29.9. Reusing a Predicate Across Two CriteriaQueries with Different Roots

The expression tree belongs to a specific query context. Rebuild conditions against the root of the data/count query; do not transfer a Predicate pointing to an old root into a new query.

### 29.10. Collection Fetch Joins in Paginated Queries

Row multiplication in the result set can prevent root-level pagination from being applied as intended. Separate fetching the page of roots/IDs from loading the collection.

### 29.11. Letting Clients Choose Arbitrary Fields

`root.get(userInput)` is not SQL injection in the value-concatenation sense, but it can allow filtering/sorting on internal fields or cause query failures. Use an allow-list.

### 29.12. Treating CriteriaQuery as a Thread-Safe Reusable Object

`CriteriaQuery` is a mutable structure during query construction; do not hold a shared mutable instance across requests/threads. `EntityManager` is also not thread-safe. Create a new query per unit of work or use an abstraction that generates Criteria per request.

### 29.13. Calling toString() on CriteriaQuery to Inspect SQL

`CriteriaQuery.toString()` has no portable contract to return complete SQL. Enable Hibernate SQL logging or use a `StatementInspector` when you need to observe the actual SQL.

### 29.14. Thinking Criteria Prevents All Database Errors

Criteria helps structure queries and bind values, but it cannot fix missing indexes, wrong transaction isolation, N+1 caused by fetch plans, or constraint violations.

## 30. Repository Pattern for a Search Page

A practical structure separates filters and queries:

```java
public record OrderPage(
    List<OrderSummary> items,
    long totalElements,
    int page,
    int size
) {}
```

The repository uses a predicate builder helper for each root:

```java
public class OrderSearchRepository {

    private final EntityManager em;

    public OrderSearchRepository(EntityManager em) {
        this.em = em;
    }

    public OrderPage findOrders(
            OrderSearch filter,
            int page,
            int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid page");
        }

        CriteriaBuilder cb = em.getCriteriaBuilder();

        // Data query: select DTO, not full entity graph.
        CriteriaQuery<OrderSummary> data =
            cb.createQuery(OrderSummary.class);
        Root<PurchaseOrder> dataRoot =
            data.from(PurchaseOrder.class);

        data.select(cb.construct(
            OrderSummary.class,
            dataRoot.get("id"),
            dataRoot.get("orderNumber"),
            dataRoot.get("status"),
            dataRoot.get("totalAmount")
        ));
        data.where(cb.and(
            conditions(cb, dataRoot, filter)
                .toArray(Predicate[]::new)
        ));
        data.orderBy(
            cb.desc(dataRoot.get("createdAt")),
            cb.desc(dataRoot.get("id"))
        );

        List<OrderSummary> items = em.createQuery(data)
            .setFirstResult(Math.multiplyExact(page, size))
            .setMaxResults(size)
            .getResultList();

        // Count query: a fresh root and freshly built predicates.
        CriteriaQuery<Long> count =
            cb.createQuery(Long.class);
        Root<PurchaseOrder> countRoot =
            count.from(PurchaseOrder.class);

        count.select(cb.count(countRoot));
        count.where(cb.and(
            conditions(cb, countRoot, filter)
                .toArray(Predicate[]::new)
        ));

        long total = em.createQuery(count)
            .getSingleResult();

        return new OrderPage(items, total, page, size);
    }

    private List<Predicate> conditions(
            CriteriaBuilder cb,
            Root<PurchaseOrder> root,
            OrderSearch filter) {

        List<Predicate> predicates = new ArrayList<>();

        if (filter.status() != null) {
            predicates.add(cb.equal(
                root.get("status"), filter.status()
            ));
        }
        if (filter.customerId() != null) {
            predicates.add(cb.equal(
                root.get("customer").get("id"),
                filter.customerId()
            ));
        }
        if (filter.minAmount() != null) {
            predicates.add(cb.ge(
                root.get("totalAmount"), filter.minAmount()
            ));
        }
        if (filter.maxAmount() != null) {
            predicates.add(cb.le(
                root.get("totalAmount"), filter.maxAmount()
            ));
        }
        if (filter.createdFromInclusive() != null) {
            predicates.add(cb.greaterThanOrEqualTo(
                root.get("createdAt"),
                filter.createdFromInclusive()
            ));
        }
        if (filter.createdUntilExclusive() != null) {
            predicates.add(cb.lessThan(
                root.get("createdAt"),
                filter.createdUntilExclusive()
            ));
        }

        String searchTerm = filter.orderNumberContains();
        if (searchTerm != null && !searchTerm.isBlank()) {
            predicates.add(cb.like(
                cb.lower(root.get("orderNumber")),
                "%" + searchTerm.strip().toLowerCase(Locale.ROOT) + "%"
            ));
        }

        return predicates;
    }
}
```

**Example scope:** This is a sample repository demonstrating the wiring between data/count queries and a helper. It does not include full input validation, wildcard escaping, count optimization for to-many joins, keyset pagination, or isolation decisions. Those parts must be handled according to actual contracts and workloads.

### Why Not Reuse the Query Object?

The data query and count query have:

- Different result types (`OrderSummary` and `Long`).
- Different roots.
- Different projections.
- `ORDER BY` only meaningful on the data query.
- Predicates rebuilt for each respective root.

Sharing the **condition-building logic** is helpful; sharing the same `Root`/`Predicate` instances across two query trees is inappropriate.

## 31. What SQL Might Hibernate Generate?

Example filter:

```text
status = PAID
minAmount = 100000
createdFromInclusive = 2026-01-01T00:00:00Z
createdUntilExclusive = 2026-02-01T00:00:00Z
```

Criteria:

```java
Predicate p = cb.and(
    cb.equal(root.get("status"), OrderStatus.PAID),
    cb.ge(root.get("totalAmount"), new BigDecimal("100000")),
    cb.greaterThanOrEqualTo(root.get("createdAt"), from),
    cb.lessThan(root.get("createdAt"), until)
);
```

Illustrative SQL:

```sql
SELECT
    o.id,
    o.order_number,
    o.status,
    o.total_amount
FROM purchase_orders o
WHERE o.status = ?
  AND o.total_amount >= ?
  AND o.created_at >= ?
  AND o.created_at < ?
ORDER BY o.created_at DESC, o.id DESC
OFFSET ? ROWS
FETCH FIRST ? ROWS ONLY;
```

This is **illustrative**. Actual SQL depends on the Hibernate version, dialect, database, and fetch/query options. Another dialect might use `LIMIT/OFFSET`, `ROW_NUMBER`, or specific pagination syntax.

What matters is:

- Criteria uses entity property names, and Hibernate maps them to SQL column names.
- The provider chooses the syntax and binds parameters.
- Query execution still depends on indexes, filter selectivity, and the optimizer.
- Criteria does not make SQL "automatically optimal" just because the code is typed.

## 32. Inspecting SQL, Parameters, and Performance

Example Hibernate ORM 6 logging in Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

When comparing Criteria with HQL, run the same filters and observe:

1. Number of SQL statements executed.
2. Join types and intermediate row counts.
3. Number of bind parameters.
4. Whether an extra count query runs.
5. Whether secondary selects/N+1 occur when accessing lazy associations.
6. Whether ORDER BY and LIMIT/OFFSET match requirements.
7. Whether the query plan uses appropriate indexes.
8. Whether actual row counts, timing, and bytes transferred are reasonable.

You can use `EXPLAIN`/`EXPLAIN ANALYZE` on the target database when needed. Be careful because `ANALYZE` executes the statement depending on the DBMS.

**Do not indiscriminately enable detailed bind logging in production**, as parameter values may contain personal data or sensitive information.

### Criteria and N+1

Using Criteria instead of HQL **does not automatically solve N+1**. If a query returns 100 Orders and code reads `order.getCustomer().getName()` when customer is LAZY, secondary selects can still fire. You must choose an appropriate fetch plan or DTO projection.

## 33. Practice Exercise 1: Creating a Query from Four Components

Given the `PurchaseOrder` entity above, write a query retrieving Orders that:

- Have status `PAID`.
- Have total amount of 200,000 or more.
- Were created in the last 30 days.
- Are sorted by newest date first, then descending ID.

Hint:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Instant from = clock.instant().minus(30, ChronoUnit.DAYS);

Predicate criteria = cb.and(
    cb.equal(order.get("status"), OrderStatus.PAID),
    cb.ge(order.get("totalAmount"),
        new BigDecimal("200000")),
    cb.greaterThanOrEqualTo(order.get("createdAt"), from)
);

cq.select(order);
cq.where(criteria);
cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<PurchaseOrder> rows =
    em.createQuery(cq).getResultList();
```

`clock` is an application-provided `java.time.Clock` so time can be tested deterministically. This exercise focuses on Criteria structure and does not require implicitly depending on the system clock.

### Self-Check Questions

- Which components does `CriteriaBuilder` create?
- What does `CriteriaQuery<PurchaseOrder>` determine?
- Is `Root<PurchaseOrder>` already a loaded entity?
- What condition does `Predicate` express?
- Why must you call `entityManager.createQuery(cq)` and then `getResultList()`?

## 34. Practice Exercise 2: Dynamic Filters with Multiple Cases

Create an API accepting:

```text
status: optional
customerId: optional
minAmount: optional
maxAmount: optional
createdFrom: optional
createdUntil: optional
orderNumberContains: optional
```

Requirements:

1. No filters: return all Orders within the application's access scope.
2. Status only: filter exact enum status.
3. Both minAmount and maxAmount: AND condition.
4. Time range: use half-open interval.
5. Search term: handle `%` and `_` according to the agreed LIKE rule.
6. If minAmount > maxAmount: return a validation error without running the query.
7. Do not accept arbitrary field names from clients to pass into `root.get(...)`.

### Test Truth Table

| Status filter | Amount filter | Expected result |
|---|---|---|
| NULL | NULL | Does not exclude Orders due to these two filters |
| PAID | NULL | Only PAID Orders |
| NULL | >= 100000 | Orders meeting threshold |
| PAID | >= 100000 | PAID **and** meeting threshold |
| [PAID, SHIPPED] | >= 100000 | (PAID **or** SHIPPED) **and** meeting threshold |

If the query returns all PAID orders even below the threshold, check the placement of `cb.or` and `cb.and`.

## 35. Practice Exercise 3: JOIN, EXISTS, and Counting

Goal: find `PurchaseOrder`s that have at least one `OrderLine` with SKU-A.

### Approach A — JOIN

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, OrderLine> line = order.join("lines");

cq.select(order).distinct(true);
cq.where(cb.equal(line.get("sku"), "SKU-A"));
```

### Approach B — EXISTS

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Subquery<Long> subquery = cq.subquery(Long.class);
Root<OrderLine> line = subquery.from(OrderLine.class);

subquery.select(cb.literal(1L));
subquery.where(
    cb.equal(line.get("order"), order),
    cb.equal(line.get("sku"), "SKU-A")
);

cq.select(order).where(cb.exists(subquery));
```

Compare:

- Results when an Order has two SKU-A lines.
- Generated SQL and query plans.
- Corresponding count queries.
- Speed with a large number of lines.

Do not assume EXISTS is always faster; actual optimization belongs to the database query planner, indexes, and data.

## 36. Practice Exercise 4: Paginating DTOs and Counting

Write a method returning:

```java
OrderPage findOrders(OrderSearch filter, int page, int size);
```

Requirements:

1. Data page uses `CriteriaQuery<OrderSummary>` and `cb.construct(...)`.
2. Count uses `CriteriaQuery<Long>` with a separate root.
3. Both share the same predicate-building logic but **never reuse Root/Predicate instances**.
4. Stable sorting by `createdAt` then `id`.
5. Validate `page`, `size`, and overflow.
6. Do not add `fetch("lines")` to the count query.
7. Verify totals after adding customer/status filters.
8. With a to-many filter, avoid duplicate counting using EXISTS or count distinct.

## 37. Self-Check Questions

1. How does `CriteriaBuilder` differ from `CriteriaQuery<T>`?
2. Is `Root<PurchaseOrder>` an entity instance holding data yet?
3. How does `Predicate` in Criteria differ from `java.util.function.Predicate`?
4. If you call `where(p1)` then `where(p2)`, does it automatically generate `p1 AND p2`?
5. What is the value of `cb.conjunction()`? What about `cb.disjunction()`?
6. Does `cb.or()` with an empty list have the same meaning as an empty `cb.and()`?
7. Why might `root.get("total_amount")` fail even though the database uses that column?
8. How do `isNull` and `equal(path, null)` differ in intent and clarity?
9. Why does LIKE with inputs containing `%` and `_` need handling if you want literal search?
10. Why can an INNER JOIN on an optional association exclude Orders?
11. Why can a to-many join cause duplicate root counting?
12. When should you use EXISTS instead of a join?
13. Why should you not reuse a Predicate from a data query in a count query with a different Root?
14. Do `setFirstResult` and `setMaxResults` belong to CriteriaQuery or TypedQuery?
15. Why should you avoid collection fetch joins in paginated queries?
16. What errors does the static metamodel help catch earlier?
17. Do dynamic predicates prevent N+1?
18. Should a CriteriaQuery be a mutable singleton shared across threads?

**Suggested answers:** (1) expression factory vs. query blueprint; (2) no, it is a query root; (3) two interfaces from different packages/purposes; (4) no, the later where replaces; (5) TRUE and FALSE; (6) no; (7) Criteria uses entity property names; (8) use explicit IS NULL; (9) they are wildcards; (10) no matching association; (11) multiple children match; (12) when only checking existence; (13) nodes are bound to different roots/queries; (14) TypedQuery; (15) row multiplication breaks pagination; (16) property typos/types; (17) no; (18) no.

## 38. Key Principles to Remember

1. **`CriteriaBuilder` creates expression nodes; `CriteriaQuery` describes SELECT; `Root` represents FROM; `Predicate` describes conditions.** These four objects form the foundation of the Criteria API.
2. **Criteria is an expression tree, not an already-executed query.** SQL is generated and sent by Hibernate when executing `TypedQuery`.
3. **Dynamic filters should be collected into a `List<Predicate>`**, adding only applicable conditions and calling `where` once.
4. **`where` does not accumulate across multiple calls.** Each restriction call can replace previous conditions.
5. **Empty `cb.and()` corresponds to TRUE, empty `cb.or()` corresponds to FALSE.** Business meaning for empty filters must be defined.
6. **Express logical parentheses via `and/or` structure**, not by guessing operator precedence.
7. **Root/Path use entity attribute names, not SQL column names.** Static metamodel helps with type safety and refactoring.
8. **JOIN and EXISTS have different cardinalities; to-many joins can produce duplicate results/COUNTs.**
9. **Data queries, count queries, and DTO projections have different shapes.** Create fresh roots and predicates for each query, avoiding fetch joins in counts.
10. **Criteria does not fix performance or N+1 by itself.** Inspect SQL, query plans, indexes, pagination, and fetch strategies.
11. **Client data must be validated and filterable/sortable fields restricted.** Criteria helps build structured values but does not replace authorization.
12. **Choose HQL or Criteria based on the use case.** HQL is readable for fixed queries; Criteria shines when composing many dynamic conditions.

When building a real search feature, start from the **entity root and result type**, then describe each business condition with `Predicate`, compose them into proper groups with `CriteriaBuilder`, and finally complete the `CriteriaQuery` and execute it through `TypedQuery`. The clarity of the query tree is the primary value of the Criteria API—not writing longer Java code to generate the same SQL.

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — CriteriaBuilder](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriabuilder)
- [Jakarta Persistence API — CriteriaQuery](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriaquery)
- [Jakarta Persistence API — Root](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/root)
- [Jakarta Persistence API — Predicate](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/predicate)
- [Hibernate ORM User Guide — Criteria](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#criteria)
- [Hibernate ORM Query Language](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/Hibernate_Query_Language.html)
- [Spring Data JPA — Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html)
