# Selecting Entities, Attributes, and Multiple Result Expressions

In JPQL (*Jakarta Persistence Query Language*), the `SELECT` clause not only determines **which rows are returned** but also determines the **Java data type of each result element**. A query can return a JPA-managed entity, a single scalar value like `String` or `Long`, or a row consisting of multiple expressions such as ID, customer name, and total amount. If you want a strongly structured result, you can use a *constructor expression* to instantiate a DTO rather than working with positional arrays.

Three forms to distinguish:

~~~jpql
-- Select the entire entity:
SELECT o
FROM PurchaseOrder o

-- Select a single attribute:
SELECT o.totalAmount
FROM PurchaseOrder o

-- Select multiple expressions:
SELECT o.id, o.status, o.totalAmount
FROM PurchaseOrder o
~~~

All three queries share the same source `PurchaseOrder`, yet **do not have the same return type**. The first returns `PurchaseOrder` entities, the second returns `BigDecimal` values, and the third typically returns each row as an `Object[]`. Without understanding this rule, applications can easily encounter `ClassCastException`, mismatched column indices, over-fetching, or the misconception that projections are also managed entities.

This lesson walks from the syntax of selecting entities, attributes, and multiple expressions to `TypedQuery`, `Object[]`, DTO constructors, aggregates, `DISTINCT`, joins, pagination, handling empty results, and choosing the right option for real application code.

---

## 1. JPQL SELECT Works with the Entity Model, Not Directly with SQL Columns

Suppose the database has:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(15, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_code VARCHAR(40) NOT NULL,
    quantity INT NOT NULL
);
~~~

Create the JPA model:

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private String email;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

Order status:

~~~java
package com.example.sales.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

Order entity:

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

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

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void changeStatus(OrderStatus newStatus) {
        this.status = newStatus;
    }
}
~~~

Order line entity:

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public String getProductCode() {
        return productCode;
    }
}
~~~

Subsequent examples assume the entities are declared as above and a valid `EntityManager em` is available. Entity constructors are omitted because the lesson focuses on reading with JPQL; in a full application, proper entity creation methods, validation, and transactions are needed.

### 1.1. Illustrative Data

Suppose there are two customers:

| Customer ID | fullName |
|---:|---|
| 1 | An |
| 2 | Bình |

And three orders:

| Order ID | Customer | status | totalAmount |
|---:|---|---|---:|
| 101 | An | NEW | 120000 |
| 102 | An | PAID | 300000 |
| 103 | Bình | PAID | 180000 |

Order 101 has two order lines; order 102 has one line; order 103 has no lines yet in the assumed data.

In JPQL, we use **entity names and Java attribute names**:

~~~jpql
SELECT o.totalAmount
FROM PurchaseOrder o
WHERE o.status = :status
~~~

Do not use physical column names like `total_amount` in property paths:

~~~sql
-- This is SQL, not JPQL:
SELECT total_amount
FROM purchase_orders
WHERE status = 'PAID';
~~~

A JPQL query is invalid if the entity declares `totalAmount` but you write:

~~~jpql
-- INVALID: uses SQL column name instead of Java attribute name.
SELECT o.total_amount
FROM PurchaseOrder o
~~~

The JPA provider translates object-model JPQL into SQL according to the entity mapping and database dialect.

### 1.2. Aliases in FROM

~~~jpql
SELECT o
FROM PurchaseOrder o
~~~

`o` is an *identification variable* (alias) representing elements of type `PurchaseOrder`. After `FROM`, use `o.id`, `o.status`, `o.customer` to access attributes and associations.

All of these queries have the same alias meaning if named consistently:

~~~jpql
SELECT orderEntity
FROM PurchaseOrder orderEntity

SELECT p
FROM PurchaseOrder p
~~~

An alias is not a table name or column name. Choose short, clear names and avoid colliding with keywords.

---

## 2. Selecting the Entire Entity: `SELECT o`

Basic form:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();
~~~

Meaning:

- `SELECT o` selects `PurchaseOrder` entity elements.
- `PurchaseOrder.class` declares the expected result type for `TypedQuery`.
- Each element of `orders` is an entity instance managed by the persistence context when the query executes in an active context.
- Entity identity is guaranteed consistent within the same persistence context.

### 2.1. Querying by Status

~~~java
List<PurchaseOrder> paid = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.status = :status
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
~~~

This is an entity-typed query with filtering and ordering. Using `:status` keeps the value outside the JPQL string, avoiding string concatenation from user input.

The clause `ORDER BY o.createdAt DESC, o.id DESC` provides a more stable order when multiple orders share the same creation timestamp; this is very useful for pagination.

### 2.2. Entity Results Are Managed — Not DTOs

Inside a transaction:

~~~java
PurchaseOrder order = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", 101L)
    .getSingleResult();

order.changeStatus(OrderStatus.PAID);
~~~

If `order` is managed, JPA dirty checking can synchronize the status change upon flush/commit. There is no need to call `persist(order)` just because the entity was loaded via JPQL instead of `find()`.

Conversely, if a query only selects `o.status` and receives an enum value, modifying a Java enum variable or assigning a new value to that variable **has no effect on updating the entity**.

### 2.3. Selecting an Entity Does Not Always Load All Relationships

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
~~~

The root entity is loaded according to the mapping's fetch plan, while the `o.lines` relationship is declared `LAZY`. The query does not load all order lines by default.

Similarly, if `o.customer` is lazy, accessing `order.getCustomer().getFullName()` outside the persistence context may fail with a lazy-loading error depending on the provider. Selecting the root entity is different from projecting multiple columns or fetching the entire object graph.

### 2.4. Same Identity Within One Persistence Context

~~~java
PurchaseOrder byFind =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder byQuery = em.createQuery(
        """
        SELECT o FROM PurchaseOrder o
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", 101L)
    .getSingleResult();

System.out.println(byFind == byQuery); // true
~~~

The example assumes entity 101 exists. Within the same context, JPA does not manage two distinct instances for the same entity identity.

This does not mean the JPQL query skips executing SQL: JPQL may still query the database, but the returned entity resolves to the existing managed instance.

---

## 3. Selecting a Single Attribute: `SELECT o.totalAmount`

When a screen only needs the total amount value, loading `PurchaseOrder` is unnecessary.

~~~java
List<BigDecimal> amounts = em.createQuery(
        """
        SELECT o.totalAmount
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        BigDecimal.class
    )
    .getResultList();
~~~

Expected results with the illustrative data:

~~~text
120000
300000
180000
~~~

Here:

- Each row has exactly **one select expression**.
- The returned value is `BigDecimal` because the `totalAmount` field has that type.
- There are no `PurchaseOrder` instances in the result list from this query.
- You cannot invoke entity methods like `amount.changeStatus(...)` on a scalar result.
- If the goal is merely displaying total amounts, scalar projection can reduce transferred data and materialized entity instances.

### 3.1. Selecting IDs

~~~java
List<Long> ids = em.createQuery(
        "SELECT o.id FROM PurchaseOrder o",
        Long.class
    )
    .getResultList();
~~~

Result:

~~~text
101
102
103
~~~

If `@Id` in `PurchaseOrder` is typed as `Long`, each element is a `Long`. If the ID is a UUID or composite key, the result type changes accordingly.

### 3.2. Selecting Enums

~~~java
List<OrderStatus> statuses = em.createQuery(
        "SELECT o.status FROM PurchaseOrder o",
        OrderStatus.class
    )
    .getResultList();
~~~

The result consists of Java enum values:

~~~text
NEW
PAID
PAID
~~~

The annotation `@Enumerated(EnumType.STRING)` governs how the value is stored in the database; it does not turn the JPQL scalar result into a `String`. Since the Java field has type `OrderStatus`, the projection normally carries that same Java type.

If you want to display text like "Paid", format it at the view/DTO layer according to application rules rather than assuming an enum can be cast to `String`.

### 3.3. Selecting an Attribute of an Associated Entity

~~~java
List<String> customerNames = em.createQuery(
        """
        SELECT o.customer.fullName
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        String.class
    )
    .getResultList();
~~~

Here `o.customer.fullName` navigates a `@ManyToOne` relationship and then accesses a basic attribute. The provider may generate an implicit JOIN in SQL.

Results may contain duplicates:

~~~text
An
An
Bình
~~~

Because there are three Orders, not two Customers. **The number of result rows is determined by the query source and joins/filters, not by the number of distinct scalar values.**

### 3.4. Selecting the Associated Entity Directly

~~~java
List<Customer> customers = em.createQuery(
        """
        SELECT o.customer
        FROM PurchaseOrder o
        """,
        Customer.class
    )
    .getResultList();
~~~

Here the expression `o.customer` has type **`Customer` entity**, not a `String` or a foreign-key `Long`. The result list may contain the same `Customer` multiple times across multiple Orders, though within the same persistence context references with the same identity still point to the single corresponding managed `Customer`.

If you want a deduplicated list of Customers, use `DISTINCT` appropriately:

~~~jpql
SELECT DISTINCT o.customer
FROM PurchaseOrder o
~~~

### 3.5. Selecting an Attribute with WHERE

~~~java
List<String> names = em.createQuery(
        """
        SELECT c.fullName
        FROM Customer c
        WHERE c.email LIKE :pattern
        ORDER BY c.fullName ASC
        """,
        String.class
    )
    .setParameter("pattern", "%@example.com")
    .getResultList();
~~~

Distinguish clearly:

- `WHERE` chooses rows satisfying the condition.
- `SELECT` chooses the values returned from each row.
- `ORDER BY` determines the order of result rows.

These are three separate functions, even though they may use the same or different attribute paths.

---

## 4. Selecting Multiple Expressions: `SELECT o.id, o.status, o.totalAmount`

When a row has **multiple select items**, each result row is no longer a single `Long`, `String`, or `PurchaseOrder`. With standard JPQL handling, each row is returned as an **`Object[]`**, containing values in the order of expressions in `SELECT`.

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id, o.status, o.totalAmount
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    OrderStatus status = (OrderStatus) row[1];
    BigDecimal amount = (BigDecimal) row[2];

    System.out.printf(
        "Order %d: %s, %s%n",
        id,
        status,
        amount
    );
}
~~~

Position table:

| Array Index | JPQL Expression | Java Type |
|---:|---|---|
| `row[0]` | `o.id` | `Long` |
| `row[1]` | `o.status` | `OrderStatus` |
| `row[2]` | `o.totalAmount` | `BigDecimal` |

**Indices are 0-based**, matching the exact order of expressions in the `SELECT` clause. If you edit the JPQL from:

~~~jpql
SELECT o.id, o.status, o.totalAmount
~~~

to:

~~~jpql
SELECT o.status, o.id, o.totalAmount
~~~

then code casting `row[0]` to `Long` will fail. This is a major weakness of returning projections via `Object[]`.

### 4.1. Is `Object[].class` Mandatory?

If using the untyped API:

~~~java
List<?> rawRows = em.createQuery(
    "SELECT o.id, o.status FROM PurchaseOrder o"
).getResultList();
~~~

Multi-item rows in this case are typically `Object[]`. However, passing `TypedQuery<Object[]>` makes the result type explicit, keeps code clearer, and avoids raw `Query` in Java.

A typical mistake:

~~~java
// Invalid: each row has two expressions, not one PurchaseOrder.
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o.id, o.status FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();
~~~

Forcing `resultClass` does not turn two scalar expressions into an entity. The provider will generally reject the mismatch or throw an error during query creation or execution.

### 4.2. What About Selecting One Scalar vs. Multiple with Commas?

~~~jpql
SELECT o.id FROM PurchaseOrder o
~~~

has one expression, so the result is `Long`.

~~~jpql
SELECT o.id, o.status FROM PurchaseOrder o
~~~

has two expressions, so the result is a multi-value row.

The difference is not whether there is a `FROM` clause, but the **number of selected items** and the shape of the select clause.

### 4.3. Computed Expressions Can Be Selected

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id,
               o.totalAmount * :taxRate,
               o.totalAmount + (o.totalAmount * :taxRate)
        FROM PurchaseOrder o
        """,
        Object[].class
    )
    .setParameter("taxRate", new BigDecimal("0.10"))
    .getResultList();
~~~

This example illustrates arithmetic expressions in JPQL. Numeric types and expression evaluation depend on the operands and the provider/DBMS. In monetary domains, pay attention to precision, scale, rounding, and tax rules rather than using this illustrative expression as a production billing formula.

An expression in `SELECT` can be:

- A path such as `o.id`, `o.totalAmount`.
- A standard or provider-supported function, e.g., `UPPER(c.fullName)`, `CONCAT(...)`.
- Arithmetic operations, `CASE`, or `COALESCE` expressions.
- Aggregate functions such as `COUNT(o)`, `SUM(o.totalAmount)`.
- An entity-valued expression, e.g., `o` or `o.customer`.
- A constructor expression `NEW ...`.

The type of **each expression** determines the corresponding element in a multi-expression result.

---

## 5. Combining Entities and Scalars in the Same Row

JPQL allows selecting **an entity along with one or more attributes** in the same result:

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o, c.fullName
        FROM PurchaseOrder o
        JOIN o.customer c
        ORDER BY o.id
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder order = (PurchaseOrder) row[0];
    String customerName = (String) row[1];

    System.out.println(
        order.getId() + " - " + customerName
    );
}
~~~

In each row:

- `row[0]` is a `PurchaseOrder` entity managed by JPA in the active context.
- `row[1]` is a scalar `String`, not an entity.
- Calling `order.changeStatus(...)` can be synchronized by dirty checking within a transaction.
- Reassigning `customerName = "New Name"` only changes the Java variable; it does not update `Customer.fullName`.

### 5.1. Selecting Two Entities

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o, c
        FROM PurchaseOrder o
        JOIN o.customer c
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder order = (PurchaseOrder) row[0];
    Customer customer = (Customer) row[1];
}
~~~

Both elements are entity-valued results. If inside a persistence context, they can be managed entities, yet they remain **two elements of an `Object[]`**, not a single merged entity.

### 5.2. Selecting an Association's ID vs. Selecting the Association

Compare:

~~~jpql
SELECT o.customer.id
FROM PurchaseOrder o
~~~

The result is `Long` (since `Customer.id` is `Long`).

~~~jpql
SELECT o.customer
FROM PurchaseOrder o
~~~

The result is the `Customer` entity.

~~~jpql
SELECT o.customer.fullName
FROM PurchaseOrder o
~~~

The result is `String`.

The paths share the prefix `o.customer`, but **the terminal point of the path** determines the expression type.

### 5.3. Should You Select Both the Entity and Its Individual Fields?

~~~jpql
SELECT o, o.id, o.status
FROM PurchaseOrder o
~~~

This is valid in terms of combining entities and scalars, but if the caller already needs the entire entity `o`, adding `o.id` and `o.status` only complicates the result without clear benefit.

Only do this for a specific use case, such as returning an entity together with an aggregate or a secondary metric not stored on the entity. If you only need a few fields to build a response, a DTO projection is usually better.

---

## 6. DTO Projection via Constructor Expression: `SELECT NEW`

`Object[]` is easy to write, yet error-prone with indices and casting. In long-lived application code, a common approach is using a **constructor expression**:

~~~jpql
SELECT NEW com.example.sales.dto.OrderSummary(
    o.id,
    c.fullName,
    o.status,
    o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
~~~

JPQL requires a DTO class name resolvable by the provider for instantiation; the portable approach is using the **fully qualified class name with package** in `NEW`.

### 6.1. Declaring a DTO Using a Record

~~~java
package com.example.sales.dto;

import com.example.sales.domain.OrderStatus;
import java.math.BigDecimal;

public record OrderSummary(
    Long orderId,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount
) {}
~~~

Query:

~~~java
List<OrderSummary> results = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.OrderSummary(
            o.id,
            c.fullName,
            o.status,
            o.totalAmount
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        ORDER BY o.id
        """,
        OrderSummary.class
    )
    .getResultList();

for (OrderSummary dto : results) {
    System.out.println(
        dto.orderId() + ": " + dto.customerName()
    );
}
~~~

A record has a canonical constructor with matching parameters and works for projections in modern Jakarta Persistence providers supporting regular constructor invocation. If a project uses an older JPA/Hibernate version, verify record support and how the provider instantiates objects; you can replace it with a POJO featuring a corresponding public constructor.

### 6.2. DTO Using a Regular Class

~~~java
package com.example.sales.dto;

import com.example.sales.domain.OrderStatus;
import java.math.BigDecimal;

public final class OrderSummary {
    private final Long orderId;
    private final String customerName;
    private final OrderStatus status;
    private final BigDecimal totalAmount;

    public OrderSummary(
        Long orderId,
        String customerName,
        OrderStatus status,
        BigDecimal totalAmount
    ) {
        this.orderId = orderId;
        this.customerName = customerName;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public Long getOrderId() {
        return orderId;
    }

    public String getCustomerName() {
        return customerName;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
~~~

This class has a public constructor matching the exact order and types of expressions in `SELECT NEW`.

### 6.3. Requirements for Constructor Expressions to Work

Keep in mind:

1. The DTO class name in JPQL must be resolvable; using the fully qualified class name is safest.
2. The constructor's parameter count must match the number of expressions in `NEW(...)`.
3. Parameter order must match expression order.
4. Parameter types must be compatible with the Java types of the expressions, including `Long`, `BigDecimal`, enums, `Instant`, and nullable fields.
5. The provider must be able to access the appropriate constructor.
6. A DTO does not automatically become a managed entity because it was created by JPQL `NEW`.

Example error:

~~~jpql
SELECT NEW com.example.sales.dto.OrderSummary(
    o.id,
    o.totalAmount,
    c.fullName,
    o.status
)
FROM PurchaseOrder o
JOIN o.customer c
~~~

In the DTO above, the constructor expects `Long, String, OrderStatus, BigDecimal`, whereas the JPQL order is `Long, BigDecimal, String, OrderStatus`. The provider may report that no matching constructor was found.

### 6.4. Does a DTO Projection Have a JPA Lifecycle?

A DTO such as `OrderSummary`:

- Is not managed like the `PurchaseOrder` entity.
- Is not dirty-checked to automatically persist changes.
- Has no `@Id` or persistence identity.
- Does not require keeping the persistence context open simply to read fields already passed into the constructor.
- Is well-suited for API responses, summary tables, reports, and read-only lists.

If a constructor expression includes an **entity** as a parameter, the passed entity object retains its own JPA semantics; however, the DTO itself is still not a managed entity.

Example:

~~~java
public record OrderWithCustomer(
    PurchaseOrder order,
    String customerName
) {}
~~~

and:

~~~jpql
SELECT NEW com.example.sales.dto.OrderWithCustomer(
    o,
    c.fullName
)
FROM PurchaseOrder o
JOIN o.customer c
~~~

In this case, the DTO is unmanaged, yet `o` inside the DTO can be a managed entity if the context is active. This is not a pure scalar projection: you must consider serialization, lazy loading, and transaction boundaries.

### 6.5. When to Choose a DTO Instead of an Entity?

Prefer a DTO when:

- The screen only needs a specific set of fields.
- Entity modification and dirty checking are not needed.
- Data must cross an API boundary without leaking the entity graph.
- Fields from multiple entities need to be combined.
- Aggregates/reports must be produced without a corresponding entity.
- You want better type safety than manual `Object[]` casting.

Prefer selecting an entity when:

- Executing a use case that mutates domain state.
- Business methods and managed relationships are needed.
- Working with entity identity within the same transaction.
- A fetch plan has been designed to prevent excessive data loading.

---

## 7. Selecting Multiple Expressions with Tuple

Another way to read multiple expressions is JPA's `Tuple`. `Tuple` allows access by position or alias, helping avoid part of the index-memorization issue of `Object[]`.

### 7.1. JPQL Tuple in Configurations That Support It

Some JPA versions/providers support creating `Tuple` directly from JPQL:

~~~java
import jakarta.persistence.Tuple;

List<Tuple> rows = em.createQuery(
        """
        SELECT o.id AS orderId,
               o.totalAmount AS amount
        FROM PurchaseOrder o
        ORDER BY o.id
        """,
        Tuple.class
    )
    .getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    BigDecimal amount =
        row.get("amount", BigDecimal.class);
}
~~~

Support for **string-based JPQL `Tuple.class`** and alias details can vary across spec versions and providers. If an environment does not support this form, do not try casting `Object[]` to `Tuple`; use **`CriteriaQuery<Tuple>`** per the JPA API or a DTO constructor for a clear alternative.

### 7.2. CriteriaQuery<Tuple>

Here is how `Tuple` is expressed via the Criteria API:

~~~java
import jakarta.persistence.Tuple;
import jakarta.persistence.criteria.*;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> query = cb.createTupleQuery();

Root<PurchaseOrder> order =
    query.from(PurchaseOrder.class);

query.multiselect(
    order.get("id").alias("orderId"),
    order.get("totalAmount").alias("amount")
);

query.orderBy(cb.asc(order.get("id")));

List<Tuple> rows = em.createQuery(query).getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    BigDecimal amount =
        row.get("amount", BigDecimal.class);
}
~~~

`Tuple` is not an entity; it is simply a container holding selected items.

### 7.3. Is Tuple Completely Type-Safe?

No. Even when using:

~~~java
row.get("orderId", Long.class)
~~~

an invalid alias or mismatched type may only appear at runtime. Criteria with the JPA static metamodel can improve attribute path checking, yet `Tuple` still relies on accurate alias/type configuration.

Compared to `Object[]`:

| Result Approach | Advantages | Limitations |
|---|---|---|
| `Object[]` | Simple, handy for quick queries and examples | Position-dependent, lots of casting, hard to refactor |
| `Tuple` | Can be read by alias and type | Alias/type still checked at runtime; direct JPQL string support depends on provider |
| `SELECT NEW DTO` | Strongly typed result, easy to pass across layers | Needs matching constructor; changing SELECT requires updating DTO |
| Entity | Managed identity and business methods | Can over-fetch; unsuitable for reports needing only a few fields |

For an endpoint repeatedly using the same projection, a constructor DTO is usually easier to maintain than `Object[]` arrays.

---

## 8. DISTINCT: Selecting Non-Duplicate Results

Suppose you want the names of all customers who have placed at least one order:

~~~java
List<String> names = em.createQuery(
        """
        SELECT o.customer.fullName
        FROM PurchaseOrder o
        """,
        String.class
    )
    .getResultList();
~~~

With the illustrative data:

~~~text
An
An
Bình
~~~

Adding `DISTINCT`:

~~~java
List<String> names = em.createQuery(
        """
        SELECT DISTINCT o.customer.fullName
        FROM PurchaseOrder o
        """,
        String.class
    )
    .getResultList();
~~~

Result values:

~~~text
An
Bình
~~~

**Note:** distinct names do not equate to distinct customers. If two different customers share the name "An", `SELECT DISTINCT c.fullName` will collapse them into a single string. If you need to distinguish individual customers, select the entity/ID or a DTO containing the ID.

### 8.1. DISTINCT Root Entities When Joining Collections

Suppose Order 101 has two `OrderLine` instances:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN o.lines l
        WHERE l.productCode = :sku
        """,
        PurchaseOrder.class
    )
    .setParameter("sku", "BOOK-101")
    .getResultList();
~~~

If an Order has multiple matching lines, the join can produce multiple intermediate rows for the same Order. `DISTINCT` expresses the intent to return **unique Orders**.

Deduplication details between SQL and entity materialization can vary by provider/version, especially with collection fetch joins. Do not assume `DISTINCT` always eliminates join overhead at the database or automatically optimizes every pagination scenario.

### 8.2. DISTINCT with Multiple Scalar Expressions

~~~jpql
SELECT DISTINCT o.status, o.totalAmount
FROM PurchaseOrder o
~~~

Each **pair** `(status, totalAmount)` is evaluated for deduplication, not each column independently.

Example:

~~~text
(PAID, 300000)
(PAID, 300000)
(NEW, 300000)
~~~

After `DISTINCT`:

~~~text
(PAID, 300000)
(NEW, 300000)
~~~

Do not expect `DISTINCT` to group solely by `status` while picking an arbitrary `totalAmount`; if you want one row per status with the total amount, use `GROUP BY` and an aggregate.

### 8.3. DISTINCT and ORDER BY

Combining `DISTINCT` with `ORDER BY` has restrictions on which expressions can be used for sorting depending on JPQL, provider, and SQL dialect rules. For specialized projections, prefer sorting by selected values or verify compatibility with your actual DBMS. Do not assume a `DISTINCT` query selecting a few scalars can `ORDER BY` any non-selected column across all DBMSs.

---

## 9. How Does JOIN Affect the Selected Results?

JPQL JOIN allows combining related objects via associations:

~~~jpql
SELECT o.id, c.fullName
FROM PurchaseOrder o
JOIN o.customer c
~~~

`JOIN o.customer c` navigates the `customer` attribute of `PurchaseOrder` instead of writing a foreign key join condition with SQL column names such as:

~~~sql
-- SQL:
FROM purchase_orders o
JOIN customers c ON o.customer_id = c.id
~~~

The JPA provider relies on the `@ManyToOne` mapping to know how to join.

### 9.1. JOIN Does Not Determine Return Type — SELECT Does

Same `FROM/JOIN`:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
~~~

returns `PurchaseOrder`.

~~~jpql
SELECT c.fullName
FROM PurchaseOrder o
JOIN o.customer c
~~~

returns `String`.

~~~jpql
SELECT o.id, c.fullName
FROM PurchaseOrder o
JOIN o.customer c
~~~

returns multiple items, typically `Object[]`.

~~~jpql
SELECT NEW com.example.sales.dto.OrderSummary(
    o.id, c.fullName, o.status, o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
~~~

returns `OrderSummary`.

Therefore, when debugging result types, start at the **SELECT clause** rather than looking only at `FROM` or `JOIN`.

### 9.2. INNER JOIN and LEFT JOIN

If an association can be null, `INNER JOIN` typically excludes rows without a related object, while `LEFT JOIN` preserves the left-hand row and sets the related side to null.

In the sample Order–Customer model, `customer` is declared `optional = false`, so every valid Order must have a Customer. To illustrate `LEFT JOIN` more clearly, use the `o.lines` collection which can be empty:

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id, l.productCode
        FROM PurchaseOrder o
        LEFT JOIN o.lines l
        ORDER BY o.id
        """,
        Object[].class
    )
    .getResultList();
~~~

For an Order with two lines, two rows appear for that same Order. For an Order with no lines yet, `LEFT JOIN` can return one row where `productCode` is null.

Conceptual example:

| Order ID | productCode |
|---:|---|
| 101 | BOOK-101 |
| 101 | BOOK-102 |
| 102 | BOOK-103 |
| 103 | null |

If you used `JOIN o.lines l` (inner join), Order 103 without lines would not appear.

### 9.3. Row Count Can Increase Due to Collection Joins

If an Order has 5 lines, the query:

~~~jpql
SELECT o.id, l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

can return 5 rows for that Order. This is expected: each row represents a combination `Order × OrderLine`.

If the goal is **one row per Order** with the line count, use an aggregate:

~~~jpql
SELECT o.id, COUNT(l)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
~~~

The result for an Order without lines is a count of 0, instead of receiving an `Object[]` with `productCode = null` and counting manually.

### 9.4. FETCH JOIN Is for Entity Graphs, Not Scalar Projections

Example loading Orders together with lines:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        """,
        PurchaseOrder.class
    )
    .getResultList();
~~~

`JOIN FETCH` is used to load an association as part of the fetch plan of the selected entity. It is **different** from a regular join serving a scalar projection:

~~~jpql
SELECT o.id, l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

Do not blindly add `JOIN FETCH` when using `SELECT NEW DTO(...)` or selecting scalars, because fetch joins have rules tied to the returned owning entity and may trigger provider errors or obscure the query. For DTOs, a regular `JOIN` is the right choice.

---

## 10. Functions and Expressions in SELECT

Beyond property paths, JPQL allows selecting computed expressions or functions.

### 10.1. CONCAT, UPPER, and LOWER

~~~java
List<String> labels = em.createQuery(
        """
        SELECT CONCAT(c.fullName, ' <', c.email, '>')
        FROM Customer c
        ORDER BY c.fullName
        """,
        String.class
    )
    .getResultList();
~~~

This example passes multiple arguments to `CONCAT`; exact interpretation depends on the specification version/provider. For maximum portability across older JPA versions, you can nest `CONCAT(CONCAT(...), ...)` or format labels at the Java layer.

Other standard functions:

~~~jpql
SELECT UPPER(c.fullName)
FROM Customer c
~~~

~~~jpql
SELECT LOWER(c.email)
FROM Customer c
~~~

The result is typically `String`.

### 10.2. COALESCE

When an expression can be null, `COALESCE` picks the first non-null value:

~~~jpql
SELECT COALESCE(c.email, 'unknown@example.com')
FROM Customer c
~~~

In the illustrative schema, `email` is `NOT NULL`, so `COALESCE` is unnecessary there. For truly optional fields, it is useful in projections and reports.

Do not use `COALESCE` as a way to hide invalid data that business logic ought to detect.

### 10.3. CASE WHEN

Example creating labels by status:

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id,
               CASE
                   WHEN o.status = :paid THEN 'Đã thanh toán'
                   WHEN o.status = :cancelled THEN 'Đã hủy'
                   ELSE 'Đang xử lý'
               END
        FROM PurchaseOrder o
        """,
        Object[].class
    )
    .setParameter("paid", OrderStatus.PAID)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .getResultList();
~~~

Each row contains:

- `row[0]`: `Long`.
- `row[1]`: `String` display label.

If localization is needed and messages vary by locale, it is usually better to return the enum/state and translate it in the presentation layer. This `CASE` query merely illustrates a selection expression.

### 10.4. Arithmetic Operations

~~~jpql
SELECT o.id,
       o.totalAmount,
       o.totalAmount * 2
FROM PurchaseOrder o
~~~

Arithmetic expressions should respect data type compatibility and precision. With `BigDecimal`, database precision, scale, and operator behavior can affect the returned type/value.

### 10.5. Expressions and Java Attribute Names

Do not write SQL column names inside expressions:

~~~jpql
-- Incorrect for the declared property name:
SELECT o.total_amount
FROM PurchaseOrder o
~~~

Use:

~~~jpql
SELECT o.totalAmount
FROM PurchaseOrder o
~~~

If you need DBMS-specific SQL functions, JPA provides `FUNCTION(...)` or provider extensions, though that reduces portability and is not required to understand basic `SELECT` selection.

---

## 11. Aggregate Functions: COUNT, SUM, AVG, MIN, MAX

JPQL supports aggregate expressions when you want a summarized value rather than individual entities.

### 11.1. COUNT Returns Long

~~~java
Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o",
        Long.class
    )
    .getSingleResult();
~~~

With the three sample Orders, the result is `3L`. **In JPQL, `COUNT` has return type `Long`**, not `Integer`, even when the count is small.

Incorrect:

~~~java
// Do not cast count to Integer.
Integer count = (Integer) em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o"
).getSingleResult();
~~~

This can throw a `ClassCastException`.

### 11.2. SUM on BigDecimal

~~~java
BigDecimal total = em.createQuery(
        """
        SELECT SUM(o.totalAmount)
        FROM PurchaseOrder o
        WHERE o.status = :status
        """,
        BigDecimal.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
~~~

With orders 102 = 300000 and 103 = 180000, the total is 480000.

However, if there are no matching rows, `SUM(...)` can return `null`, whereas `COUNT(...)` returns `0`. When a default value is needed:

~~~java
BigDecimal totalOrZero = em.createQuery(
        """
        SELECT COALESCE(
            SUM(o.totalAmount),
            :zero
        )
        FROM PurchaseOrder o
        WHERE o.status = :status
        """,
        BigDecimal.class
    )
    .setParameter("zero", BigDecimal.ZERO)
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
~~~

Choose the `:zero` parameter type compatible with the aggregate expression and verify it on your provider.

### 11.3. AVG Typically Returns Double

~~~java
Double average = em.createQuery(
        """
        SELECT AVG(o.totalAmount)
        FROM PurchaseOrder o
        """,
        Double.class
    )
    .getSingleResult();
~~~

Under JPQL's aggregate typing rules, `AVG` typically returns `Double`, even when the source attribute is another numeric type. When accounting precision is required, design rounding and averaging explicitly instead of defaulting to `Double` for monetary data.

### 11.4. MIN and MAX

~~~java
BigDecimal maxTotal = em.createQuery(
        "SELECT MAX(o.totalAmount) FROM PurchaseOrder o",
        BigDecimal.class
    )
    .getSingleResult();
~~~

`MIN`/`MAX` return a value matching the input expression type when matching rows exist. On an empty set, they can return `null`.

Overview table:

| Expression | Common JPQL Result Type | When No Matching Values Exist |
|---|---|---|
| `COUNT(o)` | `Long` | 0 |
| `SUM(o.totalAmount)` when BigDecimal | `BigDecimal` | null |
| `AVG(o.totalAmount)` | `Double` | null |
| `MIN(o.totalAmount)` | `BigDecimal` | null |
| `MAX(o.totalAmount)` | `BigDecimal` | null |

For `SUM` on certain integer or floating-point types, JPA return type rules may differ from the source field type. Do not guess types; use types compliant with the specification and check your provider/version.

---

## 12. Selecting Multiple Aggregates Together

To get one row containing the order count and total amount:

~~~java
Object[] result = em.createQuery(
        """
        SELECT COUNT(o), SUM(o.totalAmount)
        FROM PurchaseOrder o
        """,
        Object[].class
    )
    .getSingleResult();

Long orderCount = (Long) result[0];
BigDecimal sum = (BigDecimal) result[1];
~~~

Here the `SELECT` clause has two expressions, so the result is `Object[]`, even though it returns only **one aggregate row**.

Do not confuse:

- **Number of result rows:** one row.
- **Number of expressions** in the row: two.
- **Java type** of the row: `Object[]`.

If you want a DTO:

~~~java
package com.example.sales.dto;

import java.math.BigDecimal;

public record OrderTotals(
    Long orderCount,
    BigDecimal totalAmount
) {}
~~~

JPQL:

~~~java
OrderTotals totals = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.OrderTotals(
            COUNT(o),
            SUM(o.totalAmount)
        )
        FROM PurchaseOrder o
        """,
        OrderTotals.class
    )
    .getSingleResult();
~~~

When the table has no Orders, `orderCount` can be `0L` and `totalAmount` will be `null`. The DTO or service must handle these semantics if the caller expects a total of `0`.

---

## 13. GROUP BY: One Result Row per Group

For example, needing a summary table of order count and revenue by status:

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.status,
               COUNT(o),
               SUM(o.totalAmount)
        FROM PurchaseOrder o
        GROUP BY o.status
        ORDER BY o.status
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    OrderStatus status = (OrderStatus) row[0];
    Long count = (Long) row[1];
    BigDecimal total = (BigDecimal) row[2];

    System.out.println(status + ": " + count + ", " + total);
}
~~~

With the illustrative data:

| status | COUNT(o) | SUM(totalAmount) |
|---|---:|---:|
| NEW | 1 | 120000 |
| PAID | 2 | 480000 |

There is no `CANCELLED` group because there are no `CANCELLED` orders, unless the query sources an external status set and `LEFT JOIN`s/merges results appropriately.

### 13.1. Selecting Non-Aggregate Attributes Requires Proper GROUP BY

An incomplete query:

~~~jpql
SELECT c.fullName, COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
~~~

If you want one row per customer name, you must use a valid `GROUP BY`:

~~~jpql
SELECT c.fullName, COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
GROUP BY c.fullName
~~~

However, if two customers share the same name, they are merged into a single group. To group by distinct customers, use identity:

~~~jpql
SELECT c.id, c.fullName, COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
GROUP BY c.id, c.fullName
ORDER BY c.id
~~~

Non-aggregate expressions in `SELECT` must obey the `GROUP BY` rules of JPQL/DBMS. Do not assume the database will arbitrarily pick a value for an ungrouped column.

### 13.2. Aggregate DTO per Customer

DTO:

~~~java
package com.example.sales.dto;

import java.math.BigDecimal;

public record CustomerOrderStats(
    Long customerId,
    String customerName,
    Long orderCount,
    BigDecimal totalAmount
) {}
~~~

Query:

~~~java
List<CustomerOrderStats> stats = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.CustomerOrderStats(
            c.id,
            c.fullName,
            COUNT(o),
            SUM(o.totalAmount)
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        GROUP BY c.id, c.fullName
        ORDER BY c.id
        """,
        CustomerOrderStats.class
    )
    .getResultList();
~~~

A single DTO can combine two scalar fields with two aggregate expressions; there is no need to create a `CustomerOrderStats` entity just to receive a report.

### 13.3. HAVING Filters Groups, WHERE Filters Rows

For example, showing only customers with at least two orders:

~~~jpql
SELECT c.id, c.fullName, COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
GROUP BY c.id, c.fullName
HAVING COUNT(o) >= :minimumOrders
~~~

Difference:

- `WHERE` filters rows before grouping.
- `GROUP BY` forms groups.
- `HAVING` filters groups based on aggregates/group conditions.
- `SELECT` determines the final values in each result row.

Do not use a DTO constructor alias as an entity path in `WHERE`/`HAVING`. Aggregate components must be expressed properly in JPQL syntax.

### 13.4. LEFT JOIN to Preserve Groups with Count 0

If you want to list every `Customer` even if they have no `Order`s:

~~~jpql
SELECT c.id, c.fullName, COUNT(o)
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id, c.fullName
ORDER BY c.id
~~~

Here, a `Customer` with no orders still appears with `COUNT(o) = 0`.

If you replace `COUNT(o)` with `COUNT(*)`, check supported syntax and semantics with `LEFT JOIN`; in portable JPQL, `COUNT(o)` clearly expresses counting non-null `o` entities, making it suitable for counting orders.

---

## 14. `getResultList()`, `getSingleResult()`, and Result Types

Selecting an entity, a scalar, or multiple items **does not determine** whether to use the single-row or multi-row retrieval API. Row count depends on what the query actually returns.

### 14.1. `getResultList()` for 0..N Rows

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.status = :status
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.CANCELLED)
    .getResultList();
~~~

If there are no `CANCELLED` orders, `getResultList()` returns an **empty list**, never `null`.

With scalars:

~~~java
List<Long> ids = em.createQuery(
        """
        SELECT o.id
        FROM PurchaseOrder o
        WHERE o.status = :status
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.CANCELLED)
    .getResultList();
~~~

Similarly, if no rows match, the result is an empty list.

### 14.2. `getSingleResult()` for Exactly One Row

~~~java
PurchaseOrder order = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", 101L)
    .getSingleResult();
~~~

If the query returns:

- 0 rows: `getSingleResult()` normally throws `NoResultException`.
- Exactly 1 row: returns that element.
- More than 1 row: throws `NonUniqueResultException`.

Thus `getSingleResult()` differs from `EntityManager.find()`: `find()` returns `null` when a PK is not found, whereas `getSingleResult()` signals missing rows via an exception per the rules above.

You can use `getResultStream().findFirst()` or `getSingleResultOrNull()` in JPA versions that support it when appropriate, though you must understand ordering and semantics before treating the first result as sufficient. For example, `findFirst()` on a query without `ORDER BY` may pick an arbitrary row.

### 14.3. Do Aggregates Always Produce One Result Row?

For:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
~~~

`COUNT` without `GROUP BY` returns a single aggregate value, even when the table is empty (0).

However:

~~~jpql
SELECT o.status, COUNT(o)
FROM PurchaseOrder o
GROUP BY o.status
~~~

returns **multiple rows** — one row for each status group present. Do not use `getSingleResult()` on a grouped query unless guaranteed to have only one group.

### 14.4. Multi-Expression Projections and `getSingleResult()`

~~~java
Object[] result = em.createQuery(
        """
        SELECT o.id, o.totalAmount
        FROM PurchaseOrder o
        WHERE o.id = :id
        """,
        Object[].class
    )
    .setParameter("id", 101L)
    .getSingleResult();
~~~

The result is `Object[]` even though only one Order is returned. Returning 1 row does not turn multiple expressions into a single scalar.

---

## 15. Type-Safe Queries and Type Casting

Using `TypedQuery<T>` lets Java know the type **of each row**:

~~~java
TypedQuery<PurchaseOrder> q1 = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

TypedQuery<BigDecimal> q2 = em.createQuery(
    "SELECT o.totalAmount FROM PurchaseOrder o",
    BigDecimal.class
);

TypedQuery<Object[]> q3 = em.createQuery(
    "SELECT o.id, o.status FROM PurchaseOrder o",
    Object[].class
);

TypedQuery<OrderSummary> q4 = em.createQuery(
    """
    SELECT NEW com.example.sales.dto.OrderSummary(
        o.id, c.fullName, o.status, o.totalAmount
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    """,
    OrderSummary.class
);
~~~

Corresponding table:

| JPQL SELECT | Type of One Result Row | TypedQuery |
|---|---|---|
| `SELECT o` | `PurchaseOrder` | `TypedQuery<PurchaseOrder>` |
| `SELECT o.id` | `Long` | `TypedQuery<Long>` |
| `SELECT o.totalAmount` | `BigDecimal` | `TypedQuery<BigDecimal>` |
| `SELECT o.id, o.status` | `Object[]` | `TypedQuery<Object[]>` |
| `SELECT NEW ...OrderSummary(...)` | `OrderSummary` | `TypedQuery<OrderSummary>` |
| `SELECT COUNT(o)` | `Long` | `TypedQuery<Long>` |
| `SELECT c.id, COUNT(o) ... GROUP BY...` | `Object[]` | `TypedQuery<Object[]>` |

### 15.1. TypedQuery Does Not Validate All JPQL at Java Compile Time

The Java compiler knows `q2` returns `BigDecimal`, but the JPQL passed to `createQuery(...)` is still a **string**. If an entity/field name or constructor signature is wrong, the error may only surface during query initialization or execution.

Therefore:

- Use IDE/tooling with JPQL awareness if available.
- Write integration tests for important queries.
- If stronger path type safety is desired, consider the Criteria API with the JPA static metamodel or compatible query DSLs.
- Do not rely solely on generic types to assume JPQL syntax and types are correct.

### 15.2. Do Not Use Raw `Query` Casually

~~~java
Query raw = em.createQuery(
    "SELECT o.id FROM PurchaseOrder o"
);

Object result = raw.getSingleResult();
~~~

This works, but the caller must cast. For queries with a known type, `TypedQuery<Long>` expresses intent much better.

---

## 16. Pagination and Sorting of Projections

The Order list can grow very large. JPQL allows pagination via the query API:

~~~java
List<OrderSummary> page = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.OrderSummary(
            o.id,
            c.fullName,
            o.status,
            o.totalAmount
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderSummary.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

Here:

- `setFirstResult(0)` starts at the first element (0-based).
- `setMaxResults(20)` limits to at most 20 elements.
- `ORDER BY` keeps ordering stable; adding `o.id` acts as a tie-breaker when creation timestamps match.
- Constructor projection fetches only the fields needed for the list instead of forcing the entire entity graph to load.

### 16.1. Why Avoid Collection FETCH JOIN When Paginating?

If a query fetch-joins `o.lines`, an Order with multiple lines inflates the intermediate SQL row count. The provider may have to perform distinct/deduplication in memory or issue warnings/restrict accurate pagination.

For an order listing screen, **a DTO projection of Order and Customer** is usually much easier to paginate. If line details are needed for a specific Order, run a separate query or use an appropriate fetch strategy in the detail view.

### 16.2. Separate COUNT Query for Total Elements

To display the total number of `PAID` Orders:

~~~java
Long totalRows = em.createQuery(
        """
        SELECT COUNT(o)
        FROM PurchaseOrder o
        WHERE o.status = :status
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
~~~

Fetching a result page and the total row count are typically two separate queries. Keep read-time consistency in mind if other transactions insert or delete Orders between the two queries; transaction isolation determines the observed consistency.

---

## 17. Selecting NULL Expressions and Reading Results

Not every scalar projection is non-null. For example, with `LEFT JOIN`:

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id, l.productCode
        FROM PurchaseOrder o
        LEFT JOIN o.lines l
        """,
        Object[].class
    )
    .getResultList();
~~~

If an Order has no lines:

~~~java
Long orderId = (Long) row[0];
String productCode = (String) row[1]; // May be null.
~~~

Casting `null` to a Java reference type does not throw `ClassCastException`, but calling `productCode.length()` without checking will throw a `NullPointerException`.

### 17.1. Primitive DTO Constructors Can Encounter Nulls

Suppose a DTO has a constructor accepting `long` or `double`, yet the JPQL expression can evaluate to `null`. The provider cannot pass `null` into a primitive parameter normally.

When a projection might lack a value, prefer appropriate wrapper types (`Long`, `Double`) or `COALESCE` with clear semantics.

Example:

~~~java
public record OptionalProductLabel(
    Long orderId,
    String productCode
) {}
~~~

And:

~~~java
public record CountByOrder(
    Long orderId,
    Long lineCount
) {}
~~~

With `COUNT(l)` and `LEFT JOIN`, `lineCount` is `0L` when there are no lines, not `null`.

### 17.2. NULL in Aggregates

When no matching records exist:

- `COUNT(...)` -> `0L`.
- `SUM(...)`, `AVG(...)`, `MIN(...)`, `MAX(...)` -> typically `null`.

Do not pass a potentially null aggregate result directly into `new BigDecimal(...)` without checking first.

---

## 18. Writing Clear Code When Multiple Columns Are Needed

There are three ways to implement an order listing use case:

### 18.1. Approach A — Select Entity

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        ORDER BY o.createdAt DESC
        """,
        PurchaseOrder.class
    )
    .getResultList();
~~~

**Advantages:** Provides entities and business methods, usable further within the transaction.

**Disadvantages:** If only four fields are needed for display, may load more state than necessary; accessing `o.customer.fullName` may generate extra SQL depending on fetch settings.

### 18.2. Approach B — Select `Object[]`

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT o.id, c.fullName, o.status, o.totalAmount
        FROM PurchaseOrder o
        JOIN o.customer c
        """,
        Object[].class
    )
    .getResultList();
~~~

**Advantages:** Quick for testing queries, no DTO class needed.

**Disadvantages:** Depends on positional indices and casts, hard to read in large services, error-prone when reordering expressions.

### 18.3. Approach C — Constructor DTO

~~~java
List<OrderSummary> rows = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.OrderSummary(
            o.id, c.fullName, o.status, o.totalAmount
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        """,
        OrderSummary.class
    )
    .getResultList();
~~~

**Advantages:** Meaningful return type, convenient for APIs, reduces entity graph leakage and casting bugs in consuming layers.

**Disadvantages:** Requires maintaining the DTO constructor alongside the query and verifying provider support for the chosen DTO type.

### 18.4. Choosing by Goal

| Goal | Typically Appropriate Choice |
|---|---|
| Update an Order's status in a transaction | Entity `SELECT o` or `find()` |
| Fetch a list of IDs | Scalar `SELECT o.id` |
| Fetch a list of total amounts | Scalar `SELECT o.totalAmount` |
| Short ad-hoc report | `Object[]` or `Tuple` |
| List API with 4–8 fixed fields | Constructor DTO |
| Report grouped by customer and status | Aggregate + `GROUP BY` + DTO/`Object[]` |
| Need an object graph with associations | Entity query with explicit fetch plan |
| Complex query needing type-safe paths | Criteria API/static metamodel or query DSL |

---

## 19. Common Mistakes

### Mistake 1 — Using SQL Table/Column Names in JPQL

~~~jpql
-- Invalid if the entity name is PurchaseOrder:
SELECT total_amount FROM purchase_orders
~~~

Fix:

~~~jpql
SELECT o.totalAmount FROM PurchaseOrder o
~~~

### Mistake 2 — Using `TypedQuery<Entity>` for Multiple Scalars

~~~java
em.createQuery(
    "SELECT o.id, o.status FROM PurchaseOrder o",
    PurchaseOrder.class
);
~~~

You cannot assume two expressions construct a `PurchaseOrder`.

Fix:

~~~java
em.createQuery(
    "SELECT o.id, o.status FROM PurchaseOrder o",
    Object[].class
);
~~~

or a corresponding `SELECT NEW` DTO.

### Mistake 3 — Casting `COUNT` to `Integer`

~~~java
Integer count = (Integer) em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o"
).getSingleResult();
~~~

Wrong type; standard `COUNT` returns `Long`.

### Mistake 4 — Reordering SELECT Without Updating Array Indices

If JPQL changes `SELECT o.id, o.status` to `SELECT o.status, o.id`, casts on `row[0]`/`row[1]` must change accordingly. DTOs catch order/type mismatches much more clearly.

### Mistake 5 — Assuming Scalar Projections Are Managed Entities

~~~java
BigDecimal total = em.createQuery(
    "SELECT o.totalAmount FROM PurchaseOrder o",
    BigDecimal.class
).getSingleResult();
~~~

`total` is a value, not a managed entity. Reassigning the Java variable does not update `PurchaseOrder`.

### Mistake 6 — `SELECT NEW` With Mismatched Constructor

Wrong package in class name, missing constructor, or mismatched parameter order/types will cause the query to fail.

### Mistake 7 — Joining a Collection and Expecting One Row per Order

~~~jpql
SELECT o.id, l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

An Order with N lines can produce N rows. If you need one row per Order, use `DISTINCT`/aggregates or an appropriate projection structure.

### Mistake 8 — Confusing `JOIN` and `JOIN FETCH`

`JOIN` filters or combines data; `FETCH JOIN` loads associations for entity queries. Do not blindly add `FETCH` to scalar/DTO projections.

### Mistake 9 — Using `DISTINCT` on Names and Thinking Customers Are Deduplicated

Two Customers with the same name will be merged. Use entity identity/ID when distinguishing individual entities.

### Mistake 10 — Omitting `ORDER BY` When Paginating

Without explicit ordering, pages can shuffle when the database picks a different plan or data changes. Use stable `ORDER BY`, preferring a unique tie-breaker.

### Mistake 11 — Using `getSingleResult` for Queries That May Return Multiple Rows

If multiple Orders match, `NonUniqueResultException` is thrown. If none match, `NoResultException` is thrown. Choose the API matching actual expected cardinality.

### Mistake 12 — Ignoring `NULL` in `LEFT JOIN` or Aggregates

A scalar `String` on the optional side can be `null`; `SUM`/`AVG`/`MIN`/`MAX` can be `null` over an empty set. Use wrapper types/`COALESCE` or check according to business semantics.

### Mistake 13 — Thinking `TypedQuery` Guarantees Query Correctness at Compile Time

The JPQL string can still contain wrong fields, aliases, or constructors. Java generics do not replace runtime validation or integration tests.

### Mistake 14 — Exposing Entities Directly to JSON APIs Just Because `SELECT o` Is Convenient

Entities may contain lazy associations, bidirectional reference cycles, and fields that should not be exposed. Use DTOs/projections per the API contract.

### Mistake 15 — Assuming Projection SQL Looks Like `SELECT *`

The JPA provider generates SQL based on mappings and expressions, potentially adding joins/columns to satisfy semantics. Do not reason purely from JPQL syntax while ignoring SQL logs/plans, especially for aggregates, joins, and fetch behavior.

---

## 20. Step-by-Step Walkthrough

Suppose the requirement is to build a "Paid Orders List" page showing: ID, customer name, total amount, and creation date.

### Step 1: Identify the Result Type

This is a **read-only list** with a few attributes from `Order` and `Customer`. No managed entities are needed for editing on this screen.

### Step 2: Choose a DTO

~~~java
package com.example.sales.dto;

import java.math.BigDecimal;
import java.time.Instant;

public record PaidOrderRow(
    Long orderId,
    String customerName,
    BigDecimal totalAmount,
    Instant createdAt
) {}
~~~

### Step 3: Write JPQL `SELECT NEW`

~~~java
TypedQuery<PaidOrderRow> query = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.PaidOrderRow(
            o.id,
            c.fullName,
            o.totalAmount,
            o.createdAt
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        WHERE o.status = :paid
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        PaidOrderRow.class
    );

query.setParameter("paid", OrderStatus.PAID);
query.setFirstResult(0);
query.setMaxResults(20);

List<PaidOrderRow> page = query.getResultList();
~~~

### Step 4: Add a Count Query When Total Pages Are Needed

~~~java
Long total = em.createQuery(
        """
        SELECT COUNT(o)
        FROM PurchaseOrder o
        WHERE o.status = :paid
        """,
        Long.class
    )
    .setParameter("paid", OrderStatus.PAID)
    .getSingleResult();
~~~

### Step 5: Read Results via DTO Fields

~~~java
for (PaidOrderRow row : page) {
    System.out.println(
        row.orderId()
        + " | " + row.customerName()
        + " | " + row.totalAmount()
        + " | " + row.createdAt()
    );
}
~~~

There is no longer a need to remember `row[0]` through `row[3]`, no need to load the `lines` collection, and the DTO has a clean shape for API responses.

### Step 6: When Modifying an Order, Use a Separate Entity Query

A status-update use case:

~~~java
@Transactional
public void cancelOrder(Long id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new IllegalArgumentException(
            "Không tìm thấy đơn hàng"
        );
    }

    order.changeStatus(OrderStatus.CANCELLED);
}
~~~

This example assumes proper business status validation at the appropriate layer; the point is showing that **projections for reading** and **managed entities for writing** are two distinct needs. Do not load a DTO and expect JPA dirty checking to persist changes made to that DTO.

---

## 21. Practice Exercises

### Exercise 1 — Determine Result Types

Given four JPQL queries:

~~~jpql
SELECT o FROM PurchaseOrder o
SELECT o.id FROM PurchaseOrder o
SELECT o.id, o.status FROM PurchaseOrder o
SELECT COUNT(o) FROM PurchaseOrder o
~~~

Identify the appropriate Java type for each result row and declare the corresponding `TypedQuery<T>`.

**Hint:** `PurchaseOrder`, `Long`, `Object[]`, `Long`.

### Exercise 2 — `Object[]` with Three Expressions

Write JPQL returning `o.id`, `o.status`, and `o.totalAmount`. Write a `for` loop extracting values using the correct indices and types of `Object[]`.

**Hint:** the `SELECT` order determines `row[0]`/`row[1]`/`row[2]`.

### Exercise 3 — Constructor DTO

Create `OrderSummary(Long id, String customerName, BigDecimal amount)` and use `SELECT NEW` to return one DTO per Order.

**Hint:** fully qualified class name and constructor must match parameter count, order, and types.

### Exercise 4 — Duplicate Values When Selecting Scalars

Given three Orders: two belonging to Customer An, one belonging to Customer Bình. Query:

~~~jpql
SELECT o.customer.fullName FROM PurchaseOrder o
~~~

How many rows are returned? To get unique names, what must be added? If two Customers have the same name, does `DISTINCT` on the name reflect two distinct customers?

### Exercise 5 — Collection JOIN

One Order has two lines, another Order has none. Compare the results of:

~~~jpql
SELECT o.id, l.productCode
FROM PurchaseOrder o JOIN o.lines l
~~~

and:

~~~jpql
SELECT o.id, l.productCode
FROM PurchaseOrder o LEFT JOIN o.lines l
~~~

**Hint:** `INNER JOIN` drops the Order without lines, `LEFT JOIN` keeps the Order and returns `null` for the line side.

### Exercise 6 — COUNT and SUM

Write a query returning both total Order count and sum of `totalAmount`. What is the type of each component? If the table is empty, do `COUNT` and `SUM` have the same default value?

### Exercise 7 — GROUP BY Customer

Write JPQL returning one row per Customer: `customerId`, `customerName`, and Order count. Ensure customers without Orders still appear with 0.

**Hint:** start from `Customer c LEFT JOIN c.orders o`, `COUNT(o)`, `GROUP BY c.id, c.fullName`.

### Exercise 8 — Entity or DTO?

One screen only displays ID, customer name, and total amount. Another service needs to confirm delivery of an Order and update its status.

Choose either entity `SELECT` or DTO for each use case, explaining the roles of the persistence context and dirty checking.

### Exercise 9 — Pagination

Write a query retrieving the 25 newest `PAID` orders, sorted by `createdAt DESC` and `id DESC`. Why should `ORDER BY` not be omitted?

### Exercise 10 — Null in LEFT JOIN

Write a DTO containing Order ID and a line's `productCode`. When an Order has no lines, what value can `productCode` hold? What happens if the DTO calls `productCode.length()` without checking?

### Exercise 11 — Wrong COUNT Type

A developer writes:

~~~java
TypedQuery<Integer> q = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Integer.class
);
~~~

Identify why this is incorrect and fix it to the right type.

### Exercise 12 — Tuple and Criteria

Use `CriteriaQuery<Tuple>` to select `id` and `totalAmount` of `PurchaseOrder` with aliases `orderId` and `amount`. Read each value using `Tuple.get(alias, type)`.

---

## 22. Key Takeaways

- **JPQL SELECT determines the type of each result row**: entity, scalar, or multiple expressions.
- `SELECT o` returns an **entity**; entities are managed by the persistence context within an active scope and can participate in dirty checking.
- `SELECT o.id` or `SELECT o.totalAmount` returns an **attribute value** matching the Java type of the expression, not an entity.
- `SELECT o.id, o.status` has **multiple select items**; the common result shape is `Object[]` with positions matching the `SELECT` order.
- You can mix entities and scalars in one `Object[]`, e.g., `SELECT o, c.fullName`; the entity element retains its own JPA semantics.
- **`SELECT NEW fully.qualified.Dto(...)`** creates a DTO projection with a constructor matching types and order; DTOs are not automatically managed by JPA.
- `Tuple` supports reading multiple expressions by alias or position; support for `Tuple` in string JPQL depends on version/provider, while `CriteriaQuery<Tuple>` is an explicit option in the Criteria API.
- **`JOIN` does not determine the return type**. `SELECT` does; collection `JOIN`s can multiply row counts.
- **`DISTINCT` deduplicates based on the selected results**, rather than replacing proper business identity determination.
- `COUNT` returns `Long`; other aggregates have their own type/null rules; multiple aggregates in the same `SELECT` still form a multi-item result.
- `GROUP BY` and `HAVING` are for grouped reports; to group by unique Customer, use ID rather than just name.
- `getResultList()` returns a list (possibly empty); `getSingleResult()` expects a single row and may throw exceptions.
- Parameterize `TypedQuery<T>` by the type of **one result row**, not by the entity in the `FROM` clause.
- For read-only APIs and pagination, DTO projections are usually advantageous; for state-mutating use cases, managed entities and transactions are needed.

**Conclusion:** In JPQL, begin by asking **"What does each result row need to represent?"** If you need an object with identity and a managed lifecycle, select an entity. If you only need a single value, select an attribute or scalar expression. If you need multiple values, use `Object[]` for quick tasks or `Tuple`/DTOs for cleaner code. Understanding the exact result type of `SELECT` helps you write accurate queries, avoid redundant data loading, and prevent confusing read models with managed entities.
