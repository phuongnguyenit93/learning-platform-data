# Aggregating Data with COUNT, SUM, AVG, MIN, and MAX in JPQL

In Java Persistence API (JPA) applications, not every query needs to load entire entities and iterate over them in Java. Questions such as "how many orders are there?", "what is each customer's revenue?", "what is the average order value?", or "when was the most recent order placed?" should usually be computed in the **database** using **aggregate functions**.

JPQL (*Jakarta Persistence Query Language*) supports five foundational aggregate functions:

- **`COUNT`** — counts the number of elements/results that satisfy the condition.
- **`SUM`** — computes the sum of numeric values.
- **`AVG`** — computes the arithmetic mean of numeric values.
- **`MIN`** — finds the smallest value according to the appropriate comparison order.
- **`MAX`** — finds the largest value.

The difference from SQL is that JPQL queries **entities and persistent attributes** of the Java model. For example:

```jpql
select count(o)
from SalesOrder o
where o.status = :status
```

`SalesOrder` is the entity name, `o.status` is an attribute of the entity; the provider maps them to physical tables/columns and executes the appropriate SQL. Do not use table names like `sales_order` or column names like `order_status` directly in a JPQL query just because the database uses those names.

This lesson belongs to the **Advanced JPQL** chapter of the *Data Persistence Relational Access ORM JPA* module. Beyond the syntax of each function, we will analyze **Java return types of results**, **NULL values**, **empty groups**, **JOIN row duplication**, **GROUP BY/HAVING**, **DTO projection**, **subqueries**, **paginating aggregated results**, and how to avoid miscalculating sums when combining multiple relationships.

## 1. Why Aggregate in the Database Instead of Reading Entities and Computing in Java?

A naive approach:

```java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o",
    SalesOrder.class
).getResultList();

long count = orders.size();

BigDecimal total = orders.stream()
    .map(SalesOrder::getTotalAmount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

With a few elements, this approach is easy to understand. However, when the table has millions of orders:

1. The database may have to return a huge number of rows and columns over the network.
2. The JPA provider has to instantiate entity instances, apply mappings, and maintain the persistence context.
3. Heap memory grows with the number of loaded entities.
4. The application has to iterate and compute instead of leveraging the query optimizer.
5. If lazy associations are accessed during iteration, many additional queries (*N+1*) can be triggered.

An aggregate query:

```java
Long count = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
).getSingleResult();

BigDecimal total = em.createQuery(
    "select sum(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

The database usually returns only **a single result value** for each ungrouped aggregate query. There is no need to materialize every `SalesOrder` just to get a count or a sum.

**Note:** This is a typical benefit, not a guarantee that every aggregate query is fast. `COUNT(DISTINCT ...)`, joins across many tables, or unindexed filtering can still be expensive. Optimization must be based on actual SQL, query plans, and real data.

## 2. Running Practice Model: Customer, SalesOrder, OrderLine

Suppose a store has:

- `Customer` — customer.
- `SalesOrder` — a customer's sales order.
- `OrderLine` — a line item belonging to an order.
- `OrderStatus` — order status.

Diagram:

```text
+-------------------+          +--------------------+
| Customer          |          | SalesOrder         |
|-------------------|          |--------------------|
| id                | 1      N | id                 |
| customerName      |<---------| customer           |
| email             |          | orderNumber        |
| orders            |          | status             |
+-------------------+          | totalAmount        |
                               | discountAmount?    |
                               | placedAt           |
                               | lines              |
                               +--------------------+
                                           | 1
                                           |
                                           | N
                                +---------------------+
                                | OrderLine           |
                                |---------------------|
                                | id                  |
                                | order               |
                                | productSku          |
                                | quantity            |
                                | unitPrice           |
                                +---------------------+
```

### 2.1. Customer Entity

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
    private String customerName;

    @Column(nullable = false, unique = true)
    private String email;

    @OneToMany(mappedBy = "customer")
    private List<SalesOrder> orders = new ArrayList<>();

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getCustomerName() {
        return customerName;
    }
}
```

### 2.2. Enum and SalesOrder Entity

```java
package com.example.shop.persistence;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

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

    @Column(name = "order_no", nullable = false, unique = true)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", precision = 18, scale = 2,
            nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "discount_amount", precision = 18, scale = 2)
    private BigDecimal discountAmount;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

### 2.3. OrderLine Entity

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "sales_order_line")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", precision = 18, scale = 2,
            nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }
}
```

Here:

- `SalesOrder` is the **entity name** used in JPQL.
- `sales_order` is the **table name** used in SQL.
- `o.totalAmount` is a Java **persistent attribute**; the SQL column is `total_amount`.
- `o.customer` is the association to Customer, rather than manually writing `customer_id`.
- `o.lines` is a collection of OrderLine items, which can increase the row count when joined.

### 2.4. Sample Data for Manual Calculation and Verification

Suppose the database contains:

**Customer**

| ID | Customer |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

**SalesOrder**

| ID | Customer ID | Status | totalAmount | discountAmount |
|---:|---:|---|---:|---:|
| 101 | 1 | PAID | 100.00 | 10.00 |
| 102 | 1 | PAID | 200.00 | NULL |
| 103 | 1 | NEW | 150.00 | 0.00 |
| 104 | 2 | PAID | 200.00 | 20.00 |

Customer Chi does not have any orders yet. Suppose each order has the following number of order lines:

| Order ID | Number of OrderLines |
|---:|---:|
| 101 | 2 |
| 102 | 1 |
| 103 | 2 |
| 104 | 3 |

Expected results when computing on **SalesOrder, without joining lines**:

- Total number of orders: **4**.
- Number of `PAID` orders: **3**.
- Total `totalAmount` across all orders: **650.00**.
- Total `totalAmount` of `PAID` orders: **500.00**.
- Average value across all orders: **162.5**.
- Min/Max `totalAmount`: **100.00 / 200.00**.
- Number of orders for An/Bình/Chi: **3 / 1 / 0**.
- Order sum for An/Bình/Chi: **450.00 / 200.00 / NULL** when using `LEFT JOIN` and `SUM` has no values for Chi.
- Number of OrderLine rows across all orders: **8**, while the number of orders is still **4**.

These values will make the pitfalls regarding `NULL`, empty groups, and row multiplication from JOINs clear.

## 3. COUNT: Counting Entities or Non-NULL Values

The simplest query:

```jpql
select count(o)
from SalesOrder o
```

Execution:

```java
Long orderCount = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
).getSingleResult();
```

`COUNT` in standard JPQL returns **`Long`**. Do not declare `Integer.class` just because the table has few rows, and do not cast to `int` without controlling for overflow.

### 3.1. COUNT(entity variable)

```jpql
select count(o)
from SalesOrder o
where o.status = :status
```

`COUNT(o)` counts the occurrences of entity `o` in the logical result of the query after FROM/JOIN/WHERE. If the query does not join a collection that duplicates orders, that is the number of matching orders.

Java:

```java
Long paidCount = em.createQuery(
    """
    select count(o)
    from SalesOrder o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.getSingleResult();
```

With the sample data: `paidCount == 3L`.

### 3.2. COUNT(attribute) Ignores NULL

```jpql
select count(o.discountAmount)
from SalesOrder o
```

This query **does not count all SalesOrder entities**. It counts those rows where `discountAmount` is **not NULL**.

According to the sample data:

- `COUNT(o)` = 4.
- `COUNT(o.discountAmount)` = 3 because one order has discountAmount = NULL.
- `discountAmount = 0.00` is still counted, because 0 is **not NULL**.

That is the difference between "having no value" and "having a value equal to zero".

### 3.3. COUNT(*) in SQL and COUNT(o) in JPQL

In SQL it is common to write:

```sql
SELECT COUNT(*)
FROM sales_order;
```

When expressing this in entity-oriented JPQL, the clear and portable approach is:

```jpql
select count(o)
from SalesOrder o
```

Do not mechanically copy `SELECT COUNT(*) FROM sales_order` into `EntityManager.createQuery`. Use entity names and expression forms supported by your project's JPQL/JPA version.

### 3.4. COUNT with WHERE

For example, counting paid orders within a half-open time interval:

```jpql
select count(o)
from SalesOrder o
where o.status = :status
  and o.placedAt >= :startInclusive
  and o.placedAt < :endExclusive
```

`Instant` should be bound with `Instant`:

```java
Long count = em.createQuery(
    """
    select count(o) from SalesOrder o
    where o.status = :status
      and o.placedAt >= :start
      and o.placedAt < :end
    """,
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.setParameter("start", startInstant)
.setParameter("end", endInstant)
.getSingleResult();
```

A half-open condition avoids overlap when two adjacent time intervals share a boundary.

### 3.5. COUNT(DISTINCT ...)

Suppose you want to count **the number of customers who have placed at least one order**, not the number of orders:

```jpql
select count(distinct c.id)
from SalesOrder o
join o.customer c
```

With the sample data, the result is 2: An and Bình. Chi has no orders, so she does not appear in the `SalesOrder o` source.

`DISTINCT` applies before counting, based on the selected expression values.

If you want to count the number of distinct `totalAmount` values:

```jpql
select count(distinct o.totalAmount)
from SalesOrder o
```

The sample data has 100, 150, 200 => result is **3**, even though there are 4 orders. Two different orders with the same value 200 contribute only one **distinct value**.

Do not use `COUNT(DISTINCT ...)` out of habit without determining: **do you want to count entities, join rows, or distinct values?**

## 4. SUM: Summing Numeric Data

`SUM` is commonly used for revenue, quantity, weight, or points.

```jpql
select sum(o.totalAmount)
from SalesOrder o
```

Java:

```java
BigDecimal total = em.createQuery(
    "select sum(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

With the sample data: `650.00`.

### 4.1. Conditional SUM

Sum only paid orders:

```jpql
select sum(o.totalAmount)
from SalesOrder o
where o.status = :paidStatus
```

Java:

```java
BigDecimal paidRevenue = em.createQuery(
    """
    select sum(o.totalAmount)
    from SalesOrder o
    where o.status = :paidStatus
    """,
    BigDecimal.class
)
.setParameter("paidStatus", OrderStatus.PAID)
.getSingleResult();
```

With the sample data: 100 + 200 + 200 = **500.00**.

**Important business note:** `SUM(totalAmount)` of PAID orders is not necessarily "accounting revenue". You may need to exclude refunded orders, handle shipping fees, discounts, taxes, timezones, currencies, and payment settlement. The SUM function performs addition on the filtered data; it does not inherently understand the business's definition of revenue.

### 4.2. SUM Ignores NULL

```jpql
select sum(o.discountAmount)
from SalesOrder o
```

With the sample data: 10 + 0 + 20 = **30.00**; NULL values are ignored.

If all `discountAmount` values are NULL or no orders match, `SUM` returns `null`, rather than defaulting to `BigDecimal.ZERO`.

### 4.3. SUM(DISTINCT ...) Does Not Deduplicate Orders

```jpql
select sum(distinct o.totalAmount)
from SalesOrder o
```

With amounts 100, 200, 150, 200, the query adds only **100 + 150 + 200 = 450** because the two 200 values are treated as duplicates **by value**.

This is **not** a way to fix a JOIN bug that duplicates a SalesOrder! Two valid orders with the same monetary amount are two separate transactions and usually both must contribute to the total.

**Warning:** `SUM(DISTINCT amount)` is only correct when the business genuinely needs to add each **distinct amount value once**. It is not equivalent to "add each entity once".

### 4.4. SUM and Numeric Types

If the attribute is `BigDecimal`, expect the `SUM` result to be `BigDecimal` according to JPQL type rules. If the attribute is `int`/`Integer`/`long`/`Long`, the sum result for standard integral types is `Long`. If `BigInteger`, the sum is `BigInteger`; for `float`/`double`, it is typically `Double`.

Full details are in the type table in a later section. Do not assume every SUM returns Double or all numeric aggregates return BigDecimal.

### 4.5. Can You Do SUM(quantity * unitPrice)?

Some providers support aggregating over arithmetic expressions, such as a variant like `sum(i.quantity * i.unitPrice)`. However, when aiming for **portable JPQL**, note that traditional JPA aggregate `SUM` grammar focuses on a **state-valued path expression** — a mapped numeric attribute — and support for arithmetic expressions directly inside aggregates varies across versions/providers.

A maintainable approach if line totals are calculated frequently:

- Have a validly stored/mapped `lineTotal` attribute and use `sum(i.lineTotal)`.
- Design a native SQL/Criteria query or compute in a way explicitly supported by your provider if dynamic expressions are needed.
- If `lineTotal` is stored redundantly, consistency with `quantity` and `unitPrice` must be protected.
- Do not assume `sum(i.quantity * i.unitPrice)` will run identically across every JPA implementation.

The main learning point of this lesson remains `SUM` over persistent numeric attributes.

## 5. AVG: Arithmetic Mean and the Double Return Type

Syntax:

```jpql
select avg(o.totalAmount)
from SalesOrder o
```

Java:

```java
Double average = em.createQuery(
    "select avg(o.totalAmount) from SalesOrder o",
    Double.class
).getSingleResult();
```

With the sample data: sum 650 divided by 4 = **162.5**.

### 5.1. Why Does AVG(BigDecimal) Return Double?

According to JPQL aggregate type rules, **`AVG` returns `Double`**, even when the input attribute is a numeric type like `BigDecimal`. Therefore, expecting the following type is not portable:

```java
// Do not assume AVG on BigDecimal returns BigDecimal.
BigDecimal avg = em.createQuery(
    "select avg(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

A DTO constructor containing `avg(o.totalAmount)` should also declare the corresponding field as `Double`, unless the query/provider performs an appropriate explicit type conversion.

### 5.2. AVG Excludes NULL Values

Example:

```jpql
select avg(o.discountAmount)
from SalesOrder o
```

The values are 10.00, NULL, 0.00, 20.00. The average is:

```text
(10.00 + 0.00 + 20.00) / 3 = 10.0
```

The denominator is **the number of non-NULL values**, not the total of 4 orders.

That is why `AVG(nullableField)` is not equivalent to `SUM(nullableField) / COUNT(allEntities)`.

### 5.3. Finance and AVG Precision

`Double` uses binary floating-point representation, which cannot represent every monetary decimal number exactly. If the result is an **average monetary amount** that needs rounding according to accounting rules, consider:

1. Querying `SUM(o.totalAmount)` to receive `BigDecimal`.
2. Querying `COUNT(o.totalAmount)` to receive `Long`.
3. Using `BigDecimal.divide` with a business-defined scale/rounding mode.

Example:

```java
BigDecimal sum = ...; // SUM on BigDecimal.
Long count = ...;     // COUNT non-null field.

BigDecimal averageMoney = count == 0L
    ? null
    : sum.divide(
        BigDecimal.valueOf(count),
        2,
        RoundingMode.HALF_UP
    );
```

`RoundingMode` comes from `java.math`. This is a **BigDecimal averaging strategy** in Java when the business needs controlled rounding; it does not change the standard `AVG` contract returning Double.

Both SUM and COUNT can be fetched in **one query** to reduce database round-trips:

```jpql
select sum(o.totalAmount), count(o.totalAmount)
from SalesOrder o
where o.status = :status
```

The result contains `BigDecimal` and `Long` in a single `Object[]` row or an appropriate DTO.

### 5.4. AVG(DISTINCT amount)

```jpql
select avg(distinct o.totalAmount)
from SalesOrder o
```

This is the average of **distinct amount levels**, not the average of all orders. Two orders with the same amount will contribute only one price level to the distinct set.

Use this only when that is the semantics the business requires.

## 6. MIN and MAX: Smallest, Largest

Syntax:

```jpql
select min(o.totalAmount)
from SalesOrder o
```

```jpql
select max(o.totalAmount)
from SalesOrder o
```

Java:

```java
BigDecimal minAmount = em.createQuery(
    "select min(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();

BigDecimal maxAmount = em.createQuery(
    "select max(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

With the sample data: min = **100.00**, max = **200.00**.

### 6.1. MIN/MAX of Temporal Values

Besides numbers, attributes with comparable types are also commonly used with MIN/MAX:

```jpql
select min(o.placedAt), max(o.placedAt)
from SalesOrder o
```

This returns the **earliest** and **latest** order placement timestamps, not Order entities.

If `placedAt` is mapped from `Instant` in a supporting Jakarta Persistence/provider version, the result is typically read as the corresponding Java type. Ensure the system/JPA version has proper temporal mapping, and use a consistent timezone/clock per business rules.

### 6.2. MIN/MAX Return Values, Not the Entity Itself

The query:

```jpql
select max(o.totalAmount)
from SalesOrder o
```

returns the largest monetary amount, **not** the `SalesOrder` with that amount.

If you need the entity with the largest amount, you can use a subquery:

```jpql
select o
from SalesOrder o
where o.totalAmount = (
    select max(o2.totalAmount)
    from SalesOrder o2
)
```

This approach can return **multiple SalesOrder entities** if they tie for the maximum, such as two orders with amount 200.00.

If you only need a single order based on a secondary criterion, use `ORDER BY` and `setMaxResults(1)`:

```java
List<SalesOrder> top = em.createQuery(
    """
    select o
    from SalesOrder o
    order by o.totalAmount desc, o.id asc
    """,
    SalesOrder.class
)
.setMaxResults(1)
.getResultList();
```

Two different strategies:

- `MAX` + subquery returns **every entity reaching the extreme value**.
- `ORDER BY ...` + limit returns **one element chosen according to a stable order**.

### 6.3. MIN/MAX Ignore NULL

`MIN(o.discountAmount)` and `MAX(o.discountAmount)` ignore NULL values. With 10, NULL, 0, 20:

- Min discountAmount = 0.00.
- Max discountAmount = 20.00.

If all values are NULL, both MIN and MAX return `null`.

### 6.4. MIN/MAX on String and Comparison Order

Certain string/orderable types can be used with MIN/MAX when supported by JPA/provider for the data type and comparison semantics. However, alphabetical order depends on **collation** and the database. For Vietnamese customer names, do not assume `MIN(customerName)` is the "first name in Vietnamese alphabetical order" if the collation has not been verified.

When requirements involve natural language, accents/case, Unicode normalization, or business sorting, choose collation/sorting mechanisms intentionally.

## 7. Java Return Types of the Five Aggregate Functions

A common cause of runtime errors is declaring the wrong `TypedQuery<T>` or DTO constructor parameter types.

| JPQL Expression | Input Attribute Type | Typical Expected Standard Result Type |
|---|---|---|
| `count(o)` | Suitable entity/expression | `Long` |
| `count(o.discountAmount)` | Nullable `BigDecimal` | `Long` |
| `sum(o.quantity)` | `int`/`Integer` | `Long` |
| `sum(o.longQuantity)` | `long`/`Long` | `Long` |
| `sum(o.bigCount)` | `BigInteger` | `BigInteger` |
| `sum(o.totalAmount)` | `BigDecimal` | `BigDecimal` |
| `sum(o.doubleAmount)` | `double`/`Double` or `float` | `Double` |
| `avg(o.totalAmount)` | Suitable numeric types | `Double` |
| `min(o.totalAmount)` | `BigDecimal` | `BigDecimal` |
| `max(o.totalAmount)` | `BigDecimal` | `BigDecimal` |
| `min(o.placedAt)` | Appropriately mapped temporal type | Matching Java type of the attribute |
| `max(o.placedAt)` | Appropriately mapped temporal type | Matching Java type of the attribute |

`MIN` and `MAX` return a value whose type corresponds to the input state-valued path expression, within the range of supported attribute types.

### 7.1. Why Doesn't SUM(int) Return Integer?

A quantity column having individual values within the `int` range does not mean the **sum** of millions of rows also fits in the `int` range. JPA chooses `Long` for SUM of standard integral types to provide a wider representation range.

Still, `Long` has limits. For very large volumes, evaluate database numeric precision and use appropriate numeric types/schemas/queries; do not treat `Long` as infinite.

### 7.2. Do Not Cast Arbitrarily from Object

Dangerous example:

```java
Object result = em.createQuery(
    "select avg(o.totalAmount) from SalesOrder o"
).getSingleResult();

BigDecimal average = (BigDecimal) result; // May throw ClassCastException.
```

Instead, use:

```java
Double average = em.createQuery(
    "select avg(o.totalAmount) from SalesOrder o",
    Double.class
).getSingleResult();
```

If a provider/driver returns something different due to an extension or native query, handle it based on the actual contract. With standard JPQL, choose types according to the aggregate rules before writing DTOs.

## 8. Aggregate NULL Rules: A Crucial Point

In SQL and JPQL, `NULL` is not synonymous with 0. Aggregate functions follow specific rules.

| Function | Non-NULL values | Empty set or all values NULL |
|---|---|---|
| `COUNT(expression)` | Counts non-NULL values | **`0L`** |
| `COUNT(entity)` | Counts entity occurrences in the result | **`0L`** |
| `SUM(expression)` | Sum of non-NULL values | **`null`** |
| `AVG(expression)` | Average of non-NULL values | **`null`** |
| `MIN(expression)` | Smallest non-NULL value | **`null`** |
| `MAX(expression)` | Largest non-NULL value | **`null`** |

### 8.1. Example with No CANCELLED Orders

Suppose the sample data has no `CANCELLED` orders yet.

```java
Long count = em.createQuery(
    """
    select count(o)
    from SalesOrder o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", OrderStatus.CANCELLED)
.getSingleResult();

BigDecimal sum = em.createQuery(
    """
    select sum(o.totalAmount)
    from SalesOrder o
    where o.status = :status
    """,
    BigDecimal.class
)
.setParameter("status", OrderStatus.CANCELLED)
.getSingleResult();
```

Result:

```text
count = 0
sum   = null
```

`SUM` does not return 0 by default when there is no data. You must decide whether **"no data" should be presented as 0 or not**.

### 8.2. COALESCE When the Business Wants to Display 0

You can use `COALESCE` in JPQL:

```jpql
select coalesce(sum(o.totalAmount), :zero)
from SalesOrder o
where o.status = :status
```

Bind `:zero` as `BigDecimal.ZERO` to express the exact desired type:

```java
BigDecimal total = em.createQuery(
    """
    select coalesce(sum(o.totalAmount), :zero)
    from SalesOrder o
    where o.status = :status
    """,
    BigDecimal.class
)
.setParameter("zero", BigDecimal.ZERO)
.setParameter("status", OrderStatus.CANCELLED)
.getSingleResult();
```

`COALESCE` returns the first non-NULL value. Depending on the provider/DB, type inference for complex expressions or numeric literals can vary, so bind the exact type and test the query in a real environment.

In many cases, handling it in Java is also clear:

```java
BigDecimal safeTotal =
    total != null ? total : BigDecimal.ZERO;
```

However, if a metric distinguishes "no measurement data yet" from "measured as 0", **do not automatically convert NULL to 0** as it may distort the analytical meaning.

### 8.3. AVG and Avoiding Division by Zero

If using a manual calculation strategy:

```java
BigDecimal sum = ...;
Long count = ...;
```

handle `count == 0` before calling `sum.divide(...)`. Do not use `BigDecimal.ZERO` as a divisor or assume `SUM` is always non-NULL.

## 9. Aggregates Without GROUP BY: A Single Group

The query:

```jpql
select count(o), sum(o.totalAmount), avg(o.totalAmount)
from SalesOrder o
where o.status = :status
```

aggregates **all rows matching the condition into one logical group**.

If no rows match, an aggregate query without GROUP BY still produces **one aggregate row** in the typical case:

```text
COUNT = 0
SUM   = null
AVG   = null
```

You can retrieve it with `getSingleResult()`:

```java
Object[] row = em.createQuery(
    """
    select count(o), sum(o.totalAmount), avg(o.totalAmount)
    from SalesOrder o
    where o.status = :status
    """,
    Object[].class
)
.setParameter("status", OrderStatus.CANCELLED)
.getSingleResult();

Long count = (Long) row[0];
BigDecimal sum = (BigDecimal) row[1];
Double avg = (Double) row[2];
```

This differs from a `SELECT o` query with no results: `getSingleResult()` on a regular entity query throws `NoResultException`.

### 9.1. Aggregate Query with GROUP BY When No Groups Exist

```jpql
select o.status, count(o)
from SalesOrder o
where o.status = :status
group by o.status
```

If no orders match `status`, this query has **zero groups**, so `getResultList()` returns an empty list. No synthetic `(CANCELLED, 0)` row is created.

Rules to remember:

- **Global aggregate, no GROUP BY:** typically one result row containing aggregates; COUNT can be 0.
- **GROUP BY:** one result row per existing group; if there are no groups, there are no result rows.
- **LEFT JOIN from a parent set:** can produce groups for parents without children (next section), because the parent source still supplies rows.

## 10. GROUP BY: Aggregating by Group

If you want the count and total amount **by order status**:

```jpql
select
    o.status,
    count(o),
    sum(o.totalAmount)
from SalesOrder o
group by o.status
```

With the sample data, logical result:

| Status | COUNT(o) | SUM(o.totalAmount) |
|---|---:|---:|
| PAID | 3 | 500.00 |
| NEW | 1 | 150.00 |

There is no `CANCELLED` row because no such group exists in the data.

### 10.1. Rule for Attributes Not Inside Aggregates

A query such as:

```jpql
select o.status, o.orderNumber, count(o)
from SalesOrder o
group by o.status
```

is not a portable way to pick an arbitrary `orderNumber` per group: `orderNumber` is neither aggregated nor in GROUP BY. Some databases relax this based on functional dependencies, but you should not rely on that when writing standard JPQL.

The right approach is to select:

- Only `o.status` and the aggregates.
- Or add the necessary non-aggregate attributes to GROUP BY if the grouping semantics fit.
- Or create a subquery/DTO or another query if a representative entity for the group is needed.

### 10.2. GROUP BY Multiple Attributes

Aggregating by customer and status:

```jpql
select
    c.id,
    c.customerName,
    o.status,
    count(o),
    sum(o.totalAmount)
from SalesOrder o
join o.customer c
group by c.id, c.customerName, o.status
```

Groups can be:

```text
An, PAID -> count 2, sum 300.00
An, NEW  -> count 1, sum 150.00
Bình, PAID -> count 1, sum 200.00
```

Customer Chi has no orders yet and does not appear because the query starts from `SalesOrder o` and uses INNER JOIN.

### 10.3. GROUP BY Entity Instead of Fields

Some JPQL allows GROUP BY on an entity variable within specific limits, but support levels and entities having eager/Lob/serialized persistent fields can make the query complex or less portable.

When you only need ID and name, the clear approach is:

```jpql
group by c.id, c.customerName
```

and return a corresponding scalar DTO, rather than selecting the entire `c` entity when managed objects are not genuinely needed.

### 10.4. ORDER BY Aggregated Results

```jpql
select o.status, count(o)
from SalesOrder o
group by o.status
order by count(o) desc
```

This sorts the **groups** by order count descending. If multiple groups have the same count and you want a stable order, add another criterion:

```jpql
order by count(o) desc, o.status asc
```

The ORDER BY clause must still be valid under JPQL and the query's expressions/grouping.

## 11. HAVING: Filtering After Grouping

Question: "which customers have at least two orders?"

```jpql
select
    c.id,
    c.customerName,
    count(o)
from Customer c
join c.orders o
group by c.id, c.customerName
having count(o) >= :minimumOrders
```

Bind:

```java
List<Object[]> rows = em.createQuery(
    """
    select c.id, c.customerName, count(o)
    from Customer c
    join c.orders o
    group by c.id, c.customerName
    having count(o) >= :minimumOrders
    """,
    Object[].class
)
.setParameter("minimumOrders", 2L)
.getResultList();
```

According to the sample data, only customer An has at least 2 orders.

### 11.1. WHERE vs HAVING

| Clause | What does it filter? | Example |
|---|---|---|
| `WHERE` | Rows/associations **before grouping** | Take only PAID orders |
| `GROUP BY` | Splits remaining rows into groups | Group by Customer |
| `HAVING` | Groups **after aggregation** | Only groups with COUNT >= 2 |

Example "customers with at least two **PAID** orders":

```jpql
select c.id, c.customerName, count(o)
from Customer c
join c.orders o
where o.status = :paidStatus
group by c.id, c.customerName
having count(o) >= 2
```

`WHERE` filters out NEW orders before COUNT. Customer An has two PAID orders left and qualifies. Bình has one PAID order and does not qualify.

Conversely, if you use `HAVING count(o) >= 2` without WHERE status, you are finding customers with at least two orders of **any status**, a different goal.

### 11.2. HAVING with SUM

Find customers whose paid orders total at least 250:

```jpql
select c.id, c.customerName, sum(o.totalAmount)
from SalesOrder o
join o.customer c
where o.status = :paidStatus
group by c.id, c.customerName
having sum(o.totalAmount) >= :minimumRevenue
```

Bind `minimumRevenue` as `BigDecimal`:

```java
.setParameter("paidStatus", OrderStatus.PAID)
.setParameter("minimumRevenue", new BigDecimal("250.00"))
```

Do not coerce monetary values to Double just because you see an aggregate operation.

### 11.3. Do Not Use Aggregates in WHERE at the Same Query Level

```jpql
-- Invalid semantics using aggregate in WHERE:
select c.id, count(o)
from Customer c join c.orders o
where count(o) >= 2
group by c.id
```

Fix with `HAVING`:

```jpql
select c.id, count(o)
from Customer c join c.orders o
group by c.id
having count(o) >= 2
```

If you need to filter by an aggregate from an independent subquery, use an appropriate subquery in WHERE (see the subquery section).

## 12. LEFT JOIN: Customers Without Orders Must Still Appear

A CRM report often needs to display every customer, including those who have never placed an order.

If you write:

```jpql
select c.id, c.customerName, count(o)
from Customer c
join c.orders o
group by c.id, c.customerName
```

`JOIN` defaults to INNER JOIN. Customer Chi has no orders and therefore **does not appear**.

Use `LEFT JOIN`:

```jpql
select c.id, c.customerName, count(o)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

Result:

| Customer | COUNT(o) |
|---|---:|
| An | 3 |
| Bình | 1 |
| Chi | 0 |

### 12.1. COUNT(o) Differs from COUNT(c) in LEFT JOIN

For customer Chi, LEFT JOIN still retains one joined row on the `Customer c` side, while `o` is NULL.

Therefore:

```jpql
select c.id, count(o), count(c)
from Customer c
left join c.orders o
group by c.id
```

For Chi, `COUNT(o) = 0`, whereas `COUNT(c) = 1` per joined-row semantics.

If the goal is to count orders, use **`count(o)`** or a non-null Order attribute such as `count(o.id)`, not `count(c)`.

If a Customer has 3 Orders, after joining `count(c)` can be 3, not "one customer". A parent record can appear multiple times in the joined result.

### 12.2. SUM for a Customer Without Orders Is NULL

```jpql
select c.id, c.customerName, count(o), sum(o.totalAmount)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

For Chi:

```text
COUNT(o)           = 0
SUM(o.totalAmount) = null
```

If the dashboard wants to display `0.00`, you can use `COALESCE` or convert `null` in the DTO mapper. What needs to be decided is whether "having no orders" is interpreted as "0 revenue" in the context of the report.

## 13. The LEFT JOIN + WHERE Trap: Turning into an INNER JOIN Effect

Suppose you want to count **PAID orders for all Customers**, including those with no PAID orders yet.

An easy-to-write query that misses the goal:

```jpql
select c.id, c.customerName, count(o)
from Customer c
left join c.orders o
where o.status = :paidStatus
group by c.id, c.customerName
```

Because `WHERE o.status = PAID` eliminates joined rows where `o = NULL` or the order is not PAID, customer Chi is dropped from the result. This query only keeps customers with at least one PAID order.

One approach uses **association JOIN ... ON**:

```jpql
select c.id, c.customerName, count(o)
from Customer c
left join c.orders o on o.status = :paidStatus
group by c.id, c.customerName
```

With providers supporting JPQL `JOIN ... ON` in the corresponding version, the status filter sits **inside the join**, so Customer is preserved even without PAID orders.

Result:

| Customer | COUNT(PAID order) |
|---|---:|
| An | 2 |
| Bình | 1 |
| Chi | 0 |

You can choose another subquery/correlated query design if compatibility with older versions is needed.

**Rule of thumb:** With `LEFT JOIN`, a condition in `ON` vs `WHERE` is not equivalent when you want to preserve parents that have no matching children.

## 14. JOIN Duplicating Rows: The Double-Counting Money Trap

This is the most critical bug when using aggregates with a one-to-many model.

Suppose a `SalesOrder` has multiple `OrderLine` items. The query:

```jpql
select sum(o.totalAmount)
from SalesOrder o
join o.lines i
```

**is no longer guaranteed to return the correct total order amount.** Because each order is repeated once per line in the joined rows.

According to the sample data:

| Order | totalAmount | Number of lines | totalAmount contributed to SUM after JOIN |
|---:|---:|---:|---:|
| 101 | 100.00 | 2 | 200.00 |
| 102 | 200.00 | 1 | 200.00 |
| 103 | 150.00 | 2 | 300.00 |
| 104 | 200.00 | 3 | 600.00 |
| **Total** | **650.00** | **8** | **1300.00 (wrong target)** |

`SUM(o.totalAmount)` after joining lines sums **the order amount per join row**, not once per order.

### 14.1. Counting Orders with a JOIN Can Also Be Wrong

```jpql
select count(o)
from SalesOrder o
join o.lines i
```

With the sample data and assuming all orders have lines, the logical result is **8** instead of **4**.

If you want to count orders **that have at least one line**, use:

```jpql
select count(distinct o)
from SalesOrder o
join o.lines i
```

With the sample data: 4.

Or omit the JOIN altogether if just counting all SalesOrders:

```jpql
select count(o)
from SalesOrder o
```

### 14.2. Do Not Fix a Wrong SUM with SUM(DISTINCT amount)

A common incorrect fix:

```jpql
select sum(distinct o.totalAmount)
from SalesOrder o
join o.lines i
```

This does not deduplicate by **order ID**, but by **monetary value**. If two different orders both have amount 200, only one 200 is added. The result can be **450.00**, still wrong compared to 650.00.

Rules:

- `COUNT(DISTINCT o)` can count distinct Order entities.
- `SUM(DISTINCT o.totalAmount)` sums **distinct monetary amounts**.
- There is no simple equivalence that SUM DISTINCT amount = SUM by entity identity.

### 14.3. The Right Way: Aggregate at the Correct Data Grain

If the goal is the sum of `SalesOrder.totalAmount` and no condition on lines is needed, **do not JOIN lines**:

```jpql
select sum(o.totalAmount)
from SalesOrder o
```

If the goal is the total amount of orders **containing SKU X**, you can use `EXISTS` instead of a row-multiplying JOIN:

```jpql
select sum(o.totalAmount)
from SalesOrder o
where exists (
    select i.id
    from OrderLine i
    where i.order = o
      and i.productSku = :sku
)
```

The subquery only checks **whether the order has a matching line**, without duplicating each order by its number of lines. An order with three lines of the same SKU still contributes totalAmount **once**.

### 14.4. If You Need Totals at the OrderLine Level

If each OrderLine has a validly mapped/stored `lineTotal`, the line-level sum can be:

```jpql
select sum(i.lineTotal)
from OrderLine i
```

However, the current model uses `quantity` and `unitPrice` without `lineTotal`. To compute quantity × unitPrice per line, decide on a portable representation per JPA/provider, or use appropriate native SQL:

```sql
SELECT SUM(quantity * unit_price)
FROM sales_order_line;
```

Do not mix this SQL syntax into JPQL `createQuery` and assume every provider accepts the same rules.

## 15. Joining Two Collection Relationships: Cartesian Product Risk

An entity has multiple collections, for example:

```text
Customer
  orders        -> 3 orders
  addresses     -> 2 addresses
```

A query:

```jpql
select count(o)
from Customer c
join c.orders o
join c.addresses a
where c.id = :customerId
```

can produce **3 × 2 = 6 joined rows** for that customer. `COUNT(o)` can become 6 even though there are only 3 orders.

Even when both collections hold independent valid data, joining them at the same level multiplies combinations. `COUNT(DISTINCT o)` can help when counting orders, but **SUM(amount)** still needs to avoid multiplication from another relationship.

How to handle it:

1. Identify the **grain** of the metric: one order, one order line, one customer, or one payment?
2. Start aggregating from the entity at the right grain.
3. Use `EXISTS` if you only need to check whether a relationship satisfies a condition.
4. Split aggregates with different grains into separate queries when needed.
5. For large multi-source analytics, consider native SQL with DB-supported CTEs/subqueries, materialized views, or a dedicated read model.
6. Verify results against fixtures with multiple collection elements so multiplication bugs are not missed.

**Grain** is the most important concept for accurate aggregation: what does one logical row in the source set represent?

## 16. Correlated Subquery: Using Aggregates to Filter Entities

Aggregates do not only appear in SELECT. They can be used inside a subquery to filter entities in the outer query.

### 16.1. Customers with at Least Two Orders

```jpql
select c
from Customer c
where (
    select count(o)
    from SalesOrder o
    where o.customer = c
) >= :minimumOrders
```

This is a **correlated subquery** because `o.customer = c` references variable `c` from the outer query.

Java:

```java
List<Customer> customers = em.createQuery(
    """
    select c from Customer c
    where (
        select count(o)
        from SalesOrder o
        where o.customer = c
    ) >= :minimumOrders
    """,
    Customer.class
)
.setParameter("minimumOrders", 2L)
.getResultList();
```

With the sample data, customer An qualifies.

### 16.2. Orders Equal to That Customer's MAX

```jpql
select o
from SalesOrder o
where o.totalAmount = (
    select max(o2.totalAmount)
    from SalesOrder o2
    where o2.customer = o.customer
)
```

The query returns **the orders with the highest value for each Customer** among Customers who have orders.

For An, the max is 200.00; for Bình, the max is also 200.00. If a Customer has multiple orders tied at the same max, this query can return multiple orders for that Customer.

### 16.3. Customers Without Orders

```jpql
select c
from Customer c
where (
    select count(o)
    from SalesOrder o
    where o.customer = c
) = 0
```

This can be replaced with a more intuitive form:

```jpql
select c
from Customer c
where c.orders is empty
```

Both have similar intent in this model, though SQL and query plans may differ. You do not necessarily need COUNT when `NOT EXISTS` or `IS EMPTY` expresses the intent more clearly.

### 16.4. A Note on Portable JPQL Features

Subqueries in `WHERE` and `HAVING` are common in standard JPQL. Support for subqueries in **FROM** or complex analytic expressions depends on the specification/provider version; do not copy arbitrary SQL CTE/derived-table patterns into JPQL without checking support.

## 17. DTO Projection: One Query Returning Multiple Strongly Typed Aggregates

Suppose a dashboard needs:

- Customer ID and name.
- Total number of orders.
- Total order amount.
- Average order value.
- Smallest and largest order.

Define a DTO record:

```java
package com.example.shop.readmodel;

import java.math.BigDecimal;

public record CustomerOrderStats(
    Long customerId,
    String customerName,
    Long orderCount,
    BigDecimal totalAmount,
    Double averageAmount,
    BigDecimal minAmount,
    BigDecimal maxAmount
) { }
```

JPQL constructor expression:

```jpql
select new com.example.shop.readmodel.CustomerOrderStats(
    c.id,
    c.customerName,
    count(o),
    sum(o.totalAmount),
    avg(o.totalAmount),
    min(o.totalAmount),
    max(o.totalAmount)
)
from Customer c
left join c.orders o
group by c.id, c.customerName
order by c.id
```

Java:

```java
List<CustomerOrderStats> stats = em.createQuery(
    """
    select new com.example.shop.readmodel.CustomerOrderStats(
        c.id,
        c.customerName,
        count(o),
        sum(o.totalAmount),
        avg(o.totalAmount),
        min(o.totalAmount),
        max(o.totalAmount)
    )
    from Customer c
    left join c.orders o
    group by c.id, c.customerName
    order by c.id
    """,
    CustomerOrderStats.class
).getResultList();
```

With the sample data, logical result:

| Customer | count | sum | avg | min | max |
|---|---:|---:|---:|---:|---:|
| An | 3 | 450.00 | 150.0 | 100.00 | 200.00 |
| Bình | 1 | 200.00 | 200.0 | 200.00 | 200.00 |
| Chi | 0 | NULL | NULL | NULL | NULL |

**Note:** The `BigDecimal` and `Double` fields in the record are reference types that can accept null. If the DTO declares primitive `double` for `averageAmount`, Chi's group can cause constructor instantiation to fail because null cannot safely unbox to a primitive.

### 17.1. Do Not Put Entities Inside DTOs Unnecessarily

`CustomerOrderStats` is a **DTO**, not a managed entity. Changing DTO values does not trigger database UPDATEs. For read-only APIs, DTOs are generally better than loading Customer and all orders and computing in Java.

### 17.2. Should You Use COALESCE Directly in the Constructor?

You can design a variant:

```jpql
select new com.example.shop.readmodel.CustomerOrderStats(
    c.id,
    c.customerName,
    count(o),
    coalesce(sum(o.totalAmount), :zero),
    avg(o.totalAmount),
    min(o.totalAmount),
    max(o.totalAmount)
)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

Bind `zero` to `BigDecimal.ZERO`; then Chi's sum is displayed as 0. However, Chi's average/min/max remain null semantically.

When an API contract expects NULL to be converted to 0, consider doing it explicitly in the DTO/service to separate **statistical data** from **UI presentation**.

## 18. Tuple and Object[]: Ways to Receive Multiple Aggregates

If you do not want to create a DTO immediately, you can use `Object[]`:

```java
Object[] row = em.createQuery(
    """
    select count(o), sum(o.totalAmount), avg(o.totalAmount)
    from SalesOrder o
    """,
    Object[].class
).getSingleResult();

Long count = (Long) row[0];
BigDecimal sum = (BigDecimal) row[1];
Double average = (Double) row[2];
```

The downside is that column positions easily shift and casts break when editing the query.

With `Tuple`:

```java
import jakarta.persistence.Tuple;

Tuple row = em.createQuery(
    """
    select count(o) as orderCount,
           sum(o.totalAmount) as totalAmount,
           avg(o.totalAmount) as averageAmount
    from SalesOrder o
    """,
    Tuple.class
).getSingleResult();

Long count = row.get("orderCount", Long.class);
BigDecimal sum = row.get("totalAmount", BigDecimal.class);
Double avg = row.get("averageAmount", Double.class);
```

`Tuple` lets you access results by alias and type, though a DTO with a stable contract is usually easier to maintain when data passes through multiple application layers.

### 18.1. TypedQuery with a Single Aggregate

```java
TypedQuery<Long> query = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
);
```

The result cannot be declared as `TypedQuery<SalesOrder>` because `select count(o)` returns `Long`, not an entity. This is a common mistake when copying from a `select o` query to an aggregate without changing the result type.

## 19. Paginating Aggregated Results

A dashboard with tens of thousands of customers needs to display the top 20 customers by total paid order amount.

```jpql
select c.id, c.customerName, sum(o.totalAmount)
from SalesOrder o
join o.customer c
where o.status = :paidStatus
group by c.id, c.customerName
order by sum(o.totalAmount) desc, c.id asc
```

Java:

```java
List<Object[]> topCustomers = em.createQuery(
    """
    select c.id, c.customerName, sum(o.totalAmount)
    from SalesOrder o
    join o.customer c
    where o.status = :paidStatus
    group by c.id, c.customerName
    order by sum(o.totalAmount) desc, c.id asc
    """,
    Object[].class
)
.setParameter("paidStatus", OrderStatus.PAID)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

**`setFirstResult`/`setMaxResults` apply to the query-level result rows**, which here are **Customer groups**, not directly the SalesOrder rows.

### 19.1. Stable Sorting

If two Customers have the same total amount, `order by sum(o.totalAmount) desc` alone does not guarantee the order between those two groups. Add `c.id asc` to provide a more stable tie-breaker.

### 19.2. Pagination Does Not Mean a Cheap Query

Even when retrieving only 20 groups, the database may still have to read and aggregate a large number of SalesOrder rows before sorting/top-N. Provider-generated `LIMIT`/`OFFSET` does not make `GROUP BY` free.

Consider indexes, data partitioning, pre-aggregation, or materialized views when reports handle large data volumes with high read frequency.

### 19.3. COUNT Total Groups for Pagination

To display "total 500 customers matching report", do not directly use:

```jpql
select count(o) from SalesOrder o
```

because that is the total **orders**, not the total **customers**.

In many cases you can use:

```jpql
select count(distinct o.customer.id)
from SalesOrder o
where o.status = :paidStatus
```

to count Customers with at least one PAID order. However, if the group list has a `HAVING sum(...) >= :minRevenue` condition, counting groups matching HAVING cannot always be expressed cleanly with a plain COUNT DISTINCT; you may need another query/native SQL, or fetch aggregated group keys as appropriate.

Do not confuse "number of source rows" with "number of displayed groups".

## 20. Aggregate Performance: Indexes, Filtering, and Real Queries

Using aggregates reduces the need to load entities, but does not eliminate database work. A `SUM` or `COUNT DISTINCT` query may have to scan very many rows.

### 20.1. Filter Before Grouping When Appropriate

```jpql
select o.status, count(o), sum(o.totalAmount)
from SalesOrder o
where o.placedAt >= :start
  and o.placedAt < :end
group by o.status
```

If the report only needs data for one month, `WHERE` narrows the source set before GROUP BY. With appropriate time indexes/partitioning, the database can reduce the amount of data read.

### 20.2. Query-Appropriate Indexes

Some indexes to consider depending on workload:

```sql
CREATE INDEX ix_sales_order_status_placed
ON sales_order(order_status, placed_at);

CREATE INDEX ix_sales_order_customer
ON sales_order(customer_id);

CREATE INDEX ix_order_line_order_sku
ON sales_order_line(order_id, product_sku);
```

These are **directional hints**, not an index set to create verbatim. Indexes carry disk, memory, and UPDATE/INSERT costs; column order must be evaluated using execution plans on a real DB.

### 20.3. DISTINCT Has a Cost

`COUNT(DISTINCT o)` and `SUM(DISTINCT field)` typically require deduplication via hashing/sorting or DB strategies. If row-multiplying JOINs can be avoided from the start, it is often faster and clearer than joining many rows and then applying DISTINCT.

### 20.4. COUNT May Not Be O(1)

`COUNT(o)` does not mean the database always returns immediately without scanning data. On MVCC-based DBMSs, visible row counts depend on snapshots/transactions, so COUNT typically needs to inspect rows or suitable indexes.

Whether it is fast or slow depends on statistics, provider-generated SQL, indexes, filters, and isolation.

### 20.5. Reading Aggregated Metrics Repeatedly

A dashboard refreshing every second over millions of orders may require:

- Daily/monthly/customer summary tables.
- Materialized views or read models.
- Event-driven incremental aggregation.
- Caching with TTL and an invalidation strategy.
- Background jobs generating reports.

Switching from JPQL to native SQL does not guarantee eliminating costs; the read architecture must match data volume and freshness requirements.

## 21. Metric Accuracy: Currency, Rounding, and Business Status

### 21.1. Do Not Directly Sum Across Different Currencies

Suppose `SalesOrder` has `currency`, with one USD order and one VND order. `SUM(totalAmount)` across all currencies returns a mathematical number, but it **has no valid revenue meaning**.

Instead:

- `GROUP BY o.currency` to report totals per currency.
- Or convert using exchange rates with an appropriate timestamp/version and store the reporting figures.
- Clearly define rounding, fees, adjustments, and refunds.

For example, if the entity has persistent attribute `currency`:

```jpql
select o.currency, sum(o.totalAmount)
from SalesOrder o
where o.status = :paidStatus
group by o.currency
```

The example assumes `currency` is added to the entity; you cannot use `o.currency` with the initial sample entity if this attribute does not exist yet.

### 21.2. Do Not Treat OrderStatus.PAID as Finalized Revenue

A PAID order may still be refunded or cancelled later. If the system has separate payment/refund tables, "net revenue" may need to come from ledger/settlement records rather than just summing totalAmount by status.

Aggregate functions compute over the modeled input. **Metric definitions** must be established by the domain, not dictated by function names.

### 21.3. BigDecimal and Rounding

For money, `BigDecimal` helps avoid binary representation errors of `double` in Java. However:

- DB columns must have appropriate precision/scale.
- SUM can exceed precision limits if data is very large.
- AVG returns `Double` in JPQL; if exact decimal average money is required, use SUM/COUNT and `BigDecimal.divide`.
- Choose the business-prescribed rounding mode rather than `setScale(2)` out of habit.

### 21.4. Time and Timezones

If summarizing revenue by "day", specify which timezone defines the day. UTC `Instant` and local time can place an order near midnight on two different days.

"Daily totals in Asia/Ho_Chi_Minh" requires converting the timezone and constructing `[start, end)` intervals properly, or using a normalized business-date column. Do not just extract dates in the DB with vendor-specific functions while ignoring timezones.

## 22. Concurrency: Aggregate Results Reflect the Time of Reading

A `COUNT`/`SUM` query returns results consistent with the data state visible to the transaction/query according to isolation and the database.

Suppose:

1. Request A queries `COUNT(o)` and gets 100.
2. Request B creates another order and commits.
3. Request A queries `COUNT(o)` again and may see 101 or 100 depending on isolation/snapshot.

Aggregates do not automatically lock rows and prevent data changes. Therefore:

- Do not use `COUNT` followed by `persist` to enforce "at most 10 orders" without concurrency control.
- Do not use `SUM(stock)` outside a transaction as a final guarantee for deducting inventory.
- Use transaction isolation/locking/conditional updates/constraints suited to invariants.
- For reports, eventual consistency may be acceptable while clearly noting the snapshot time.
- For statistics requiring consistency across multiple queries, review the isolation and transaction boundary of those queries.

**Race condition example:**

```text
Transaction A                 Transaction B
--------------------------    --------------------------
COUNT(order of customer)=9    COUNT(order of customer)=9
Create 10th order             Create 10th order
COMMIT                        COMMIT
```

Both pass the earlier check. If the business allows at most 10 orders, another safeguard is required; a standalone `COUNT` is not enough.

## 23. Aggregate Queries and the Persistence Context: A Note on Flushing

A managed entity modified within a transaction:

```java
SalesOrder order = em.find(SalesOrder.class, orderId);
order.changeTotalAmount(new BigDecimal("500.00"));

BigDecimal sum = em.createQuery(
    "select sum(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

The example assumes `SalesOrder` has a valid domain method `changeTotalAmount`. With `AUTO` flush mode, the provider must ensure query results conform to rules for seeing pending changes; the provider may flush before the aggregate query or use another mechanism.

With `FlushModeType.COMMIT`, the effect of unflushed changes on queries before commit is not completely portable.

### 23.1. Do Not Rely on Aggregates as Independent of Managed Changes

```java
em.setFlushMode(FlushModeType.AUTO);
```

In a write transaction, an aggregate query may trigger the provider to flush other updates in the persistence context and thus raise a constraint violation **at the query**, rather than at `commit()`.

Do not assume a `SUM` query is strictly "read-only" and never causes SQL UPDATEs if the context holds dirty entities needing synchronization under the flush mode.

### 23.2. Aggregates Do Not Return Managed Entities

```java
Long count = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
).getSingleResult();
```

`Long` is a scalar; it is not dirty-checked by JPA. Unlike `select o`, which returns managed `SalesOrder` instances.

### 23.3. Bulk UPDATE Can Cause Aggregates and Managed State to Diverge

If a bulk JPQL update runs, entities already loaded in the persistence context may retain stale state. A new aggregate query may read post-bulk database state while a managed Java entity still holds old fields. Manage `flush`/`clear`/`refresh` and transaction boundaries purposefully.

Do not assume everything in the same EntityManager stays automatically synchronized after bulk DML.

## 24. Multi-Tenancy and Authorization When Aggregating

A "total shop revenue" statistic is not just a `SUM` query. In multi-tenant applications, you must restrict to the proper tenant/merchant according to the security context.

Suppose `SalesOrder` has persistent attribute `tenantId`:

```jpql
select sum(o.totalAmount)
from SalesOrder o
where o.tenantId = :authorizedTenantId
  and o.status = :paidStatus
```

Do not bind `authorizedTenantId` from an unverified request parameter or omit the filter in aggregate queries. Aggregated results can still **leak sensitive information across tenants**, even without returning a list of individual entities.

For systems using provider-level filters, row-level security, or multi-tenant schemas, verify exactly which mechanism applies to **every query**, including native SQL, bulk DML, and aggregates.

Do not treat "returning just one number" as having no data access risk.

## 25. JPQL Aggregates vs Native SQL

JPQL:

```jpql
select c.id, count(o), sum(o.totalAmount)
from Customer c
left join c.orders o
group by c.id
```

Conceptually equivalent SQL:

```sql
SELECT
    c.id,
    COUNT(o.id),
    SUM(o.total_amount)
FROM crm_customer c
LEFT JOIN sales_order o
    ON o.customer_id = c.id
GROUP BY c.id;
```

JPQL uses **entity names, Java attributes, and associations**; the provider generates SQL per mapping/dialect. Do not mix table `sales_order` into the `FROM` of `EntityManager.createQuery`.

### 25.1. When Is Native SQL Beneficial?

- Reports using advanced window functions.
- Derived tables/CTEs or recursive SQL requiring dialect-specific syntax.
- `GROUPING SETS`, `ROLLUP`, `CUBE` specific to the DBMS.
- SUM over complex expressions or database-specific conversions.
- Pre-aggregation via materialized views.
- Requiring specific query plans/hints/indexes.
- Unmapped multi-table analytics or logic hard to express portably in your JPQL version.

In those cases, `createNativeQuery` or a JDBC/read-only reporting layer can be used, accepting dependency on table/column names and driver return types.

### 25.2. Do Not Assume Native SQL Returns Exact JPQL Types

In native queries, `COUNT(*)` may be returned by the driver/provider as a different `Number` type depending on the database. Do not copy JPQL's `TypedQuery<Long>` blindly to every native query without checking result mapping.

With standard JPQL, follow the aggregate type table in section 7. With native SQL, rely on actual mappings/dialects/`SqlResultSetMapping`/JDBC types.

## 26. Testing Aggregate Results on Sample Data

A valuable integration test should set up data with:

- At least one group with multiple records.
- At least one group without child records.
- At least one nullable field having NULL, 0, and non-zero values.
- At least two entities with identical amount values.
- At least one one-to-many association with multiple children.
- Multiple order statuses.
- Timestamps right near reporting period boundaries.

### 26.1. Testing COUNT

```java
Long count = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
).getSingleResult();

assertEquals(4L, count);
```

Expect 4 on a fixture with four orders. If the test creates data in the same transaction, understand the flush mode and ensure setup is synchronized appropriately before querying.

### 26.2. Testing COUNT(nullable field)

```java
Long withDiscountValue = em.createQuery(
    """
    select count(o.discountAmount)
    from SalesOrder o
    """,
    Long.class
).getSingleResult();

assertEquals(3L, withDiscountValue);
```

With fixture values NULL, 0, 10, 20, expect 3.

### 26.3. Testing SUM and AVG

```java
BigDecimal total = em.createQuery(
    "select sum(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();

Double average = em.createQuery(
    "select avg(o.totalAmount) from SalesOrder o",
    Double.class
).getSingleResult();

assertEquals(0, total.compareTo(new BigDecimal("650.00")));
assertEquals(162.5, average, 0.000001);
```

With BigDecimal, `compareTo` is generally appropriate when testing **numeric value** regardless of scale; `equals` also compares scale (for example `650.0` and `650.00` are not equal).

With Double, use an appropriate tolerance rather than exact floating-point equality.

### 26.4. Testing MIN/MAX and NULL Values

```java
BigDecimal min = em.createQuery(
    "select min(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();

BigDecimal max = em.createQuery(
    "select max(o.totalAmount) from SalesOrder o",
    BigDecimal.class
).getSingleResult();
```

Expect min = 100.00; max = 200.00.

Add a test with `where o.status = :cancelled` having no rows, verifying:

```text
COUNT = 0
SUM / AVG / MIN / MAX = null
```

### 26.5. Testing LEFT JOIN and Customers Without Orders

```jpql
select c.id, count(o), sum(o.totalAmount)
from Customer c
left join c.orders o
group by c.id
```

For Chi, assert count = 0 and sum = null. Do not test only An/Bình, or bugs that drop empty groups may stay hidden.

### 26.6. Testing JOIN Duplication

Run:

```jpql
select count(o)
from SalesOrder o
join o.lines i
```

With eight OrderLines, the query may return 8. Compare with:

```jpql
select count(distinct o)
from SalesOrder o
join o.lines i
```

expecting 4. This test helps reinforce that `COUNT` counts **post-JOIN results**, not automatically "distinct order entities".

### 26.7. Testing with a Real Database or H2?

H2 and in-memory databases are useful for fast tests, but numeric types, precision, collation, timezones, and execution plans can differ from PostgreSQL/MySQL/Oracle. For critical revenue logic, maintain a layer of integration tests running on the same DBMS/dialect as production (for example via Testcontainers) to verify mappings and actual SQL.

## 27. Common Misconceptions

### 27.1. "COUNT returns Integer because the table has little data"

**False.** JPQL `COUNT` returns `Long`. Do not design result types based on estimated row counts.

### 27.2. "SUM always returns Double"

**False.** With `BigDecimal`, SUM returns `BigDecimal`; with standard integral types it returns `Long`. See the type mapping table.

### 27.3. "AVG(BigDecimal) returns BigDecimal"

**False under standard JPQL.** `AVG` returns `Double`. If average money needs decimal precision, compute SUM/COUNT and divide with BigDecimal using rounding rules.

### 27.4. "COUNT(nullableField) equals COUNT(entity)"

**False.** COUNT(field) ignores NULL; COUNT(entity) counts entity occurrences.

### 27.5. "0 and NULL are the same in aggregates"

**False.** Value 0 is processed by COUNT/AVG/SUM; NULL is ignored by standard aggregates.

### 27.6. "SUM with no rows returns 0"

**False.** Global SUM on an empty set returns `null`; COUNT returns 0.

### 27.7. "GROUP BY with no groups still creates a 0 row"

**False.** A GROUP BY query only returns groups that actually exist; if there are no groups, getResultList is empty.

### 27.8. "GROUP BY status can arbitrarily SELECT orderNumber"

**Not portable / semantically invalid.** Non-aggregate expressions must be compatible with GROUP BY; to pick a specific order, use another query/subquery.

### 27.9. "WHERE count(o) > 2 is valid"

**False.** Use `HAVING count(o) > 2` after GROUP BY or an aggregate subquery in WHERE.

### 27.10. "LEFT JOIN always preserves the parent if WHERE filters the child"

**False.** A predicate in WHERE can eliminate joined NULL rows; if you want to keep parents, consider an ON condition or subquery design.

### 27.11. "COUNT(c) after LEFT JOIN is the number of customers"

**Not if c is repeated by joined children.** Use COUNT child to count children, COUNT DISTINCT c if distinct parents are needed, and understand join cardinality.

### 27.12. "SUM(orderAmount) after JOIN lines is still the order total"

**False.** An order can be multiplied by the number of lines, inflating the sum.

### 27.13. "SUM(DISTINCT amount) deduplicates by order ID"

**False.** DISTINCT applies to **amount values**, which can drop valid orders that share the same amount.

### 27.14. "MIN/MAX return the entity with the smallest/largest value"

**False.** They return **aggregate values**; to get entities, use a subquery or ORDER BY + pagination.

### 27.15. "MAX(amount) means a single order"

**False.** Multiple orders can tie at the max value; a query finding entities reaching max can return multiple rows.

### 27.16. "INNER JOIN from SalesOrder includes every Customer"

**False.** Customers without orders will not be listed. To include every Customer, start from Customer and use an appropriate LEFT JOIN.

### 27.17. "COUNT DISTINCT is always fast and needs no SQL plan review"

**False.** DISTINCT can incur hash/sort costs and does not fix all grain mismatches.

### 27.18. "JPQL aggregates never flush pending data"

**False.** With FlushMode.AUTO, the provider may auto-flush to ensure the query sees relevant changes.

### 27.19. "An aggregate query always returns managed entities"

**False.** Scalar Long/BigDecimal/Double/DTO values are not managed by JPA like entity instances.

### 27.20. "SUM is business revenue by default"

**False.** You must define PAID/REFUNDED statuses, currency, tax, discount, period, and valid source data.

### 27.21. "A COUNT before INSERT guarantees a quota cannot be exceeded"

**False.** Two transactions can both read the old COUNT and insert. Real concurrency control is required.

### 27.22. "JPQL uses SQL table/column names directly"

**False.** `FROM SalesOrder o` and `o.totalAmount` are entity/attribute names; `sales_order` and `total_amount` are SQL names.

### 27.23. "A GROUP BY query can be paginated without sorting"

**Not recommended.** For stable pagination, use ORDER BY with an appropriate tie-breaker.

### 27.24. "No need to test groups with 0 children"

**False.** That is where LEFT JOIN, COUNT, and SUM NULL bugs most commonly appear; empty-group fixtures are essential.

## 28. Practice Exercises with Hints

### Exercise 1: Count Total Orders

**Requirement:** Count all SalesOrders.

```jpql
select count(o) from SalesOrder o
```

**Hint:** The result should be retrieved as `Long.class`, not `SalesOrder.class`.

### Exercise 2: Count Paid Orders

**Requirement:** Count PAID orders.

```jpql
select count(o)
from SalesOrder o
where o.status = :status
```

**Hint:** Bind `OrderStatus.PAID`, do not concatenate strings directly into JPQL.

### Exercise 3: Average Order Value

**Requirement:** Compute AVG totalAmount.

```jpql
select avg(o.totalAmount)
from SalesOrder o
```

**Hint:** Java type `Double`. If there are no orders, AVG returns null.

### Exercise 4: Total Amount by Status

**Requirement:** Order count and total amount for each status.

```jpql
select o.status, count(o), sum(o.totalAmount)
from SalesOrder o
group by o.status
```

**Hint:** No CANCELLED group appears if there are no CANCELLED orders yet.

### Exercise 5: Customers Without Orders

**Requirement:** Return each Customer and order count, including Chi.

```jpql
select c.id, c.customerName, count(o)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

**Hint:** Chi has COUNT(o) = 0.

### Exercise 6: COUNT Nullable Field

The discountAmount values are 10, NULL, 0, and 20.

**Question:** What is `COUNT(o.discountAmount)`?

**Hint:** 3, because 0 is counted while NULL is ignored.

### Exercise 7: AVG Nullable Field

With the same data as Exercise 6, what is `AVG(discountAmount)`?

**Hint:** (10 + 0 + 20) / 3 = 10.0; result type is Double.

### Exercise 8: SUM by Customer

**Requirement:** Total order amount per Customer, including those without orders.

```jpql
select c.id, c.customerName, sum(o.totalAmount)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

**Hint:** For Chi, SUM returns null. To display 0, use COALESCE or a DTO mapper.

### Exercise 9: At Least Two PAID Orders

**Requirement:** Only Customers with >= 2 PAID orders.

```jpql
select c.id, count(o)
from Customer c
join c.orders o
where o.status = :paid
group by c.id
having count(o) >= 2
```

**Hint:** WHERE filters PAID before GROUP BY; HAVING selects groups meeting the count threshold.

### Exercise 10: COUNT After JOIN

There are 4 orders with 2, 1, 2, and 3 lines respectively.

**Question:** What is `COUNT(o)` in `from SalesOrder o join o.lines i`?

**Hint:** 8 occurrences of o in joined rows, not 4 orders.

### Exercise 11: Fixing COUNT After JOIN

**Requirement:** Count distinct orders that have at least one line.

```jpql
select count(distinct o)
from SalesOrder o
join o.lines i
```

**Hint:** Result is 4 on the fixture if all 4 orders have lines.

### Exercise 12: Why Is SUM DISTINCT Incorrect?

Orders have totalAmount: 100, 200, 150, 200.

**Question:** What is `SUM(DISTINCT totalAmount)` and why is it not revenue?

**Hint:** 450; two valid orders with amount 200 are deduplicated by value.

### Exercise 13: Using EXISTS to Avoid Duplicating SUM

**Requirement:** Total amount of orders having at least one line with SKU `BOOK-01`.

```jpql
select sum(o.totalAmount)
from SalesOrder o
where exists (
    select i.id from OrderLine i
    where i.order = o
      and i.productSku = :sku
)
```

**Hint:** Each qualifying order contributes its totalAmount once.

### Exercise 14: Temporal MIN/MAX

**Requirement:** Get the earliest and latest order placement times.

```jpql
select min(o.placedAt), max(o.placedAt)
from SalesOrder o
```

**Hint:** The result consists of timestamp values, not SalesOrder entities.

### Exercise 15: Getting Orders with the Largest totalAmount

**Requirement:** Return all Orders reaching the highest monetary amount.

```jpql
select o
from SalesOrder o
where o.totalAmount = (
    select max(o2.totalAmount)
    from SalesOrder o2
)
```

**Hint:** Can return multiple entities on ties.

### Exercise 16: Sorting Groups by SUM

**Requirement:** Top 10 Customers with the highest total PAID amount.

```jpql
select c.id, sum(o.totalAmount)
from SalesOrder o join o.customer c
where o.status = :paid
group by c.id
order by sum(o.totalAmount) desc, c.id asc
```

**Hint:** Call `setMaxResults(10)`, mind the sum type and appropriate indexes.

### Exercise 17: Aggregate Query on an Empty Set

No CANCELLED orders exist.

**Question:** What does an ungrouped query with `COUNT`, `SUM`, and `AVG` return?

**Hint:** One row with COUNT = 0, SUM = null, AVG = null.

### Exercise 18: GROUP BY Query on an Empty Set

No CANCELLED orders exist.

```jpql
select o.status, count(o)
from SalesOrder o
where o.status = :cancelled
group by o.status
```

**Question:** Is there a `(CANCELLED, 0)` row?

**Hint:** No. There are no groups, so the result is an empty list.

### Exercise 19: Finance and AVG

Need average monetary amount with `HALF_UP` rounding mode at 2 decimal places.

**Hint:** Query `SUM(BigDecimal)` and `COUNT`, then `BigDecimal.divide(count, 2, HALF_UP)`; do not assume `AVG` returns BigDecimal exact to the desired rounding mode.

### Exercise 20: LEFT JOIN with Status Condition

Need to count PAID orders for **every** Customer, including Chi.

**Hint:** Place the status filter in `ON` of `LEFT JOIN` instead of `WHERE` so Customers without PAID orders are not dropped, in JPQL/provider versions supporting join ON.

### Exercise 21: TypedQuery Error

```java
TypedQuery<Integer> query = em.createQuery(
    "select count(o) from SalesOrder o",
    Integer.class
);
```

**Question:** Where is the issue?

**Hint:** Standard `COUNT` returns `Long`. Use `TypedQuery<Long>` and `Long.class`.

### Exercise 22: Multi-Tenant Aggregate Security

A SUM statistics query lacks a tenant condition.

**Question:** Why is it still dangerous when no specific entity is returned?

**Hint:** Total revenue can leak another tenant's data. Add filter/row-level security according to an authenticated mechanism.

### Exercise 23: Accurate Reporting Periods

A report uses `placedAt between :start and :end`.

**Question:** Why must you pay attention to timezones and day boundaries?

**Hint:** For adjacent periods, use a half-open interval `>= start` and `< end` in an explicit business timezone, avoiding double-counting orders right at day-end.

### Exercise 24: Quota Enforcement

Two requests both get `COUNT(order) = 9` and both create a tenth order.

**Question:** Does COUNT maintain a maximum quota of 10?

**Hint:** No. Concurrency control/constraints inside a transaction are required, not just an aggregate query before insert.

## 29. Process for Choosing the Right Aggregate Query

When designing a report using COUNT/SUM/AVG/MIN/MAX:

1. **Define the business metric.** Which amount, which statuses, and which currency make up "revenue"?
2. **Determine the grain.** Is one logical row an Order, an OrderLine, a Payment, or a Customer?
3. **Choose the source entity.** Use `FROM SalesOrder o` if aggregating by order; avoid unnecessary JOINs.
4. **Define pre-aggregate filters.** Use `WHERE` for status, tenant, time range, and required conditions.
5. **Choose the right function.** COUNT to count; SUM to sum; AVG for mean; MIN/MAX for extremes.
6. **Choose the expression.** COUNT(entity) differs from COUNT(nullableField); DISTINCT applies to expression values.
7. **If grouping is needed,** add GROUP BY with appropriate non-aggregate expressions.
8. **If filtering groups is needed,** use HAVING rather than placing aggregates directly in same-level WHERE.
9. **If keeping parents without children is needed,** use LEFT JOIN and mind COUNT(child), SUM null, and ON/WHERE placement.
10. **Check JOIN cardinality.** One-to-many and many-to-many can multiply rows, causing wrong COUNT/SUM.
11. **Choose Java result types.** Long for COUNT, input-dependent for SUM, Double for AVG, input type for MIN/MAX.
12. **Define NULL semantics.** Are 0 and missing data treated identically in the API?
13. **Choose DTO and sorting/pagination.** For grouped results, sort stably and do not mistake source row count for group count.
14. **Design concurrency/consistency.** Can the statistics accept a read-time snapshot?
15. **Check performance.** Inspect SQL, execution plans, indexes, memory, and rows scanned.
16. **Test with tricky fixtures.** Include empty groups, NULLs, duplicate values, and entities with multiple children.

A decision diagram:

```text
             Need to compute aggregated metrics?
                       |
                       v
             At what grain is the metric?
             /         |         \
         Entity       Child       Payment/ledger
            |           |             |
            v           v             v
       FROM entity   FROM child   More suitable
            |           |         business source
            +-----------+-------------+
                        |
                        v
             Need to pre-filter rows?
                  /          \
                Yes           No
                 |            |
                 v            |
               WHERE          |
                 +------------+
                        |
                        v
             Need grouped aggregation?
                  /           \
                 No           Yes
                  |            |
                  v            v
          Global aggregate    GROUP BY
          COUNT/SUM/...       + COUNT/SUM/...
                  |            |
                  |            v
                  |          Filter by aggregate?
                  |            |
                  |          HAVING
                  |            |
                  +------------+
                        |
                        v
             Does JOIN multiply grain?
                  /           \
                Yes            No
                 |              |
                 v              |
          Drop extra JOIN,      |
          EXISTS, split by grain|
                 |              |
                 +------+-------+
                        |
                        v
            Check NULL + Java types
                        |
                        v
           DTO / ORDER BY / pagination
                        |
                        v
              Test + measure real SQL
```

## 30. Final Lesson Takeaways

| Function | Meaning | Standard Result to Remember | Main Pitfalls |
|---|---|---|---|
| `COUNT` | Count matching entities/expressions | `Long`, equals 0 if no values | COUNT(field) skips NULL; JOIN multiplication |
| `SUM` | Sum numeric values | Depends on numeric type, e.g. BigDecimal or Long | Empty set returns NULL; JOIN causes double-summing |
| `AVG` | Arithmetic mean of numeric values | `Double` | Skips NULL; not exact like BigDecimal by default |
| `MIN` | Smallest value | Type of the matching attribute | Does not return entity; empty set NULL |
| `MAX` | Largest value | Type of the matching attribute | Multiple entities can tie at max |

Most important rules:

- **JPQL aggregates over persistent attributes**, not SQL column names directly.
- **`GROUP BY` partitions data into groups; `HAVING` filters groups**, whereas `WHERE` filters data before aggregation.
- **`LEFT JOIN` preserves parents without children**; use `COUNT(child)` to get 0, while `SUM(child.amount)` is typically null.
- **Standard aggregates ignore NULL**; COUNT on an empty set is 0, while SUM/AVG/MIN/MAX on an empty set are null.
- **`AVG` returns Double** in JPQL; if handling money needing decimal rounding, understand the difference from BigDecimal.
- **One-to-many JOINs can multiply COUNT or SUM**. Identify the grain and do not fix a wrong SUM with `SUM(DISTINCT amount)`.
- **COUNT(DISTINCT entity) differs from COUNT(DISTINCT value)**; DISTINCT operates on the expression you choose.
- **A global aggregate query can return one row even with no data**, whereas a GROUP BY query does not auto-generate empty groups.
- **MIN/MAX return extreme values, not the corresponding entity**. To get entities, use a subquery or ORDER BY.
- **Aggregates do not replace business semantics, concurrency control, or access control**. Clearly define currency, transaction status, timezone, and tenant.

**Conclusion:** The **`COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`** functions enable JPQL to leverage database aggregation without loading all entities to compute in Java. To use them correctly, it is important not only to memorize syntax, but also to **choose the right dataset and aggregation grain**, understand **NULLs and return types**, and control **JOIN/GROUP BY/HAVING**. A short aggregate query can return wrong numbers if a relationship multiplies rows; conversely, a JPQL query with clear semantics, an appropriate DTO, and boundary-data tests provides a reliable foundation for statistics, dashboards, and reports in JPA applications.
