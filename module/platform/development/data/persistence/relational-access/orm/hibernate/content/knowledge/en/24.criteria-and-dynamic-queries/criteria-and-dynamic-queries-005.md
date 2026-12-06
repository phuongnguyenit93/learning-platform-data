# Projection, Aggregation, Grouping, and Dynamic Sorting with the Criteria API in Hibernate

When an application requires flexible queries, filter conditions, displayed fields, and sort orders frequently change based on user choices. An administration screen might let users pick a date range, order status, customer, minimum order count, and then sort by revenue or customer name. Writing a new HQL string for every combination of choices quickly turns code into a maze of string concatenation and conditional checks.

The **Jakarta Persistence Criteria API** provides a way to construct queries using structured objects: `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Join`, `Predicate`, `Expression`, and `Order`. It enables building projections, aggregate functions, GROUP BY, HAVING, and ORDER BY programmatically, while supporting parameter binding and dynamic filter construction.

This lesson covers four closely connected skill areas:

1. **Projection:** selecting only the needed fields and returning scalars, `Object[]`, `Tuple`, or DTOs/records.
2. **Aggregation:** using `count`, `countDistinct`, `sum`, `avg`, `min`, `max`, and computed expressions.
3. **Grouping:** using `groupBy` and `having`, distinguishing pre-grouping vs. post-grouping conditions, and handling zero-count groups.
4. **Dynamic sorting:** mapping UI choices to Criteria expressions safely, with bounds, without concatenating client-sent field names directly.

Beyond syntax, this lesson explains pitfalls that cause inaccurate reports: `LEFT JOIN` combined with `WHERE`, `SUM` multiplied by joining detail lines, `COUNT(*)` on empty groups, aggregate pagination, and aggregate return types.

> Examples use `jakarta.persistence` and modern Java. Older projects using `javax.persistence` need to change package imports. Extensions depending on Hibernate and SQL dialects will be explicitly noted.

---

## 1. Why Use Criteria Instead of Concatenating HQL Strings?

Suppose a user opens a revenue report screen and selects:

- Status: PAID.
- Time range: from date A to before date B.
- Customer: optional.
- Minimum total revenue: optional.
- Sort: revenue descending or name ascending.

With string concatenation, code easily turns into this:

```java
String hql = "select ... from SalesOrder o where 1=1";

if (status != null) {
    hql += " and o.status = :status";
}

if (from != null) {
    hql += " and o.createdAt >= :from";
}

if (sortField != null) {
    hql += " order by " + sortField;
}
```

The risks include:

- Easy to miss spaces, commas, `GROUP BY`, or `HAVING` across many branches.
- Easy to mix up `WHERE` conditions with post-aggregation conditions.
- Injection risk if concatenating field names or values directly from the client.
- Difficult to reuse already-constructed aggregate expressions.
- Difficult to keep identical conditions across the data query and the group-count query.

Criteria builds a **query expression tree**:

```mermaid
flowchart TD
    REQUEST["Report request"] --> FILTER["Build dynamic Predicates"]
    REQUEST --> SELECT["Build Selection / Projection"]
    REQUEST --> SORT["Map sort choice against whitelist"]
    FILTER --> QUERY["CriteriaQuery"]
    SELECT --> QUERY
    SORT --> QUERY
    QUERY --> GROUP["GROUP BY / HAVING"]
    GROUP --> SQL["Hibernate translates to SQL"]
    SQL --> RESULT["Tuple / DTO / Aggregate"]
```

Criteria still requires careful design. It does not automatically detect business logic errors in how revenue is calculated or optimize every query.

## 2. Running Data Model

Suppose a sales system has Customer, SalesOrder, and OrderLine.

### Customer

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

    private String region;

    @OneToMany(mappedBy = "customer")
    private List<SalesOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getRegion() {
        return region;
    }

    public List<SalesOrder> getOrders() {
        return orders;
    }
}
```

### Order Status

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

### Sales Order

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "total_amount", precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {}

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

### Order Line

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    private String sku;
    private Integer quantity;

    @Column(name = "unit_price", precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Long getId() {
        return id;
    }

    public SalesOrder getOrder() {
        return order;
    }

    public String getSku() {
        return sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

These classes are minimal models for learning queries; real projects need constructors/domain methods, migrations, validation, Hibernate configuration, and remaining imports.

### Sample Data

| Customer | Region |
| --- | --- |
| 1 — An Phát | NORTH |
| 2 — Bình Minh | SOUTH |
| 3 — Cửu Long | NORTH |

| Order | Customer | Status | Total Amount |
| --- | --- | --- | ---: |
| 101 | An Phát | PAID | 120 |
| 102 | An Phát | PAID | 80 |
| 103 | An Phát | CANCELLED | 30 |
| 104 | Bình Minh | PAID | 50 |

Cửu Long has no orders yet. When summarizing **PAID orders** per customer, the expected result is:

| Customer | PAID Order Count | PAID Revenue |
| --- | ---: | ---: |
| An Phát | 2 | 200 |
| Bình Minh | 1 | 50 |
| Cửu Long | 0 | 0 |

Monetary values in the table only illustrate calculations and are not tied to a specific currency unit.

## 3. Foundational Objects of the Criteria API

A Criteria query usually begins with:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<SalesOrder> cq =
    cb.createQuery(SalesOrder.class);

Root<SalesOrder> root =
    cq.from(SalesOrder.class);

cq.select(root);

List<SalesOrder> orders =
    em.createQuery(cq).getResultList();
```

Meaning:

| Component | Role |
| --- | --- |
| `EntityManager` | Creates and executes queries within a Persistence Context |
| `CriteriaBuilder` | Creates expressions, predicates, aggregates, ordering |
| `CriteriaQuery<T>` | Describes query structure and result type |
| `Root<T>` | Root entity in FROM |
| `Join<X,Y>` | Join relationship between entities/associations |
| `Path<T>` | Property path |
| `Expression<T>` | Typed expression, which can be a path, aggregate, or computation |
| `Predicate` | Logical condition |
| `Selection<T>` | Expression selected as output |
| `Order` | Sorting rule |

Equivalent SQL/HQL example:

```hql
select o
from SalesOrder o
```

The Criteria API does not force you to use Criteria for every query. When HQL is fixed, HQL can be shorter and easier to read; when query shape depends on many valid choices, Criteria shows its strength.

## 4. What Is Projection?

**Projection** is deciding which fields a query returns instead of returning the entire entity by default.

An order list that only needs ID, status, and amount can avoid loading Customer, OrderLine, and many unused fields.

Example selecting a scalar:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> cq =
    cb.createQuery(Long.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

cq.select(order.get("id"));

List<Long> ids =
    em.createQuery(cq).getResultList();
```

Here `CriteriaQuery<Long>` declares a result type of `Long`. `order.get("id")` is a path to an entity attribute, not a physical SQL column.

### Comparing Entity Queries and Projections

| Selection Method | Returns | Managed by Persistence Context? |
| --- | --- | --- |
| `cq.select(order)` | `SalesOrder` entity | Yes, managed per context/lifecycle |
| `cq.select(order.get("id"))` | `Long` | Not a managed entity |
| `cq.multiselect(...)` | Depends on CriteriaQuery type | Scalar array/Tuple/DTO |
| `cb.construct(Dto.class, ...)` | DTO/record | DTO is not a managed entity |
| `cb.count(order)` | `Long` aggregate | Not a managed entity |

Projection is especially suited for read-only APIs, dashboards, exports, and reporting queries.

## 5. Selecting Multiple Columns with `CriteriaQuery<Tuple>`

`Tuple` is a convenient choice when multiple scalars are needed without creating a separate DTO yet.

```java
import jakarta.persistence.Tuple;
import jakarta.persistence.criteria.*;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Path<Long> id = order.get("id");
Path<OrderStatus> status = order.get("status");
Path<BigDecimal> amount = order.get("totalAmount");

cq.multiselect(
    id.alias("orderId"),
    status.alias("status"),
    amount.alias("amount")
);

cq.orderBy(cb.desc(order.get("createdAt")));

List<Tuple> tuples =
    em.createQuery(cq).getResultList();

for (Tuple tuple : tuples) {
    Long orderId = tuple.get("orderId", Long.class);
    OrderStatus s = tuple.get("status", OrderStatus.class);
    BigDecimal a = tuple.get("amount", BigDecimal.class);
}
```

Advantages:

- Values can be read by alias and expected data type.
- The query selects only the needed properties.
- Easy to add or remove columns during data exploration.

Disadvantages:

- Aliases are strings, which can break during refactoring.
- Result structure still depends on runtime positions/aliases.
- Does not express an explicit API contract like a typed DTO.

### Aliases Should Be Unique

Within the same `multiselect`, every alias should be unique:

```java
id.alias("orderId");
amount.alias("totalAmount");
```

Reusing duplicate aliases can cause Criteria query errors per selection alias rules. Do not reuse the alias `"id"` for both Order ID and Customer ID.

### `Tuple` Is Not an Entity

`tuple.get("amount", BigDecimal.class)` returns a scalar. Changing values in a DTO/map built from a Tuple does not trigger Hibernate dirty checking on the original entity. If a use case needs to update an entity, load the managed entity in an appropriate write transaction.

## 6. Projection Using `Object[]`

You can request results as an array:

```java
CriteriaQuery<Object[]> cq =
    cb.createQuery(Object[].class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

cq.multiselect(
    order.get("id"),
    order.get("status"),
    order.get("totalAmount")
);

List<Object[]> rows =
    em.createQuery(cq).getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    OrderStatus status = (OrderStatus) row[1];
    BigDecimal amount = (BigDecimal) row[2];
}
```

`Object[]` is helpful for quick experiments, but index or cast mistakes happen easily if the projection order changes.

**In application code with long-lived contracts, prefer records/DTOs instead of passing `Object[]` across layers.**

## 7. Direct Projection to a DTO with `construct`

Suppose a screen only needs:

```java
package com.example.sales.dto;

import java.math.BigDecimal;

public record OrderRow(
    Long orderId,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderRow> cq =
    cb.createQuery(OrderRow.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

cq.select(
    cb.construct(
        OrderRow.class,
        order.get("id"),
        order.get("status"),
        order.get("totalAmount")
    )
);

List<OrderRow> result =
    em.createQuery(cq).getResultList();
```

`cb.construct(Target.class, selections...)` creates a constructor projection. The types and order of the expressions must match a constructor that Hibernate/JPA can invoke.

### Why Are DTOs/Records Well Suited for Reports?

- Output data is defined by Java types.
- Not managed entities, no dirty checking.
- Avoids accidentally serializing lazy associations.
- Prevents passing large object graphs across APIs.
- Easy to test and design response contracts.

Do not confuse DTO constructor projection with `new SalesOrder(...)` creating a managed entity. A DTO is a standalone result object and does not participate in the persistence lifecycle unless you intentionally use entity APIs on it under a different design.

## 8. `multiselect` Yields Different Results Depending on `CriteriaQuery` Type

This is a frequent source of confusion.

The same set of Selections can be packaged differently:

- `CriteriaQuery<Tuple>` → each row is a `Tuple`.
- `CriteriaQuery<Object[]>` → each row is an `Object[]`.
- `CriteriaQuery<SomeDto>` → the provider can invoke a matching constructor in valid `multiselect` cases.
- `CriteriaQuery<Object>` → semantics depend on the number of selections, which may yield a scalar or an array.

To avoid surprises, be explicit:

- `cb.createTupleQuery()` + `multiselect` if you need a Tuple.
- `cb.createQuery(Object[].class)` + `multiselect` if you need an array.
- `cb.createQuery(Dto.class)` + `select(cb.construct(...))` if you need a DTO.
- `cb.createQuery(Long.class)` + `select(cb.count(...))` if you need an aggregate scalar.

### `cb.array` and `cb.tuple`

`CriteriaBuilder` also has compound selection builders:

```java
cq.select(
    cb.tuple(
        order.get("id"),
        order.get("totalAmount")
    )
);
```

Here `cq` must be `CriteriaQuery<Tuple>`. Similarly, `cb.array(...)` can be used with an `Object[]` query result.

When a query has multiple selections, avoid nested compound selections disallowed by the Criteria API. Keep every projection flat and clearly typed.

## 9. Dynamic Filtering Before Choosing a Projection

Criteria excels when there are multiple optional filter conditions.

Define the request:

```java
public record OrderFilter(
    OrderStatus status,
    Long customerId,
    LocalDateTime fromInclusive,
    LocalDateTime toExclusive,
    BigDecimal minimumAmount
) {}
```

Build the query:

```java
public List<OrderRow> searchOrders(OrderFilter filter) {
    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<OrderRow> cq =
        cb.createQuery(OrderRow.class);

    Root<SalesOrder> order =
        cq.from(SalesOrder.class);

    List<Predicate> conditions = new ArrayList<>();

    if (filter.status() != null) {
        conditions.add(
            cb.equal(
                order.get("status"),
                filter.status()
            )
        );
    }

    if (filter.customerId() != null) {
        conditions.add(
            cb.equal(
                order.get("customer").get("id"),
                filter.customerId()
            )
        );
    }

    if (filter.fromInclusive() != null) {
        conditions.add(
            cb.greaterThanOrEqualTo(
                order.<LocalDateTime>get("createdAt"),
                filter.fromInclusive()
            )
        );
    }

    if (filter.toExclusive() != null) {
        conditions.add(
            cb.lessThan(
                order.<LocalDateTime>get("createdAt"),
                filter.toExclusive()
            )
        );
    }

    if (filter.minimumAmount() != null) {
        conditions.add(
            cb.greaterThanOrEqualTo(
                order.<BigDecimal>get("totalAmount"),
                filter.minimumAmount()
            )
        );
    }

    cq.select(
        cb.construct(
            OrderRow.class,
            order.get("id"),
            order.get("status"),
            order.get("totalAmount")
        )
    );

    cq.where(conditions.toArray(new Predicate[0]));
    cq.orderBy(cb.desc(order.get("createdAt")));

    return em.createQuery(cq).getResultList();
}
```

Key takeaways:

- An initially empty `conditions` list means no optional conditions are imposed.
- Only create `Predicate` objects for provided parameters.
- `where(Predicate...)` accepts the array of conditions.
- `cb.greaterThanOrEqualTo` needs an appropriate `Comparable` type such as `BigDecimal` or `LocalDateTime`.
- Values from the request enter the Criteria API as bound values, **not concatenated into HQL strings**.
- Validate `fromInclusive < toExclusive` in the validation layer before running the query.

If there is an always-mandatory access-control condition, never place it inside an optional branch. Add the tenant/authorization predicate from the very beginning to protect data scope.

## 10. Aggregate Functions in the Criteria API

Familiar HQL aggregate functions have counterparts in `CriteriaBuilder`.

| HQL/SQL Function | CriteriaBuilder | Common Return Type |
| --- | --- | --- |
| `count(o)` | `cb.count(root)` | `Expression<Long>` |
| `count(distinct x)` | `cb.countDistinct(path)` | `Expression<Long>` |
| `sum(x)` | `cb.sum(expression)` | Numeric type of expression |
| `avg(x)` | `cb.avg(expression)` | `Expression<Double>` |
| `min(x)` | `cb.min(expression)` | Numeric type of expression |
| `max(x)` | `cb.max(expression)` | Numeric type of expression |
| Temporal/string MIN/MAX | `cb.least` / `cb.greatest` | Matching Comparable type |

`min/max` on CriteriaBuilder are for numeric expressions; for temporal or string values, use `least/greatest` according to Comparable types and dialect support.

## 11. `count`: Counting Records

Count all orders:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> cq =
    cb.createQuery(Long.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

cq.select(cb.count(order));

Long count =
    em.createQuery(cq).getSingleResult();
```

HQL equivalent:

```hql
select count(o)
from SalesOrder o
```

### Conditional Counting

```java
cq.select(cb.count(order));

cq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);
```

`COUNT` returns `Long` per JPA and should not be cast to `Integer`.

### `countDistinct`

If you need the number of distinct customers who have orders:

```java
CriteriaQuery<Long> cq =
    cb.createQuery(Long.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

cq.select(
    cb.countDistinct(
        order.get("customer").get("id")
    )
);
```

In the sample data, the number of customers with orders is 2, even though there are 4 orders. Use `countDistinct` when counting distinct values, especially after joins that can multiply rows.

### COUNT with NULL

`cb.count(expression)` ignores rows where the expression is NULL. Used with a non-nullable ID key, it is ideal for counting entities on the right side of a `LEFT JOIN`. This is the foundation for grouped reports that preserve zero counts.

## 12. `sum`: Summing Numeric Values

Total amount of PAID orders:

```java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Path<BigDecimal> amount =
    order.get("totalAmount");

cq.select(cb.sum(amount));

cq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);

BigDecimal total =
    em.createQuery(cq).getSingleResult();
```

With the sample data: `120 + 80 + 50 = 250`.

### SUM Over an Empty Set

If no rows match `WHERE`, `SUM` normally returns `null`, not 0. Handle it in Java:

```java
BigDecimal safeTotal =
    total == null ? BigDecimal.ZERO : total;
```

Or use `coalesce` in Criteria:

```java
Expression<BigDecimal> totalExpression =
    cb.coalesce(
        cb.sum(order.<BigDecimal>get("totalAmount")),
        BigDecimal.ZERO
    );
```

`cb.coalesce` returns the first non-NULL value, returning 0 per reporting policy.

### Integer Sums and Overflow Risk

CriteriaBuilder provides `sumAsLong` and `sumAsDouble` for certain numeric expressions:

```java
Expression<Long> totalQuantity =
    cb.sumAsLong(
        line.<Integer>get("quantity")
    );
```

Use this when summed quantities could exceed `Integer` range. For monetary data, use `BigDecimal` with appropriate precision/scale; never switch to Double merely to simplify arithmetic.

## 13. `avg`: Calculating Averages

Average value of PAID orders:

```java
CriteriaQuery<Double> cq =
    cb.createQuery(Double.class);

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Expression<Double> average =
    cb.avg(
        order.<BigDecimal>get("totalAmount")
    );

cq.select(average);

cq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);
```

Per JPA, `AVG` generally returns `Double`, even when the input is `BigDecimal`.

### Monetary Averages Require a Dedicated Policy

If computing an average monetary amount with exact rounding requirements:

- Fetch `SUM(BigDecimal)` and `COUNT(Long)`.
- Divide using `BigDecimal.divide` with a defined `scale` and `RoundingMode`.
- Or use native SQL/database expressions with exact decimal rules suitable for the DBMS.

Do not automatically treat Double as a safe monetary type for accounting ledgers.

### Averages Ignore NULL

`AVG` ignores rows where the expression is NULL; the denominator is the count of non-NULL values. If business rules treat NULL as 0, apply `coalesce` before averaging, keeping in mind that doing so changes the meaning of the result.

## 14. `min/max` and `least/greatest`

Lowest and highest order amounts:

```java
CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Expression<BigDecimal> minimum =
    cb.min(order.<BigDecimal>get("totalAmount"));

Expression<BigDecimal> maximum =
    cb.max(order.<BigDecimal>get("totalAmount"));

cq.multiselect(
    minimum.alias("minAmount"),
    maximum.alias("maxAmount")
);
```

For timestamps:

```java
Expression<LocalDateTime> earliest =
    cb.least(
        order.<LocalDateTime>get("createdAt")
    );

Expression<LocalDateTime> latest =
    cb.greatest(
        order.<LocalDateTime>get("createdAt")
    );
```

Return types match the mapped property and DBMS capabilities. Here `LocalDateTime` is comparable in chronological order.

### MIN/MAX Do Not Return the Entity Holding the Value

`cb.max(order.get("totalAmount"))` returns a scalar value, not the `SalesOrder` containing it. If you need the entity, use descending ORDER BY with `setMaxResults(1)`, or a subquery to retrieve tied entities.

## 15. `groupBy`: Grouping by a Single Attribute

Report order counts by status:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Path<OrderStatus> status =
    order.get("status");

Expression<Long> orderCount =
    cb.count(order);

cq.multiselect(
    status.alias("status"),
    orderCount.alias("orderCount")
);

cq.groupBy(status);

List<Tuple> rows =
    em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    OrderStatus s =
        row.get("status", OrderStatus.class);

    Long count =
        row.get("orderCount", Long.class);
}
```

HQL equivalent:

```hql
select o.status, count(o)
from SalesOrder o
group by o.status
```

The result has one row per status **that has at least one order**. Statuses absent from the data do not automatically produce a group with count 0.

## 16. `groupBy` Multiple Attributes

Report order count and total amount by customer and status:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Path<Long> customerId =
    order.get("customer").get("id");

Path<OrderStatus> status =
    order.get("status");

Expression<Long> count =
    cb.count(order);

Expression<BigDecimal> total =
    cb.sum(
        order.<BigDecimal>get("totalAmount")
    );

cq.multiselect(
    customerId.alias("customerId"),
    status.alias("status"),
    count.alias("orderCount"),
    total.alias("totalAmount")
);

cq.groupBy(customerId, status);

cq.orderBy(
    cb.asc(customerId),
    cb.asc(status)
);
```

A group is defined by the **pair (customerId, status)**. If a customer has both PAID and CANCELLED orders, that customer appears in two report rows.

### Grouping and Projection Rules

When `GROUP BY` is used, scalar expressions in SELECT that are not inside aggregate functions generally must appear in the group key.

For example, when selecting `customerId` and `customerName`:

```java
cq.multiselect(
    customerId,
    customerName,
    cb.count(order)
);

cq.groupBy(
    customerId,
    customerName
);
```

Some DBMSs allow shortening to `GROUP BY customerId` via functional dependency, but do not rely on dialect-specific shortcuts if you want portable code.

## 17. `having`: Filtering Results After Grouping

Suppose you need customers with at least two PAID orders.

```java
CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Path<Long> customerId =
    order.get("customer").get("id");

Expression<Long> paidCount =
    cb.count(order);

cq.multiselect(
    customerId.alias("customerId"),
    paidCount.alias("paidCount")
);

cq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);

cq.groupBy(customerId);

cq.having(
    cb.ge(paidCount, 2L)
);
```

HQL equivalent:

```hql
select o.customer.id, count(o)
from SalesOrder o
where o.status = :paidStatus
group by o.customer.id
having count(o) >= 2
```

### Distinguishing WHERE and HAVING

| Stage | Criteria API | Meaning |
| --- | --- | --- |
| Row filtering | `cq.where(...)` | Which rows enter grouping |
| Grouping | `cq.groupBy(...)` | What the group key is |
| Aggregate computation | `cb.count/sum/avg(...)` | Per-group values |
| Group filtering | `cq.having(...)` | Which groups are returned |

**Never place a group total-revenue condition in WHERE.** Prior to grouping, no SUM result exists to compare against.

### Multiple HAVING Conditions

```java
List<Predicate> havingConditions =
    new ArrayList<>();

if (minimumOrders != null) {
    havingConditions.add(
        cb.ge(orderCount, minimumOrders)
    );
}

if (minimumRevenue != null) {
    havingConditions.add(
        cb.ge(revenue, minimumRevenue)
    );
}

cq.having(
    havingConditions.toArray(new Predicate[0])
);
```

If there are no group-filtering thresholds, you can skip calling `having`. If conditions were set previously, calling `having` again replaces the old HAVING list per the Criteria API; accumulate all predicates and apply them once to avoid accidental overwrites.

## 18. LEFT JOIN and Zero-Count Groups

A customer revenue report often needs to display **every customer**, including those with no PAID orders yet.

If the query starts from `SalesOrder`, customers without orders cannot appear. Start from `Customer` and use `LEFT JOIN`:

```java
CriteriaQuery<Tuple> cq =
    cb.createTupleQuery();

Root<Customer> customer =
    cq.from(Customer.class);

Join<Customer, SalesOrder> order =
    customer.join("orders", JoinType.LEFT);

Path<Long> customerId =
    customer.get("id");

Path<String> customerName =
    customer.get("displayName");

Expression<Long> orderCount =
    cb.count(order.get("id"));

cq.multiselect(
    customerId.alias("customerId"),
    customerName.alias("customerName"),
    orderCount.alias("orderCount")
);

cq.groupBy(customerId, customerName);

cq.orderBy(cb.asc(customerId));
```

With the sample data, counting **all orders** gives:

| Customer | Order Count |
| --- | ---: |
| An Phát | 3 |
| Bình Minh | 1 |
| Cửu Long | 0 |

### Why Count `order.id`?

With LEFT JOIN, a customer without Orders still produces an intermediate row containing the Customer, with NULLs on the Order side.

- `cb.count(customer)` would count that Customer row and return 1.
- `cb.count(order.get("id"))` ignores NULL IDs and returns 0.

When the goal is counting entities on the optional right side, `count(rightJoin.id)` is much clearer than `count(root)`.

## 19. Filtering in `Join.on` vs. `CriteriaQuery.where`

Suppose you want to count **only PAID orders** while still keeping customers who have zero PAID orders.

Easy mistake:

```java
Join<Customer, SalesOrder> order =
    customer.join("orders", JoinType.LEFT);

cq.where(
    cb.equal(order.get("status"), OrderStatus.PAID)
);
```

The `WHERE` condition excludes rows where `order` is NULL. Customer 3 vanishes; customers who only have non-PAID orders can also vanish.

### Correct Way: Put the Join-Side Condition in ON

```java
Join<Customer, SalesOrder> order =
    customer.join("orders", JoinType.LEFT);

order.on(
    cb.equal(order.get("status"), OrderStatus.PAID)
);
```

HQL equivalent:

```hql
select c.id, count(o.id)
from Customer c
left join c.orders o
    on o.status = :paidStatus
group by c.id
```

The query preserves Customers even without PAID orders.

| Customer | PAID Order Count |
| --- | ---: |
| An Phát | 2 |
| Bình Minh | 1 |
| Cửu Long | 0 |

### Multiple ON Conditions

Suppose you only count PAID orders within a date range:

```java
List<Predicate> joinConditions =
    new ArrayList<>();

joinConditions.add(
    cb.equal(order.get("status"), OrderStatus.PAID)
);

if (fromInclusive != null) {
    joinConditions.add(
        cb.greaterThanOrEqualTo(
            order.<LocalDateTime>get("createdAt"),
            fromInclusive
        )
    );
}

if (toExclusive != null) {
    joinConditions.add(
        cb.lessThan(
            order.<LocalDateTime>get("createdAt"),
            toExclusive
        )
    );
}

order.on(
    joinConditions.toArray(new Predicate[0])
);
```

**Be careful:** calling `order.on(...)` once after collecting all conditions avoids wiping out prior ON predicates. Subsequent `on` calls can replace earlier restrictions instead of automatically combining with AND as you might expect.

### Distinguishing Root Conditions from Join-Side Conditions

For example:

- `customer.region = :region` is a root condition → typically goes in `WHERE`.
- `order.status = PAID` and `order.createdAt` when zero-order customers must be kept → go in `ON`.
- `sum(...) >= :minimum` is a post-aggregation condition → goes in `HAVING`.

Placing predicates in the right clause is just as important as calling the right API method.

## 20. Building a Per-Customer Summary Report with a DTO

Define the DTO:

```java
package com.example.sales.dto;

import java.math.BigDecimal;

public record CustomerSalesSummary(
    Long customerId,
    String customerName,
    Long paidOrderCount,
    BigDecimal paidRevenue
) {}
```

Service query:

```java
public List<CustomerSalesSummary> loadPaidSummary() {
    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<CustomerSalesSummary> cq =
        cb.createQuery(CustomerSalesSummary.class);

    Root<Customer> customer =
        cq.from(Customer.class);

    Join<Customer, SalesOrder> order =
        customer.join("orders", JoinType.LEFT);

    order.on(
        cb.equal(order.get("status"), OrderStatus.PAID)
    );

    Path<Long> id = customer.get("id");
    Path<String> name = customer.get("displayName");

    Expression<Long> count =
        cb.count(order.get("id"));

    Expression<BigDecimal> revenue =
        cb.coalesce(
            cb.sum(
                order.<BigDecimal>get("totalAmount")
            ),
            BigDecimal.ZERO
        );

    cq.select(
        cb.construct(
            CustomerSalesSummary.class,
            id,
            name,
            count,
            revenue
        )
    );

    cq.groupBy(id, name);

    cq.orderBy(
        cb.desc(revenue),
        cb.asc(id)
    );

    return em.createQuery(cq).getResultList();
}
```

This is a complete aggregate example. Key pieces:

1. Root is `Customer` so customers without orders are retained.
2. LEFT JOIN `orders`, with the PAID condition in ON.
3. `count(order.id)` returns 0 for groups without Orders.
4. `coalesce(sum(totalAmount), ZERO)` converts NULL to 0.
5. `cb.construct` returns an unmanaged DTO.
6. `groupBy(id, name)` groups by customer.
7. `orderBy(desc(revenue), asc(id))` sorts revenue descending with an ID tie-breaker.

With the sample data:

| Customer | paidOrderCount | paidRevenue |
| --- | ---: | ---: |
| An Phát | 2 | 200 |
| Bình Minh | 1 | 50 |
| Cửu Long | 0 | 0 |

## 21. JOINs Can Corrupt SUM Calculations

A calculation is not guaranteed to be correct merely because `groupBy` and `sum` raise no syntax errors.

Suppose:

- Order#101 has totalAmount 120 and **2** OrderLines.
- Order#102 has totalAmount 80 and **1** OrderLine.

A Criteria query:

```java
Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Join<SalesOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);

Expression<BigDecimal> total =
    cb.sum(
        order.<BigDecimal>get("totalAmount")
    );

cq.multiselect(
    order.get("customer").get("id"),
    total
);

cq.groupBy(
    order.get("customer").get("id")
);
```

The JOIN multiplies Order rows by the number of OrderLines:

| Order | Line | Order total |
| --- | --- | ---: |
| 101 | L1 | 120 |
| 101 | L2 | 120 |
| 102 | L3 | 80 |

The sum becomes `120 + 120 + 80 = 320`, which is **wrong** when actual revenue is `120 + 80 = 200`.

### `countDistinct` Only Fixes Counting

```java
Expression<Long> uniqueOrders =
    cb.countDistinct(order.get("id"));
```

When counting Orders, `countDistinct` avoids counting lines repeatedly. However:

```java
cb.sum(order.<BigDecimal>get("totalAmount"))
```

still adds the amount multiple times.

### Do Not Use SUM(DISTINCT amount) as a Fix

Two different Orders can have the exact same monetary amount. DISTINCT on amount would collapse those two Orders into one value, which is still wrong.

### Design According to the Revenue Source

If revenue is already stored on `SalesOrder.totalAmount`, aggregate from `SalesOrder` and **do not join the lines collection** when unnecessary:

```java
Root<SalesOrder> order =
    cq.from(SalesOrder.class);

Expression<BigDecimal> revenue =
    cb.sum(
        order.<BigDecimal>get("totalAmount")
    );
```

If revenue must actually be computed from each OrderLine, aggregate line amounts instead:

```java
Expression<BigDecimal> lineValue =
    cb.prod(
        line.<BigDecimal>get("unitPrice"),
        cb.toBigDecimal(
            line.<Integer>get("quantity")
        )
    );

Expression<BigDecimal> revenue =
    cb.sum(lineValue);
```

Note that `unitPrice × quantity` is only accurate if business logic has no discounts, taxes, fees, price adjustments, or currency differences to account for. Always establish the **authoritative source grain** before writing aggregates.

## 22. Joining Multiple Collections Causes Cross Multiplication

Suppose an Order has:

- 3 `OrderLine` items.
- 2 `Payment` records.

Joining both collections together produces `3 × 2 = 6` intermediate rows:

```java
Join<SalesOrder, OrderLine> line =
    order.join("lines", JoinType.LEFT);

// Example assuming entity has a "payments" association.
Join<SalesOrder, Payment> payment =
    order.join("payments", JoinType.LEFT);
```

Counts and sums like `count(line.id)`, `count(payment.id)`, or `sum(line.unitPrice)` can be multiplied repeatedly.

`cb.countDistinct(line.get("id"))` and `cb.countDistinct(payment.get("id"))` help count distinct entities. For monetary SUMs, however, rethink the aggregation grain. Options include:

- Running two independent aggregate queries.
- Pre-aggregating children and joining results via derived tables/subqueries if supported by your dialect/Hibernate version.
- Using native SQL/CTEs for multi-child reports.
- Designing a dedicated summary table.

**Criteria does not automatically prevent Cartesian multiplication.** You must still reason about JOIN cardinality prior to GROUP BY.

## 23. Conditional Aggregation with Criteria CASE

A screen might simultaneously need:

- Total order count.
- PAID order count.
- CANCELLED order count.
- Revenue from PAID orders only.

If you put `WHERE status = PAID`, CANCELLED orders are excluded before aggregation and cannot be counted. You can use **CASE** inside an aggregate.

Example counting PAID orders:

```java
Expression<Long> isPaid =
    cb.<Long>selectCase()
        .when(
            cb.equal(
                order.get("status"),
                OrderStatus.PAID
            ),
            1L
        )
        .otherwise(0L);

Expression<Long> paidCount =
    cb.sum(isPaid);
```

Example PAID revenue:

```java
Expression<BigDecimal> paidAmount =
    cb.<BigDecimal>selectCase()
        .when(
            cb.equal(
                order.get("status"),
                OrderStatus.PAID
            ),
            order.<BigDecimal>get("totalAmount")
        )
        .otherwise(BigDecimal.ZERO);

Expression<BigDecimal> paidRevenue =
    cb.sum(paidAmount);
```

Place these expressions in `cq.multiselect(...)` and group by Customer. The SQL can contain `CASE WHEN ... THEN ... ELSE ... END`.

### When Is CASE Useful?

- Multiple metrics have different filter conditions in the same query.
- Rows excluded from one metric must remain available for another metric.
- Counting across multiple statuses without running multiple separate queries.

### When to Use ON?

If the entire report only examines PAID Orders while still keeping 0-order Customers, `LEFT JOIN ... ON status=PAID` is usually simpler.

If you want **multiple aggregates across different statuses** in one report, CASE is often a better fit.

Modern Hibernate HQL supports some aggregate `FILTER` syntax, but standard Criteria API lacks a portable `filter` aggregate function across all providers. CASE is the more portable choice in JPA Criteria.

## 24. `distinct(true)` vs. `countDistinct`

Criteria provides:

```java
cq.distinct(true);
```

This requests deduplicating the **SELECT result** per query semantics.

Meanwhile:

```java
cb.countDistinct(order.get("id"));
```

is an **aggregate expression counting distinct values**.

The two are not interchangeable.

### Example

If a query selects Customer entities from Customer JOIN orders, a Customer with multiple Orders can appear multiple times in intermediate relationship rows. `cq.distinct(true)` expresses the intent to return unique Customers.

However, once `SUM(order.totalAmount)` has been inflated by joining lines, `cq.distinct(true)` on the aggregated output **does not fix the SUM**.

Fix cardinality before aggregating, rather than adding an outer DISTINCT.

## 25. Static Sorting with `orderBy`

CriteriaBuilder supports:

```java
cb.asc(expression);
cb.desc(expression);
```

Example newest orders first:

```java
cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);
```

Multiple sort keys are supported. The secondary ID key stabilizes order when multiple orders share the same timestamp.

With aggregate queries:

```java
cq.orderBy(
    cb.desc(revenue),
    cb.asc(customerId)
);
```

Sorting by `SUM` or `COUNT` results is valid when the aggregate expression is in a proper GROUP BY context.

### Never Assume the Database Returns Groups in Order

A query with GROUP BY and no ORDER BY does not guarantee ordering. Never depend on "accidental" ascending order of group keys in one DBMS.

## 26. Dynamic Sorting: Security and Correctness Concerns

A client request might contain:

```json
{
  "sortBy": "paidRevenue",
  "direction": "desc"
}
```

A dangerous pattern is accepting any client string and passing it straight in:

```java
Path<?> field = customer.get(rawSortField);
cq.orderBy(cb.asc(field));
```

Even though Criteria avoids raw SQL string concatenation, resolving a path from an **arbitrary property name** can still:

- Throw runtime errors for nonexistent fields.
- Permit sorting by internal, unpublished fields.
- Trigger unintended implicit JOINs.
- Expand the API beyond its contract and cause heavy queries.
- Bypass access control.

### Using an Enum/Whitelist

```java
public enum SalesSortKey {
    CUSTOMER_NAME,
    PAID_ORDER_COUNT,
    PAID_REVENUE
}

public enum SortDirection {
    ASC,
    DESC
}

public record SalesSort(
    SalesSortKey key,
    SortDirection direction
) {}
```

The controller/parser only maps valid input values into the enum. Never treat client strings as Criteria paths directly.

## 27. Mapping Dynamic Sort Keys to Criteria Expressions

Placed after constructing `customerName`, `paidCount`, and `paidRevenue`:

```java
Expression<?> sortExpression =
    switch (sort.key()) {
        case CUSTOMER_NAME -> customerName;
        case PAID_ORDER_COUNT -> paidCount;
        case PAID_REVENUE -> paidRevenue;
    };

Order primaryOrder =
    sort.direction() == SortDirection.ASC
        ? cb.asc(sortExpression)
        : cb.desc(sortExpression);

cq.orderBy(
    primaryOrder,
    cb.asc(customerId)
);
```

Strengths:

- Each API key maps to a fixed expression controlled by code.
- Can sort by **aggregates**, not just entity fields.
- Never generates paths to arbitrary user-supplied fields.
- Includes `customerId` as a tie-breaker for deterministic ordering.

### Avoid Confusing Criteria's `Order` with an Order Entity

In the snippet above, `Order` is `jakarta.persistence.criteria.Order`, i.e., a **sorting rule**, not the `SalesOrder` entity.

If your domain class is also named `Order`, use the fully qualified name:

```java
jakarta.persistence.criteria.Order sortOrder =
    cb.desc(paidRevenue);
```

### Default When No Sort Is Provided

```java
SalesSort safeSort =
    requestedSort == null
        ? new SalesSort(
            SalesSortKey.PAID_REVENUE,
            SortDirection.DESC
        )
        : requestedSort;
```

Validate that `key` and `direction` are non-null before switching if the request can supply empty values. Never silently sort by an arbitrary field when the user sends an invalid key; either return a validation error or apply an explicit default per the API contract.

## 28. Multiple Dynamic Sort Keys

An advanced API can accept a list:

```json
{
  "sort": [
    {"key": "paidRevenue", "direction": "desc"},
    {"key": "customerName", "direction": "asc"}
  ]
}
```

When handling this:

1. Cap the maximum number of allowed sort keys, e.g., at most 3.
2. Allow only whitelisted keys.
3. Convert each key to its corresponding `Expression<?>`.
4. Build `cb.asc/desc` according to direction.
5. Always append a unique tie-breaker like Customer ID if not already included.
6. Never let clients supply native SQL fragments in sort criteria.

Conceptual code:

```java
List<jakarta.persistence.criteria.Order> orders =
    new ArrayList<>();

for (SalesSort criterion : sortCriteria) {
    Expression<?> expression =
        resolveSortExpression(
            criterion.key(),
            customerName,
            paidCount,
            paidRevenue
        );

    orders.add(
        criterion.direction() == SortDirection.ASC
            ? cb.asc(expression)
            : cb.desc(expression)
    );
}

orders.add(cb.asc(customerId));

cq.orderBy(orders);
```

Here `resolveSortExpression` is an application-defined whitelist helper, not a built-in JPA API.

### Why Is a Tie-Breaker Required?

If two customers both have revenue 200 and the request sorts only by revenue, the database may return those two rows in arbitrary order. `customerId` guarantees consistent ordering within a data snapshot, which is critical for pagination.

## 29. Sorting by Computed Expressions

Criteria allows ORDER BY on computed expressions, such as average revenue:

```java
Expression<Double> averageAmount =
    cb.avg(
        order.<BigDecimal>get("totalAmount")
    );

cq.orderBy(cb.desc(averageAmount));
```

Or grouping by region and sorting by customer count:

```java
Expression<Long> customerCount =
    cb.countDistinct(customer.get("id"));

cq.orderBy(cb.desc(customerCount));
```

**Requirement:** ORDER BY must conform to GROUP BY semantics and the SQL dialect. Never pick an ungrouped, non-aggregated scalar field to sort an aggregate query expecting the database to pick an arbitrary value.

### Case-Insensitive Name Sorting

```java
Expression<String> normalizedName =
    cb.lower(
        customer.<String>get("displayName")
    );

cq.orderBy(
    cb.asc(normalizedName),
    cb.asc(customer.get("id"))
);
```

When a query uses GROUP BY, if ORDER BY uses `lower(displayName)`, a DB might allow it because `displayName` is already in the group key; for portability, check SQL/dialects when sorting by an expression that does not appear verbatim in the group key.

Using `lower` can affect normal index usage; the DB may need a functional index or suitable collation for large reports.

## 30. Explicit NULL Ordering

When total revenue is NULL for groups without orders, NULL ordering can vary across DBMSs.

To sort by amount and treat empty groups as 0:

```java
Expression<BigDecimal> safeRevenue =
    cb.coalesce(
        cb.sum(
            order.<BigDecimal>get("totalAmount")
        ),
        BigDecimal.ZERO
    );

cq.orderBy(
    cb.desc(safeRevenue),
    cb.asc(customerId)
);
```

Normalizing NULL to 0 makes sense if the business defines "no orders" as 0 revenue. If NULL means "unknown/missing data", do not convert it to 0 automatically.

### NULLS FIRST/LAST

HQL/SQL dialects may support `NULLS FIRST` / `NULLS LAST`, while standard Criteria API lacks one uniform portable method across all providers. You can:

- Use `coalesce` when a valid business default exists.
- Use a `CASE` expression to create a NULL sort bucket.
- Use Hibernate-specific APIs or native SQL if your project needs specific NULL ordering syntax.

Bucket example:

```java
Expression<Integer> nullBucket =
    cb.<Integer>selectCase()
        .when(cb.isNull(optionalValue), 1)
        .otherwise(0);

cq.orderBy(
    cb.asc(nullBucket),
    cb.asc(optionalValue)
);
```

`optionalValue` is an expression in the query context. This places NULL values in bucket 1 after non-null values (bucket 0) when sorting ascending.

## 31. Using the Same Aggregate Expression in SELECT, HAVING, and ORDER BY

One advantage of Criteria is constructing an expression once and reusing it within the query.

```java
Expression<Long> paidCount =
    cb.count(order.get("id"));

Expression<BigDecimal> paidRevenue =
    cb.coalesce(
        cb.sum(
            order.<BigDecimal>get("totalAmount")
        ),
        BigDecimal.ZERO
    );

cq.select(
    cb.construct(
        CustomerSalesSummary.class,
        customerId,
        customerName,
        paidCount,
        paidRevenue
    )
);

cq.groupBy(customerId, customerName);

cq.having(
    cb.ge(paidRevenue, minimumRevenue)
);

cq.orderBy(
    cb.desc(paidRevenue),
    cb.asc(customerId)
);
```

There is no need to write `"sum(o.totalAmount)"` three times in HQL and worry about them drifting. However, reusing the same Expression **does not guarantee the database computes it only once**; the optimizer and generated SQL determine the execution plan.

## 32. Dynamic Group Filters with `having`

A report request may contain:

```java
public record SalesReportFilter(
    String region,
    LocalDateTime fromInclusive,
    LocalDateTime toExclusive,
    Long minimumPaidOrders,
    BigDecimal minimumRevenue
) {}
```

In the query:

```java
List<Predicate> havingFilters =
    new ArrayList<>();

if (filter.minimumPaidOrders() != null) {
    havingFilters.add(
        cb.ge(
            paidCount,
            filter.minimumPaidOrders()
        )
    );
}

if (filter.minimumRevenue() != null) {
    havingFilters.add(
        cb.ge(
            paidRevenue,
            filter.minimumRevenue()
        )
    );
}

if (!havingFilters.isEmpty()) {
    cq.having(
        havingFilters.toArray(new Predicate[0])
    );
}
```

Meanwhile:

```java
if (filter.region() != null) {
    rootConditions.add(
        cb.equal(
            customer.get("region"),
            filter.region()
        )
    );
}
```

belongs in `WHERE` because the Customer's region is a condition on each root row.

Order time-window conditions should go in `order.on(...)` if the report must keep customers with 0 orders in the period.

### Do Not Put Conditions in WHERE Just Because It Is Easier to Code

If you move `order.createdAt >= from` into `cq.where`, Customers who have Orders outside the reporting period—but none inside it—may be completely dropped instead of appearing with an order count of 0.

This is a **semantic** bug, not merely a performance issue.

## 33. Complete Dynamic Report Service Example

Define sorting types:

```java
public enum SalesSortKey {
    CUSTOMER_NAME,
    PAID_ORDER_COUNT,
    PAID_REVENUE
}

public enum SortDirection {
    ASC,
    DESC
}

public record SalesSort(
    SalesSortKey key,
    SortDirection direction
) {}
```

DTO:

```java
public record CustomerSalesSummary(
    Long customerId,
    String customerName,
    Long paidOrderCount,
    BigDecimal paidRevenue
) {}
```

Service method:

```java
@Transactional(readOnly = true)
public List<CustomerSalesSummary> searchSales(
        SalesReportFilter filter,
        SalesSort sort,
        int offset,
        int limit) {

    if (offset < 0 || limit <= 0 || limit > 200) {
        throw new IllegalArgumentException(
            "Invalid pagination"
        );
    }

    if (sort == null ||
            sort.key() == null ||
            sort.direction() == null) {
        throw new IllegalArgumentException(
            "Invalid sort"
        );
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<CustomerSalesSummary> cq =
        cb.createQuery(CustomerSalesSummary.class);

    Root<Customer> customer =
        cq.from(Customer.class);

    Join<Customer, SalesOrder> order =
        customer.join("orders", JoinType.LEFT);

    // Put Order conditions in ON to preserve 0-order Customers.
    List<Predicate> orderOn = new ArrayList<>();
    orderOn.add(
        cb.equal(order.get("status"), OrderStatus.PAID)
    );

    if (filter.fromInclusive() != null) {
        orderOn.add(
            cb.greaterThanOrEqualTo(
                order.<LocalDateTime>get("createdAt"),
                filter.fromInclusive()
            )
        );
    }

    if (filter.toExclusive() != null) {
        orderOn.add(
            cb.lessThan(
                order.<LocalDateTime>get("createdAt"),
                filter.toExclusive()
            )
        );
    }

    order.on(orderOn.toArray(new Predicate[0]));

    Path<Long> id = customer.get("id");
    Path<String> name = customer.get("displayName");

    Expression<Long> paidCount =
        cb.count(order.get("id"));

    Expression<BigDecimal> paidRevenue =
        cb.coalesce(
            cb.sum(
                order.<BigDecimal>get("totalAmount")
            ),
            BigDecimal.ZERO
        );

    cq.select(
        cb.construct(
            CustomerSalesSummary.class,
            id,
            name,
            paidCount,
            paidRevenue
        )
    );

    List<Predicate> where = new ArrayList<>();

    if (filter.region() != null &&
            !filter.region().isBlank()) {
        where.add(
            cb.equal(
                customer.get("region"),
                filter.region()
            )
        );
    }

    cq.where(where.toArray(new Predicate[0]));
    cq.groupBy(id, name);

    List<Predicate> having = new ArrayList<>();

    if (filter.minimumPaidOrders() != null) {
        having.add(
            cb.ge(
                paidCount,
                filter.minimumPaidOrders()
            )
        );
    }

    if (filter.minimumRevenue() != null) {
        having.add(
            cb.ge(
                paidRevenue,
                filter.minimumRevenue()
            )
        );
    }

    if (!having.isEmpty()) {
        cq.having(having.toArray(new Predicate[0]));
    }

    Expression<?> sortExpression =
        switch (sort.key()) {
            case CUSTOMER_NAME -> name;
            case PAID_ORDER_COUNT -> paidCount;
            case PAID_REVENUE -> paidRevenue;
        };

    jakarta.persistence.criteria.Order primary =
        sort.direction() == SortDirection.ASC
            ? cb.asc(sortExpression)
            : cb.desc(sortExpression);

    cq.orderBy(primary, cb.asc(id));

    return em.createQuery(cq)
        .setFirstResult(offset)
        .setMaxResults(limit)
        .getResultList();
}
```

The method assumes `EntityManager em` is injected into the service, e.g. via `@PersistenceContext`. The presented models, DTOs, enums, and imports belong in appropriate packages.

### What This Service Guarantees

- Returns DTOs rather than an entity graph.
- Aggregates only PAID orders within the selected time window.
- Retains Customers with no matching orders at count 0 and revenue 0.
- Filters region in WHERE.
- Filters count/revenue thresholds in HAVING.
- Sorts against a whitelist of built expressions.
- Caps `limit` at 200 to prevent oversized results.
- Includes a Customer ID tie-breaker.

### What This Service Does Not Yet Address

- Does not check if `filter` is null; callers must provide a valid filter or the service must handle a default.
- Does not add tenant/authorization predicates; multi-tenant apps must include them.
- Does not compute total group count for `Page`-style pagination.
- Does not handle timezone conversion from user dates to `LocalDateTime`.
- Does not solve multi-request consistency when data changes.
- Does not prove optimal indexes/query plans on the production database.

Those concerns belong to real-world application/report design, not things Criteria handles automatically.

## 34. Counting Total Groups When Paginating

Paginating aggregate queries differs from paginating ordinary entities.

For example, a query returns one row **per Customer**:

```text
Customer 1 -> revenue 200
Customer 2 -> revenue 50
Customer 3 -> revenue 0
```

`cb.count(order)` is the Order count, **not** the total number of Customer groups.

### When Grouping Solely by Customer ID

Without complex HAVING conditions, you can count Customers matching the root filter:

```java
CriteriaQuery<Long> countCq =
    cb.createQuery(Long.class);

Root<Customer> customer =
    countCq.from(Customer.class);

countCq.select(cb.count(customer));

if (region != null) {
    countCq.where(
        cb.equal(customer.get("region"), region)
    );
}

Long totalGroups =
    em.createQuery(countCq).getSingleResult();
```

This is right when **each Customer forms one group** and no HAVING clause drops any groups. If the report uses `minimumPaidOrders` or `minimumRevenue`, groups must be counted **after HAVING**.

### HAVING Makes Group Counting More Complex

If you only need the number of groups with at least one PAID Order:

```java
CriteriaQuery<Long> countCq =
    cb.createQuery(Long.class);

Root<SalesOrder> order =
    countCq.from(SalesOrder.class);

countCq.select(
    cb.countDistinct(
        order.get("customer").get("id")
    )
);

countCq.where(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);
```

However, this is **not equivalent** to HAVING minimum total revenue. To count groups matching HAVING, you can:

- Use a dedicated count query with equivalent logic.
- Use a subquery/derived table if supported by your Hibernate version/dialect.
- Use native SQL over a grouped subquery when needed.
- When group counts are small and allowed, fetch grouped results and count in Java—but avoid this for large datasets.
- Use a snapshot/materialized view when complex aggregate queries run frequently.

Never mechanically replace `having sum(...) >= ...` with `countDistinct(customer.id)`.

## 35. Offset Pagination on Groups

```java
TypedQuery<CustomerSalesSummary> query =
    em.createQuery(cq);

query.setFirstResult(pageIndex * pageSize);
query.setMaxResults(pageSize);

List<CustomerSalesSummary> rows =
    query.getResultList();
```

Pagination applies to the **grouped results**, not the raw Order rows. Still, the database normally has to process the input set, JOINs, GROUP BY, and ORDER BY before returning a page.

### Overflow Trap

If `pageIndex` and `pageSize` are large, integer multiplication can overflow:

```java
int offset = pageIndex * pageSize;
```

Validate values, compute offset using `long`, and ensure it fits within the `setFirstResult(int)` API range:

```java
long offsetLong = (long) pageIndex * pageSize;

if (offsetLong > Integer.MAX_VALUE) {
    throw new IllegalArgumentException(
        "Offset too large"
    );
}

query.setFirstResult((int) offsetLong);
```

### Keyset Pagination

For large group sets sorted deterministically by `revenue DESC, customerId ASC`, you can consider keyset pagination on the pair (`revenue`, `customerId`). However:

- Continuation predicates based on the `SUM` aggregate may need to be placed in HAVING.
- Data changing between page fetches can cause keyset pagination to lose snapshot consistency.
- Very large group queries may still have to compute aggregates for many groups.
- Tie-handling semantics when multiple groups share the same revenue must be explicitly defined.

Keyset pagination is not a free improvement; adopt it when workload and data demonstrate clear benefit.

## 36. Criteria with Spring Data JPA Specifications

Spring Data JPA has the `Specification<T>` abstraction for building dynamic Predicates:

```java
Specification<SalesOrder> spec =
    (root, query, cb) ->
        cb.equal(
            root.get("status"),
            OrderStatus.PAID
        );
```

Specifications can be combined conditionally. This fits ordinary entity filtering well.

### Specifications Do Not Automatically Build Aggregate Projections

`JpaSpecificationExecutor.findAll(spec)` primarily serves entity queries and entity-based pagination. It **does not automatically turn any Specification into a GROUP BY report returning a DTO**.

If you need an aggregate query:

- Use a custom repository with EntityManager/CriteriaQuery.
- Reuse pure Predicate-building helpers where appropriate.
- Intentionally construct `CriteriaQuery<Dto>`, `groupBy`, `having`, and `orderBy`.
- Build a matching count query if pagination metadata is required.

### Do Not Blindly Reuse Specifications with Query Side Effects

A Specification might mutate `query.orderBy(...)`, `fetch(...)`, or `distinct(...)` in addition to returning a Predicate. Reusing it on an aggregate/count CriteriaQuery can make those mutations invalid or harmful.

It is far cleaner to separate a pure `Predicate`-creating helper taking root and CriteriaBuilder, letting the aggregate query own projection, grouping, and ordering.

## 37. Static Metamodel: Reducing Property-Name Mistakes

String-based Criteria:

```java
root.get("createdAt");
```

still relies on string property names; if a field is renamed without updating the string, errors can surface at runtime.

JPA Static Metamodel can help:

```java
root.get(SalesOrder_.createdAt);
root.get(SalesOrder_.totalAmount);
```

`SalesOrder_` is a metamodel class generated by an annotation processor from the entity model, not a class JPA auto-generates at runtime in every project out of the box.

### Example

```java
Path<LocalDateTime> createdAt =
    root.get(SalesOrder_.createdAt);

Path<BigDecimal> amount =
    root.get(SalesOrder_.totalAmount);

Predicate fromPredicate =
    cb.greaterThanOrEqualTo(
        createdAt,
        fromInclusive
    );
```

Benefits:

- Better type inference support.
- Property refactoring catches errors at compile time.
- Fewer field-name typos.
- IDE autocomplete helps with verbose Criteria code.

Limitations: the metamodel only improves type/property safety; it does not catch wrong JOIN cardinality, wrong HAVING clauses, or slow queries.

## 38. Criteria Parameters Instead of Concatenating Dynamic Values

Criteria allows parameter expressions:

```java
ParameterExpression<OrderStatus> statusParam =
    cb.parameter(
        OrderStatus.class,
        "status"
    );

cq.where(
    cb.equal(
        order.get("status"),
        statusParam
    )
);

TypedQuery<SalesOrder> query =
    em.createQuery(cq);

query.setParameter(
    "status",
    OrderStatus.PAID
);
```

This example assumes `cq` is a previously created `CriteriaQuery<SalesOrder>` and `order` is its root.

In many cases, `cb.equal(path, value)` is also bound safely by the provider; `ParameterExpression` is useful when you want a named parameter and want to reuse the expression within a query.

### You Cannot Bind a Field Name as a Value

```java
cb.parameter(String.class, "sortField")
```

cannot turn a parameter's contents into a path/column identifier. Dynamic ORDER BY must pick expressions from a whitelist.

### Avoid Mixing Data and Structure

- **Values** such as status, timestamps, minTotal → parameters.
- **Structure** such as sort fields, direction, join types, aggregate functions → code selecting from a valid set.

This keeps the query builder both safe and testable.

## 39. Grouping by Day, Month, and Database Functions

Monthly reports may need grouping by the year and month of `createdAt`.

HQL has convenient date/time functions, whereas standard Criteria lacks one uniform API for every DBMS/version date-extraction function.

You can use `CriteriaBuilder.function`:

```java
Expression<Integer> year =
    cb.function(
        "year",
        Integer.class,
        order.get("createdAt")
    );

Expression<Integer> month =
    cb.function(
        "month",
        Integer.class,
        order.get("createdAt")
    );

cq.multiselect(
    year.alias("year"),
    month.alias("month"),
    cb.count(order).alias("orderCount")
);

cq.groupBy(year, month);
cq.orderBy(cb.asc(year), cb.asc(month));
```

**Warning:** function names, result types, and generated SQL depend on Hibernate's function registry, version, and dialect. Do not assume `year` or `month` works on every provider/database.

### Do Not Group by Month Without Year

January 2025 and January 2026 must be two distinct groups when reporting by year-month periods. Grouping only by `month` merges them together.

### Timezone

If the application stores UTC and users view revenue by local day, `year/month(createdAt)` directly in the database may not match the business timezone. Define timezone conversion, range boundaries, and bucket construction consistently. `LocalDateTime` and `Instant` have different semantics.

### Optimizing with Bucket Columns

For very large reports, you can store a normalized reporting day/month key (if business rules and schema permit) or use a materialized view. That reduces per-row function evaluation and can aid indexing. Do not add denormalized buckets without a measured need.

## 40. Grouping by CASE and Dynamic Buckets

Beyond grouping by existing fields, Criteria can group by a CASE expression.

For example, bucketing customers by total revenue requires aggregating at the customer level first; you cannot place `sum(...)` directly inside every CASE expression used in GROUP BY at the same query level across all SQL dialects.

However, bucketing individual Orders by amount is a valid row-level operation:

```java
Expression<String> amountBand =
    cb.<String>selectCase()
        .when(
            cb.ge(
                order.<BigDecimal>get("totalAmount"),
                new BigDecimal("1000")
            ),
            "LARGE"
        )
        .when(
            cb.ge(
                order.<BigDecimal>get("totalAmount"),
                new BigDecimal("100")
            ),
            "MEDIUM"
        )
        .otherwise("SMALL");

cq.multiselect(
    amountBand.alias("band"),
    cb.count(order).alias("count")
);

cq.groupBy(amountBand);
```

This creates custom groupings using expressions.

### CASE Branch Order Matters

With amount = 1,500, both ≥ 1,000 and ≥ 100 are true, and the first matching CASE branch wins. Order branches carefully according to the classification policy.

### Dynamic Thresholds

Thresholds 100 and 1,000 can come from configuration or validated parameters. You do not have to hardcode values if users are allowed to adjust them. Still, when bucket structures vary per request, bound the maximum number of groups and presentation format to avoid producing unreadable reports.

## 41. Criteria Subqueries for Aggregate Conditions

Sometimes you need to **return entities** that satisfy an aggregate condition.

For example, find customers with more than 2 PAID orders:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer =
    cq.from(Customer.class);

Subquery<Long> sq =
    cq.subquery(Long.class);

Root<SalesOrder> order =
    sq.from(SalesOrder.class);

sq.select(cb.count(order));

sq.where(
    cb.equal(
        order.get("customer"),
        customer
    ),
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);

cq.select(customer);

cq.where(
    cb.gt(sq, 2L)
);
```

This is a **correlated aggregate subquery**. For each Customer in the outer query, the subquery counts that Customer's PAID Orders.

### When Are Subqueries Helpful?

- The outer query needs to return entities rather than grouped DTOs.
- The aggregate is used solely as a filter on entities.
- You want to avoid a JOIN multiplying outer result entities.
- You need to compare a value against an aggregate of a related set.

Do not conclude subqueries are always faster than GROUP BY. The optimizer, indexes, and cardinality decide the execution plan.

## 42. Criteria GROUP BY and Actual SQL

Criteria:

```java
Root<Customer> customer =
    cq.from(Customer.class);

Join<Customer, SalesOrder> order =
    customer.join("orders", JoinType.LEFT);

order.on(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    )
);

cq.multiselect(
    customer.get("id"),
    cb.count(order.get("id"))
);

cq.groupBy(customer.get("id"));
```

Illustrative SQL:

```sql
SELECT
    c.id,
    COUNT(o.id)
FROM customers c
LEFT JOIN sales_orders o
  ON o.customer_id = c.id
 AND o.status = ?
GROUP BY c.id;
```

Hibernate generates SQL based on entity mappings, dialect, and the query tree. Actual SQL may differ in field order or aliases, while semantics must correspond.

### Enabling SQL Logging

With Hibernate 6/Spring Boot, in development:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Enabling bind logging at TRACE can expose PII and sensitive data. Use it only in controlled environments, mask where necessary, and turn it off after diagnosing.

### When SQL Differs from Expectations

Check:

- Was `LEFT` effectively turned into INNER by WHERE?
- Does GROUP BY contain all expected expressions?
- Is a collection JOIN multiplying rows before aggregation?
- Is `SUM` summing over entities multiplied across rows?
- Does `ORDER BY` use valid aggregate expressions?
- Does the query include the proper tenant/authorization predicates?

Do not judge by Java Criteria line count; inspect the SQL and results on test data.

## 43. Performance of Aggregate Criteria Queries

Criteria does not optimize SQL better than HQL on its own. Two equivalent queries generally produce similar execution plans if the generated SQL is similar.

Contributing factors:

- Rows passing WHERE and ON.
- Number of JOINs and their cardinality.
- Number of distinct groups.
- `COUNT(DISTINCT)` and complex SUM/AVG expressions.
- GROUP BY over functions/expressions.
- Sorting by aggregates.
- DB indexes and statistics.
- Page size/offset returned.
- Concurrency and snapshot/isolation.

### Filter as Early as Is Semantically Valid

For a monthly PAID report, conditions in ON/WHERE matching proper semantics reduce the Order rows needing aggregation. However, never push an ON condition into WHERE just to "filter early" if doing so drops 0-order Customers.

### Using EXPLAIN

Workflow:

1. Capture the SQL Hibernate generates.
2. Supply safe sample bind values.
3. Run `EXPLAIN`/`EXPLAIN ANALYZE` in the target DBMS.
4. Inspect scans, joins, hash/sort aggregates, temporary memory, and indexes.
5. Test index additions or query rewrites.
6. Compare on representative workloads/volumes.

A Criteria query with few lines of code does not guarantee minimal SQL or low IO.

### Projection Reduces ORM Work

DTO projections typically avoid materializing full entities and dirty checking; still, if SQL joins millions of rows before GROUP BY, the bottleneck is likely in the database rather than the JVM.

## 44. Indexes and Grouping

Suppose a query has:

```sql
WHERE o.status = 'PAID'
  AND o.created_at >= ?
  AND o.created_at < ?
GROUP BY o.customer_id
```

An index might involve `status`, `created_at`, and `customer_id`. Optimal column order depends on:

- Selectivity of status.
- Width of the time range.
- Number of customers.
- Whether joining to customers is needed.
- Database engine and index type.
- Data distribution.

Never claim one index column order is optimal across all systems. Use query plans and realistic benchmarks.

### Sorting by SUM Can Be Expensive

`ORDER BY SUM(amount) DESC` typically requires aggregating all groups before sorting. An index on `amount` will not necessarily let the query avoid aggregation/sorting work. For periodically updated dashboards on large datasets, consider summary tables or materialized views with a clear refresh strategy.

## 45. Pagination and Data Consistency

If data changes between two page fetches, groups can shift positions because revenue changes.

For example:

- Page 1 fetches top 20 Customers at 10:00.
- A new Order is paid at 10:01.
- Page 2 runs against new data, and a Customer moves into the top 20.

Even when ORDER BY has a tie-breaker, offset pagination can duplicate or skip groups when the underlying dataset mutates.

Solutions depend on requirements:

- Accept live data and document the UI behavior.
- Pin reporting to a cutoff timestamp.
- Use appropriate transaction isolation when consistency across multiple SELECTs is required.
- Store report results in a snapshot table and paginate over the snapshot.
- Consider keyset pagination with stable criteria, though aggregates can still change over time.

`@Transactional(readOnly=true)` does not automatically guarantee identical snapshots across every isolation level/database.

## 46. Multi-Tenancy and Authorization in Criteria Reports

Aggregate reports can still leak data.

Suppose both Customer and SalesOrder have a `tenantId` property in a shared-schema model. A query must carry the appropriate tenant predicate:

```java
Predicate tenantFilter =
    cb.equal(
        customer.get("tenantId"),
        tenantIdFromSecurityContext
    );
```

`tenantIdFromSecurityContext` must come from an authenticated context—never trust an arbitrary tenant ID sent by the client.

In models where Orders belong to tenants, you may also need to enforce tenant on the association join:

```java
order.on(
    cb.equal(
        order.get("status"),
        OrderStatus.PAID
    ),
    cb.equal(
        order.get("tenantId"),
        tenantIdFromSecurityContext
    )
);
```

Exact predicates depend on the schema and multi-tenancy strategy. If using database/schema-per-tenant or Hibernate tenant discriminators, filtering mechanics may differ.

### Do Not Omit the Tenant Filter from the Count Query

If the data query is tenant-filtered while the group-count query omits the tenant filter, pagination metadata will be wrong and can leak the scale of another tenant's data.

### Projections Are Not Exempt from Authorization

Returning only COUNT/SUM instead of individual entities does not mean the results are safe to expose. Authorization also applies to aggregates and small-count groups.

## 47. Building Dynamic Queries Without Breaking Semantics on Reuse

A common pitfall when extracting helpers:

```java
Predicate buildStatusPredicate(
    Root<SalesOrder> root,
    CriteriaBuilder cb,
    OrderStatus status
) {
    return cb.equal(root.get("status"), status);
}
```

This helper ties its output to a specific query's Root. You must not build a `Predicate` from CriteriaQuery A's Root and insert it into CriteriaQuery B expecting the provider to accept it. Each query needs expressions bound to its own root/joins.

### Reuse **Logic**, Never Predicate Instances

Write helpers accepting the current Root/Join/CriteriaBuilder:

```java
Predicate statusIs(
    Path<OrderStatus> statusPath,
    CriteriaBuilder cb,
    OrderStatus status
) {
    return cb.equal(statusPath, status);
}
```

When constructing another query, invoke the helper with that query's path.

### Group Count and Data Query Must Share Semantics

Do not merely copy a few Predicates from the data query. Ensure:

- Same tenant scope.
- Same root filters.
- Same ON filters if 0-count groups are preserved.
- Same GROUP BY keys.
- Same HAVING thresholds.
- Same NULL/COALESCE policy.

A helper can encapsulate **filtering rules**, but should not arbitrarily copy/patch Criteria trees across queries.

## 48. Common Mistakes

### Mistake 1: Assuming Criteria Projections Always Return Entities

`Tuple`, `Object[]`, DTOs/records, and scalars are distinct result types from managed entities.

**Fix:** align `CriteriaQuery<T>` and `select/construct` with the result contract.

### Mistake 2: Using `Object[]` and Miscasting COUNT

`COUNT` returns `Long` per JPQL, not `Integer`.

**Fix:** use Tuple aliases or typed DTOs with type `Long`.

### Mistake 3: DTO Constructor Mismatches the Projection

Parameter count, order, or types do not match the constructor.

**Fix:** verify the record/class constructor matches expression types before execution.

### Mistake 4: Using `where(cb.ge(sum, ...))`

SUM is an aggregate and belongs in HAVING.

**Fix:** `cq.groupBy(...); cq.having(cb.ge(sum, threshold));`.

### Mistake 5: Selecting a Scalar Not in GROUP BY

The query may be invalid or dialect-dependent.

**Fix:** include scalar grouping expressions in `groupBy` or aggregate them meaningfully.

### Mistake 6: Starting from Order and Losing 0-Order Customers

Without an Order row, that Customer is absent from the FROM set.

**Fix:** root on Customer with LEFT JOIN orders when empty groups must be kept.

### Mistake 7: Filtering Order Status in WHERE After LEFT JOIN

NULL Order rows are eliminated and 0-count groups vanish.

**Fix:** place the Order predicate in `Join.on`.

### Mistake 8: Using `count(customer)` to Count Orders

LEFT JOIN produces one Customer row even when there are no Orders.

**Fix:** `cb.count(order.get("id"))`.

### Mistake 9: SUM Inflated by Joining OrderLine

An Order with multiple lines repeats its amount.

**Fix:** aggregate at the proper entity grain or compute from lines per business logic.

### Mistake 10: Using `sum(distinct amount)` to Deduplicate

Two Orders with identical amounts get counted only once.

**Fix:** design aggregates properly by ID/source grain instead of blindly adding DISTINCT.

### Mistake 11: Calling `cq.having` or `cq.where` Multiple Times and Losing Conditions

Calls replace restrictions rather than automatically accumulating.

**Fix:** collect a `List<Predicate>` and apply once.

### Mistake 12: Calling `join.on` Multiple Times Expecting AND

New ON restrictions can replace earlier ones.

**Fix:** build all ON Predicates and apply once.

### Mistake 13: Passing Client Field Names Directly to `root.get`

Can expose out-of-contract fields or throw runtime errors.

**Fix:** use an enum/whitelist mapped to defined Expressions.

### Mistake 14: Sorting Only by an Aggregate Without a Tie-Breaker

Groups with equal SUM/COUNT have nondeterministic ordering.

**Fix:** add `cb.asc(customerId)` or a unique key.

### Mistake 15: Confusing `criteria.Order` with an Order Entity

Identical simple class names cause import collisions.

**Fix:** use `jakarta.persistence.criteria.Order` or name domain entities distinctively.

### Mistake 16: Using `distinct(true)` to Fix a Broken SUM

Outer result DISTINCT does not fix amounts multiplied in the join before GROUP BY.

**Fix:** fix JOIN cardinality and aggregate source.

### Mistake 17: Computing totalElements Using Order Count

A Customer-grouped report needs the number of Customer groups, not total Orders.

**Fix:** use a group-counting query matching GROUP BY/HAVING semantics.

### Mistake 18: Applying a Specification with Fetch/Order to a Count Query

Fetch joins, ordering, or distinct on an entity query can be invalid on a scalar count query.

**Fix:** reuse pure Predicate helpers and design data and count queries separately.

### Mistake 19: Using Non-Portable Date Functions

Function names and return types vary by dialect and Hibernate version.

**Fix:** verify on the real DB or use native SQL/reporting bucket columns.

### Mistake 20: Assuming AVG(BigDecimal) Always Returns BigDecimal

`AVG` in JPA typically returns `Double`.

**Fix:** define types and rounding policies suited to business rules.

### Mistake 21: Forgetting to Handle Empty SUM

`SUM` can return null, causing NPEs or unexpected DTO values.

**Fix:** use `coalesce` or normalize in the application layer.

### Mistake 22: Paginating Groups Without Deterministic ORDER BY

Pages can show duplicate or missing groups when order is indeterminate.

**Fix:** use ORDER BY and a tie-breaker; consider snapshots if data changes.

### Mistake 23: Not Validating Pagination Limits

Clients can request millions of rows or huge offsets.

**Fix:** validate page size/offset and enforce SLA bounds.

### Mistake 24: Omitting Tenant Filters in Aggregate Reports

Scalar queries can still leak another tenant's revenue or counts.

**Fix:** enforce authorization/tenant scope in every data and count query.

### Mistake 25: "Optimizing" by Loading Entities and Streaming in Java

Loads tens of thousands of rows and unnecessary object graphs.

**Fix:** use database aggregates/DTO projections when statistics are needed.

### Mistake 26: Assuming Criteria Is Always Faster Than HQL

Criteria and HQL can generate identical SQL; performance rests on the SQL plan and data.

**Fix:** inspect SQL, run EXPLAIN, and measure workloads.

## 49. Practice Exercises

### Exercise 1: Return a Simple Projection

Requirement: return ID, status, and total amount of all Orders using Tuple.

Hint:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> o = cq.from(SalesOrder.class);

cq.multiselect(
    o.get("id").alias("id"),
    o.get("status").alias("status"),
    o.get("totalAmount").alias("total")
);
```

Verify `tuple.get("total", BigDecimal.class)` returns the expected type.

### Exercise 2: Return an Unmanaged DTO

Use `cb.construct(OrderRow.class, ...)` instead of Tuple. Explain why modifying a field on the DTO does not cause Hibernate to flush an UPDATE.

### Exercise 3: Count PAID Orders

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<SalesOrder> o = cq.from(SalesOrder.class);

cq.select(cb.count(o));

cq.where(
    cb.equal(o.get("status"), OrderStatus.PAID)
);
```

Compare against sample data: 3.

### Exercise 4: Sum PAID Order Amounts

```java
CriteriaQuery<BigDecimal> cq =
    cb.createQuery(BigDecimal.class);

Root<SalesOrder> o = cq.from(SalesOrder.class);

cq.select(
    cb.sum(o.<BigDecimal>get("totalAmount"))
);

cq.where(
    cb.equal(o.get("status"), OrderStatus.PAID)
);
```

Compare against sample data: 250.

### Exercise 5: Group by Status

Use `cb.count` and `cq.groupBy(order.get("status"))`. Explain why a status with zero Orders does not appear automatically with count 0.

### Exercise 6: Customers with 2 or More PAID Orders

Root `SalesOrder`, WHERE status PAID, GROUP BY customer ID, HAVING count ≥ 2. Expect only Customer 1.

### Exercise 7: All Customers Including Zero Orders

Root `Customer`, LEFT JOIN orders, `count(order.id)`, GROUP BY Customer ID/name. Expect Customer 3 with count 0.

### Exercise 8: Count Only PAID While Retaining Customer 3

Place `status = PAID` in `order.on`, not WHERE. Compare the results of both approaches.

### Exercise 9: Analyze Multiplication Error from JOIN

Try joining SalesOrder with lines and summing `totalAmount`, then compare with summing without the join. Explain why `countDistinct(order.id)` fixes COUNT but not SUM.

### Exercise 10: Dynamic Sorting by Enum

Create `SalesSortKey` with NAME, ORDER_COUNT, REVENUE. Use a switch to pick the Expression, build `cb.asc/desc`, and tie-break by Customer ID.

### Exercise 11: Dynamic HAVING

Add optional `minimumPaidOrders` and `minimumRevenue`. Collect Predicates into a list and call `cq.having(...)` once.

### Exercise 12: Group Counting for Pagination

For a query without HAVING, count Customers using the same root filters. Add a minimum revenue HAVING clause and explain why counting Customers directly is no longer sufficient.

### Exercise 13: Conditional Aggregation

Build a single query counting both PAID and CANCELLED using `cb.selectCase` inside `cb.sum`, without filtering status in WHERE.

### Exercise 14: Static Metamodel

Replace `order.get("createdAt")` with `order.get(SalesOrder_.createdAt)`. Verify the project has an annotation processor generating the metamodel.

### Exercise 15: Inspect SQL and Performance

Enable SQL logging on sufficiently large test data, inspect JOIN/GROUP BY/ORDER BY, and run EXPLAIN. Check indexes and row counts before concluding a query is optimal.

## 50. Self-Check Questions

**1. How does projection differ from entity selection?**

Projection selects only needed scalars/fields/DTOs without necessarily materializing managed entities; entity selection returns entities inside the Persistence Context.

**2. Should you use `Tuple` or a DTO?**

Tuple is handy for multi-scalar results and prototyping; DTOs/records are better for stable typed contracts across layers.

**3. What does `cb.construct` require?**

The target class must have a constructor matching the count, order, and types of the selected expressions.

**4. What type does `cb.count` return?**

`Expression<Long>` per JPA; the Java result is `Long`.

**5. What type does `cb.avg` normally return?**

`Expression<Double>`, even when the input is `BigDecimal`.

**6. What can SUM return over a set with no values?**

NULL; use coalesce or Java handling if business rules default to 0.

**7. How does `cq.where` differ from `cq.having`?**

WHERE filters rows before GROUP BY; HAVING filters groups based on aggregate results.

**8. Why must scalar expressions in SELECT be accounted for in GROUP BY?**

A group can have multiple values for a scalar not in the group key, making the query indeterminate or non-portable.

**9. Why does Customer root + LEFT JOIN preserve customers without orders?**

LEFT JOIN preserves left-side Customer rows even when no matching Order row exists.

**10. Why does `count(order.id)` give 0 for a Customer with no Orders?**

The Order side has a NULL ID on the LEFT JOIN placeholder row; `COUNT(expression)` skips NULLs.

**11. Why can an Order condition in WHERE break a LEFT JOIN?**

NULL Order rows fail the condition, dropping 0-order Customers.

**12. Should you use ON for a PAID-only filter in a report that preserves zero counts?**

Yes, place the condition in `Join.on` or use conditional aggregates per design.

**13. Why can SUM(Order.totalAmount) be wrong after JOINing OrderLine?**

Each Order is repeated per line, adding its amount multiple times.

**14. Does `countDistinct(order.id)` fix all row-multiplication bugs?**

No. It fixes Order counts, not SUMs over duplicated Order fields.

**15. How does `cq.distinct(true)` differ from `cb.countDistinct(...)`?**

One requests distinct rows in the query result; the other is an aggregate counting distinct values.

**16. How should client-driven dynamic sorting be designed?**

Whitelist/enum mapping to specific Expressions; never pass raw client property names as arbitrary paths.

**17. Why do you need a tie-breaker when ordering by an aggregate?**

Multiple groups can share the same sum/count, so a unique key is needed for deterministic ordering.

**18. Can you sort by `cb.sum(...)`?**

Yes, when valid in an aggregate/GROUP BY query; reuse the constructed SUM Expression.

**19. If the data query has HAVING, is a count query that only counts Customers accurate?**

No, if HAVING filters out groups; the count query must preserve grouping and threshold semantics.

**20. What problem does the static metamodel solve?**

Reduces typo-prone property strings and improves type inference/refactoring in Criteria; it does not fix JOIN/GROUP BY logic.

**21. Is `CriteriaBuilder.function` portable?**

Not completely; function names, return types, and SQL depend on provider/dialect.

**22. Does `@Transactional(readOnly=true)` guarantee multi-query reports share the same snapshot?**

Not automatically; it depends on transaction isolation and the DBMS.

**23. Does an aggregate DTO need to fetch-join entire associations?**

No. DTOs select the needed scalars; fetch-joining an entity graph loads excess data and multiplies rows.

**24. Does Criteria always generate faster SQL than HQL?**

No. Equivalent queries can produce identical SQL; evaluate with EXPLAIN/metrics.

**25. Why must tenant filters be applied in COUNT/SUM reports?**

Because aggregates can still leak another tenant's data and skew summary scope.

**26. Why compute aggregates in the database instead of loading all entities into Java?**

Database aggregation typically reduces data transfer, object materialization, and memory usage when only statistics are needed.

## 51. Practical Cheat Sheet

| Need | Criteria API |
| --- | --- |
| Select one scalar | `cq.select(path)` |
| Select multiple scalars | `cq.multiselect(...)` |
| Return Tuple | `cb.createTupleQuery()` |
| Return DTO/record | `cb.construct(Dto.class, ...)` |
| COUNT | `cb.count(expr)` |
| COUNT DISTINCT | `cb.countDistinct(expr)` |
| SUM | `cb.sum(expr)` |
| AVG | `cb.avg(expr)` |
| Numeric MIN/MAX | `cb.min(expr)` / `cb.max(expr)` |
| Temporal/string MIN/MAX | `cb.least(expr)` / `cb.greatest(expr)` |
| Group | `cq.groupBy(exprs...)` |
| Filter rows before grouping | `cq.where(predicates...)` |
| Filter groups | `cq.having(predicates...)` |
| LEFT JOIN | `root.join("relation", JoinType.LEFT)` |
| Join condition | `join.on(predicates...)` |
| CASE | `cb.selectCase()` |
| Fallback for NULL | `cb.coalesce(expr, fallback)` |
| Asc/desc sort | `cb.asc(expr)` / `cb.desc(expr)` |
| Multi-key sort | `cq.orderBy(orderList)` |
| Return single page | `setFirstResult` + `setMaxResults` |
| Typed parameter | `cb.parameter(...)` |
| Typed path | Static metamodel `Entity_` |

## 52. Key Principles to Remember

- **Projection determines returned data:** use `Tuple` when flexibility is needed, DTOs/records when stable typed contracts are needed.
- **Aggregates are created with CriteriaBuilder:** COUNT, SUM, AVG, MIN, MAX, and DISTINCT have specific result types and NULL rules.
- **`WHERE`, `GROUP BY`, and `HAVING` are three distinct stages:** never place group SUM conditions in WHERE.
- **Start from the right root:** reports keeping Customers with 0 Orders must start from Customer and LEFT JOIN Order.
- **Use `Join.on` for join-side conditions** when groups with no right-side matches must be retained.
- **Count child entities by non-NULL ID**, e.g., `count(order.id)`, so LEFT JOIN returns 0 for childless groups.
- **Check cardinality before SUM:** collection JOINs can multiply Orders and inflate monetary totals.
- **Dynamic sorting must pass through an enum/whitelist** mapping to valid Expressions; never access raw client-supplied properties.
- **Add a unique tie-breaker** so ORDER BY and pagination are stable within a snapshot.
- **Counting groups differs from counting input rows;** HAVING requires carefully designed count queries.
- **Static metamodel improves type safety**, but does not replace the developer's semantic reasoning.
- **Criteria does not automatically optimize SQL;** inspect generated SQL, execution plans, indexes, and real data.
- **Tenancy, authorization, timezones, and consistency** are business requirements that must be enforced in every query/report.
- **Do not load huge entity graphs when only summaries are needed:** database-level projections are usually more economical.

The strength of the Criteria API lies not in replacing every HQL string with more lines of Java, but in **building a structured query from valid selections**. When projection, GROUP BY, HAVING, and ORDER BY are built over the same typed expressions, you can expand filters and sorting to match product requirements while maintaining control over correctness, safety, and the cost of the SQL executed by Hibernate.
