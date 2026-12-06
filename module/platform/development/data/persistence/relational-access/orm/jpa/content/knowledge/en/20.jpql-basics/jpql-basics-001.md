# JPQL Queries by Entity and Attributes Instead of Table and Column Names

In Java applications using JPA, data is stored in relational database tables and columns, but application code typically works with **entity classes**, **Java attributes**, and **associations**. JPQL (*Jakarta Persistence Query Language*, formerly commonly known as *Java Persistence Query Language*) is JPA's object-oriented query language: it allows you to describe data read and modification requests based on the **entity model**, rather than writing raw SQL based on table names, column names, or foreign keys.

For example, if Java has a `SalesOrder` entity with an `orderNumber` attribute, while the database has a `sales_order` table and an `order_no` column, a valid JPQL query is:

```java
String jpql = """
    select o
    from SalesOrder o
    where o.orderNumber = :orderNumber
    """;
```

Not:

```sql
-- This is SQL, not JPQL:
SELECT *
FROM sales_order
WHERE order_no = ?;
```

**Core principle:** When writing JPQL, think "which **entities** am I querying, by which **attributes**, and through which **associations**?" instead of "which tables do I need to join using which FK columns?".

This lesson belongs to the **JPQL Basics** chapter of the *Data Persistence Relational Access ORM JPA* module. The content progresses from how JPA maps entities to tables, SELECT/FROM/WHERE syntax, identification variables, property path expressions, association-based JOINs, parameter binding, projections, aggregates, sorting, and pagination to real-world pitfalls when accidentally writing SQL under the guise of JPQL.

## 1. Quick Comparison Between JPQL and SQL

| Feature | JPQL | SQL |
|---|---|---|
| Target queried | Entities, persistent attributes, and associations of the JPA model | Database tables, views, columns, and foreign keys |
| Name in `FROM` | Entity name, e.g., `SalesOrder` | Table name, e.g., `sales_order` |
| Attribute in `WHERE` | `o.orderNumber` | `order_no` |
| Traversing relationships | `o.customer.customerName` or `join o.customer c` | `JOIN customer c ON o.customer_id = c.id` |
| Common results | Managed entities, scalars, tuples, DTOs via constructor expressions | Relational rows/columns or result sets |
| Translation to SQL | JPA provider translates according to mapping/dialect | SQL sent directly to the DB |
| DB portability | Better within standard JPQL semantics | Depends on SQL dialect syntax |
| API used | `EntityManager.createQuery(...)` | `EntityManager.createNativeQuery(...)` or JDBC |
| `SELECT *` | Not valid syntax for selecting an entire entity | Common, though not always optimal |
| Limitations | Can only query what the JPA model can express in JPQL | Can use DB-specific SQL features |

The same intent of querying the order with code `SO-001`:

**JPQL:**

```jpql
select o
from SalesOrder o
where o.orderNumber = :orderNumber
```

**Illustrative SQL that a provider may generate:**

```sql
SELECT
    o.id,
    o.order_no,
    o.customer_id,
    o.order_status,
    o.placed_at,
    o.total_amount
FROM sales_order o
WHERE o.order_no = ?;
```

JPQL does not "bypass the database." The JPA provider still translates the query into SQL or equivalent database operations; JPQL simply makes your code depend on the **entity model and mapping** rather than physical names in the schema.

## 2. Entity Model Used Throughout the Lesson

Suppose an application manages customers and orders:

```text
Java entity model                            Database schema

Customer                                     crm_customer
  id            -------------------------->    customer_id
  customerName  -------------------------->    display_name
  email         -------------------------->    email_address

SalesOrder                                   sales_order
  id            -------------------------->    id
  orderNumber   -------------------------->    order_no
  status        -------------------------->    order_status
  placedAt      -------------------------->    placed_at
  totalAmount   -------------------------->    total_amount
  customer      ---- @ManyToOne ---------->    customer_id (FK)

OrderLine                                    sales_order_line
  id            -------------------------->    id
  productSku    -------------------------->    sku
  quantity      -------------------------->    qty
  unitPrice     -------------------------->    unit_price
  order         ---- @ManyToOne ---------->    order_id (FK)
```

Relationships in Java:

```text
Customer (1) <---> (N) SalesOrder (1) <---> (N) OrderLine
          orders               customer     lines       order
```

### 2.1. Customer Entity

```java
package com.example.shop.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "crm_customer")
public class Customer {

    @Id
    @GeneratedValue
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String customerName;

    @Column(name = "email_address", nullable = false, unique = true)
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

    public String getEmail() {
        return email;
    }

    public List<SalesOrder> getOrders() {
        return orders;
    }
}
```

Here, the **default entity name** is `Customer`. The database table name is `crm_customer`, while the persistent attribute is `customerName`, not `display_name`.

### 2.2. SalesOrder Entity with Explicit Entity Name

```java
package com.example.shop.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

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

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Instant getPlacedAt() {
        return placedAt;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

Enum:

```java
package com.example.shop.persistence;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

It is essential to distinguish:

- `@Entity(name = "SalesOrder")` declares the **entity name used in JPQL**.
- `@Table(name = "sales_order")` declares the **SQL table name**.
- Field `orderNumber` is a **persistent attribute of the entity**.
- `@Column(name = "order_no")` maps that attribute to the **SQL column**.
- Field `customer` is an **association to Customer**.
- `@JoinColumn(name = "customer_id")` specifies the **foreign key column**; JPQL usually traverses `o.customer`, not `o.customer_id`.

When no name is specified in `@Entity`, the default entity name is the unqualified class name, such as `Customer` and `OrderLine`.

### 2.3. OrderLine Entity

```java
package com.example.shop.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "sales_order_line")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "sku", nullable = false)
    private String productSku;

    @Column(name = "qty", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    protected OrderLine() {
    }

    public Long getId() {
        return id;
    }

    public String getProductSku() {
        return productSku;
    }

    public int getQuantity() {
        return quantity;
    }

    public SalesOrder getOrder() {
        return order;
    }
}
```

Some comparison examples:

| Java/JPQL Concept | SQL Equivalent |
|---|---|
| `Customer` | `crm_customer` |
| `c.id` | `crm_customer.customer_id` |
| `c.customerName` | `crm_customer.display_name` |
| `SalesOrder` | `sales_order` |
| `o.orderNumber` | `sales_order.order_no` |
| `o.status` | `sales_order.order_status` |
| `o.customer` | Association via `sales_order.customer_id` |
| `o.lines` | Collection related to `sales_order_line.order_id` |
| `i.productSku` | `sales_order_line.sku` |
| `i.quantity` | `sales_order_line.qty` |

Once the mapping is known, JPQL does not need to know the exact physical table and column names.

## 3. Basic JPQL SELECT Syntax

General template:

```jpql
select <expression to select>
from <EntityName> <alias>
where <condition>
order by <sort expression>
```

Example:

```jpql
select o
from SalesOrder o
where o.status = :status
order by o.placedAt desc
```

Breakdown:

| Component | Role |
|---|---|
| `select o` | Returns the entity instance identified by `o` |
| `from SalesOrder o` | Queries the `SalesOrder` entity, declaring **identification variable** `o` |
| `where o.status = :status` | Filters by the **Java attribute `status`** |
| `:status` | Named parameter bound from Java |
| `order by o.placedAt desc` | Sorts by the **`placedAt` attribute**, not the `placed_at` column |

**Do not write `select *` like in SQL.** In JPQL, to return an entity, use `select o`, where `o` is the entity alias. In some simple queries, `SELECT` may be omitted depending on the JPQL syntax/version, but declaring it explicitly makes it easier for learners and analysis tools to read.

### 3.1. An Identification Variable Is Not a Column Name

In:

```jpql
select o
from SalesOrder o
```

`o` is an identification variable representing an entity in the query. It is **not** a column alias or an actual SQL table declared by the application itself. The provider uses this alias to resolve paths like `o.orderNumber`, `o.customer` and translate them into the corresponding SQL.

You can choose a different alias:

```jpql
select orderEntity
from SalesOrder orderEntity
where orderEntity.status = :status
```

As long as the syntax is valid, the semantics remain unchanged. In practice, choose short yet meaningful aliases.

### 3.2. JPQL Keywords vs. Entity/Attribute Names

Keywords such as `SELECT`, `FROM`, and `WHERE` are case-insensitive in JPQL syntax. However, **entity names and persistent attribute names must match the Java model and mapping metadata**.

For example:

```jpql
select o from SalesOrder o where o.orderNumber = :number
```

has a different meaning from:

```jpql
-- Invalid if the entity does not have an order_no attribute:
select o from SalesOrder o where o.order_no = :number
```

Because Java uses `orderNumber` and does not have a persistent attribute `order_no`, the provider may report a query error before sending SQL. Refactoring field/property names in Java may require updating JPQL, even if database column names remain unchanged.

## 4. Executing JPQL with EntityManager

JPA provides `EntityManager.createQuery`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;

public List<SalesOrder> findOrdersByStatus(
        EntityManager em,
        OrderStatus status
) {
    TypedQuery<SalesOrder> query = em.createQuery(
        """
        select o
        from SalesOrder o
        where o.status = :status
        order by o.placedAt desc
        """,
        SalesOrder.class
    );

    query.setParameter("status", status);
    return query.getResultList();
}
```

In this example:

1. `createQuery` accepts a **JPQL string**, not SQL table names.
2. The `SalesOrder.class` argument declares the result type when using `TypedQuery<SalesOrder>`.
3. `setParameter("status", status)` binds a Java `OrderStatus`.
4. `getResultList()` returns a list; if there are no results, it returns an empty list.
5. When selecting entities, the results are typically **managed entity instances** belonging to the active persistence context of `em`.

Do not pass the Java `status` value by concatenating it directly into the query string. Parameter binding ensures proper data typing and reduces the risk of injection.

### 4.1. With Managed Entities, Changes Can Be Dirty-Checked

```java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o where o.status = :status",
    SalesOrder.class
)
.setParameter("status", OrderStatus.NEW)
.getResultList();

// SalesOrder instances are managed entities if the context is active.
// If persistent state is updated within a write transaction,
// JPA can synchronize changes via dirty checking.
```

This differs from DTO projections; DTOs are not automatically managed. Do not assume that everything returned by a query is a read-only object.

### 4.2. The Persistence Context May Retain Old Entity State

If a `SalesOrder` is already managed in the context, a new entity query returning the same identity will reuse that managed instance. JPQL may still execute SQL to find the result set, but it does not automatically guarantee that all managed fields will be refreshed from the database.

If another transaction updates the row while the current context is still alive, you need to understand transaction isolation, `refresh`, and concurrency. A JPQL entity query is not by default a "bypass first-level cache and reload everything from scratch" command.

## 5. WHERE: Filtering by Entity Attributes

JPQL uses operators and expressions similar to SQL, but **data paths are Java property paths**.

### 5.1. Equal, Not Equal, Greater Than, Less Than

```jpql
select o
from SalesOrder o
where o.totalAmount >= :minTotal
```

```jpql
select o
from SalesOrder o
where o.status <> :excludedStatus
```

```jpql
select o
from SalesOrder o
where o.placedAt < :cutoff
```

Each parameter is bound with a compatible Java type, such as `BigDecimal`, `OrderStatus`, and `Instant`.

### 5.2. AND, OR, NOT, and Parentheses

```jpql
select o
from SalesOrder o
where
    (o.status = :statusA or o.status = :statusB)
    and o.totalAmount >= :minTotal
```

Parentheses express logical precedence clearly. Omitting parentheses when combining `AND`/`OR` can cause the query to return more or fewer orders than expected.

### 5.3. BETWEEN

```jpql
select o
from SalesOrder o
where o.placedAt between :fromTime and :toTime
```

`BETWEEN` is inclusive of both boundaries according to query semantics. For continuous time ranges, many systems prefer **half-open** expressions:

```jpql
select o
from SalesOrder o
where o.placedAt >= :fromInclusive
  and o.placedAt < :toExclusive
```

The half-open approach avoids difficulties with end-of-day milli/micro/nanoseconds and supports chaining adjacent time intervals without overlap.

### 5.4. IN

```jpql
select o
from SalesOrder o
where o.status in :statuses
```

Java:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o from SalesOrder o
    where o.status in :statuses
    """,
    SalesOrder.class
)
.setParameter(
    "statuses",
    List.of(OrderStatus.NEW, OrderStatus.PAID)
)
.getResultList();
```

You must handle **empty collections** before binding; the generated SQL syntax for `IN ()` may be invalid or have provider-specific behavior. If an empty filter set means no results, the service should return an empty list immediately or construct an appropriate query.

### 5.5. LIKE

```jpql
select c
from Customer c
where lower(c.customerName) like :pattern
```

Java:

```java
String pattern = "%" + keyword.toLowerCase(Locale.ROOT) + "%";

List<Customer> results = em.createQuery(
    """
    select c from Customer c
    where lower(c.customerName) like :pattern
    """,
    Customer.class
)
.setParameter("pattern", pattern)
.getResultList();
```

`LOWER` and `LIKE` provide a common way to perform case-insensitive matching, but collation, Unicode normalization, and index usability depend on the database. To search for strings containing `%` or `_` interpreted **literally**, you must design pattern escaping using supported syntax rather than arbitrary string concatenation.

### 5.6. IS NULL

To find orders that do not have a value in a nullable attribute:

```jpql
select o
from SalesOrder o
where o.placedAt is null
```

In the sample entity, `placedAt` is declared non-null; the example only illustrates syntax. In practice, apply this to a genuinely nullable attribute, such as `shippedAt`.

**Do not write**:

```jpql
where o.shippedAt = null
```

SQL/JPQL uses three-valued logic with `NULL`; use `IS NULL` or `IS NOT NULL`.

### 5.7. COALESCE and CASE

JPQL supports useful standard expressions:

```jpql
select coalesce(c.customerName, 'Unnamed')
from Customer c
```

```jpql
select
    case
        when o.totalAmount >= :threshold then 'HIGH'
        else 'NORMAL'
    end
from SalesOrder o
```

`COALESCE`, `CASE`, and scalar expressions produce **result values**; they do not automatically update entities.

## 6. Path Expressions: What Does `o.customer.customerName` Mean?

This is a major difference between JPQL and SQL.

Suppose `SalesOrder` has:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id")
private Customer customer;
```

and `Customer` has:

```java
@Column(name = "display_name")
private String customerName;
```

When you want to find orders for a customer by name:

```jpql
select o
from SalesOrder o
where o.customer.customerName = :customerName
```

Meaning:

```text
o                         : SalesOrder
o.customer                : SalesOrder -> Customer association
o.customer.customerName   : Customer.customerName attribute
```

The provider knows from the mapping that the association joins via FK `sales_order.customer_id` to `crm_customer.customer_id`. JPQL **does not need to mention FK columns**.

Conceptual SQL equivalent:

```sql
SELECT o.*
FROM sales_order o
JOIN crm_customer c
  ON o.customer_id = c.customer_id
WHERE c.display_name = ?;
```

This is typically an **implicit join** created by a path expression traversing a single-valued association. The SQL details generated by the provider may optimize or structure this differently, but the Java semantics are clear: traverse from entity `o` through attribute `customer` to `customerName`.

### 6.1. Do Not Dereference a Collection-Valued Association Like a Single Entity

`SalesOrder.lines` is a `List<OrderLine>`. Writing:

```jpql
-- Invalid path type because lines is a collection:
select o from SalesOrder o
where o.lines.productSku = :sku
```

is not the right way to navigate a collection in JPQL. You must use **JOIN** to declare a variable representing each element:

```jpql
select distinct o
from SalesOrder o
join o.lines i
where i.productSku = :sku
```

With `join o.lines i`, the variable `i` is an **OrderLine entity**, so `i.productSku` is valid.

### 6.2. Paths Across Nullable Associations Can Filter Out Rows

For a nullable association, the expression:

```jpql
where o.customer.customerName = :name
```

has corresponding join semantics that usually exclude orders without a customer. If you need to keep orders without a relationship, you must design a `LEFT JOIN` and an appropriate condition:

```jpql
select o
from SalesOrder o
left join o.customer c
where c.customerName = :name or c is null
```

In the sample entity, `customer` has `optional = false`, so the nullable example only applies if the entity design is changed to allow missing customers. The key takeaway is understanding that **the join type affects the result set**, not just performance.

## 7. JOIN by Association Name, Without Manual Foreign-Key ON Clauses

SQL typically has:

```sql
SELECT o.*, c.*
FROM sales_order o
JOIN crm_customer c
  ON o.customer_id = c.customer_id;
```

JPQL is more natural:

```jpql
select o
from SalesOrder o
join o.customer c
```

Here:

- `o.customer` is the **Java attribute representing the relationship**.
- `c` is the alias for the `Customer` entity via the association.
- No `ON o.customer_id = c.customer_id` is needed.
- `@JoinColumn` in the mapping already describes how the FK is joined.

### 7.1. INNER JOIN

```jpql
select o
from SalesOrder o
join o.customer c
where c.email = :email
```

Keeps only orders whose association satisfies both the join and the condition. If `customer` is mandatory, an inner join aligns with the model logic.

### 7.2. LEFT JOIN

```jpql
select c
from Customer c
left join c.orders o
```

Retains customers **with no orders** at the joined-rows level. If you only want customers who have never placed an order, you can write:

```jpql
select c
from Customer c
left join c.orders o
where o.id is null
```

Or use `IS EMPTY`/`NOT EXISTS` depending on your needs.

### 7.3. JOIN with Collections

```jpql
select o, i
from SalesOrder o
join o.lines i
where i.quantity >= :minimumQty
```

The result of `select o, i` has two elements, typically returned via `Object[]` or `Tuple`. If you only want `OrderLine` entities:

```jpql
select i
from SalesOrder o
join o.lines i
where o.orderNumber = :orderNumber
```

This is a query based on the association graph, independent of the names `sales_order_line` or `order_id` in JPQL.

### 7.4. JOIN ... ON for Additional Join Conditions

Modern JPQL supports `ON` in association joins to specify join participation conditions, which is different from manually expressing FK mappings:

```jpql
select c, o
from Customer c
left join c.orders o on o.status = :paidStatus
```

If you want to **keep Customers who have no PAID orders**, placing the `o.status` condition in the `ON` clause of a left join typically differs from placing it in `WHERE`.

Compare:

```jpql
-- Keep all Customers and join PAID orders if any:
select c, o
from Customer c
left join c.orders o on o.status = :paidStatus
```

```jpql
-- WHERE may filter out Customers without PAID orders:
select c, o
from Customer c
left join c.orders o
where o.status = :paidStatus
```

The JPA provider still determines the FK join from association metadata; `ON` here adds a join predicate rather than replacing the mapping.

### 7.5. Multiple Collection Joins Easily Multiply Results

If a `Customer` has multiple `SalesOrder` instances and each `SalesOrder` has multiple `OrderLine` instances:

```jpql
select c
from Customer c
join c.orders o
join o.lines i
```

A single `Customer` may appear in multiple result rows corresponding to order-line pairs. This is a consequence of one-to-many relationships in the query result, not the database "creating duplicate customers."

If you only need unique Customers:

```jpql
select distinct c
from Customer c
join c.orders o
join o.lines i
where i.productSku = :sku
```

`DISTINCT` refers to uniqueness in the query results. How the provider interprets or pushes it down to SQL and the cost of deduplication depend on the version and query shape.

## 8. Why `o.customerId` Might Not Exist

In some projects, an entity has:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

But **does not have**:

```java
private Long customerId;
```

Therefore:

```jpql
-- Invalid if SalesOrder has no persistent attribute customerId:
select o from SalesOrder o
where o.customerId = :id
```

In JPQL, use:

```jpql
select o
from SalesOrder o
where o.customer.id = :customerId
```

Or compare the entity reference directly:

```jpql
select o
from SalesOrder o
where o.customer = :customer
```

Java:

```java
Customer customer = em.getReference(
    Customer.class,
    customerId
);

List<SalesOrder> orders = em.createQuery(
    """
    select o from SalesOrder o
    where o.customer = :customer
    """,
    SalesOrder.class
)
.setParameter("customer", customer)
.getResultList();
```

`o.customer.id` may be optimized by the provider via the FK without necessarily joining the entire `Customer` table in all cases; do not assume the exact SQL without checking the logs.

If the entity **actually** has a suitably mapped persistent field `customerId`, JPQL can use `o.customerId`. The rule is **whether the mapped attribute exists**, not "because the database has a `customer_id` column, JPQL automatically creates `customerId`."

## 9. Entity Name, Class Name, Table Name, and Property Name

Three concepts can differ:

```java
@Entity(name = "OrderEntity")
@Table(name = "legacy_tbl_order")
public class SalesOrderRecord {

    @Column(name = "order_number_db")
    private String orderNumber;
}
```

JPQL:

```jpql
select o
from OrderEntity o
where o.orderNumber = :number
```

Not:

```jpql
-- Invalid if the entity name is declared as OrderEntity:
select o from SalesOrderRecord o
```

and also not:

```jpql
-- Invalid for JPQL because it uses SQL table/column names:
select o from legacy_tbl_order o
where o.order_number_db = :number
```

| Element | Value in Example | Where Is It Used? |
|---|---|---|
| Java class | `SalesOrderRecord` | Java types, compile-time, mapping |
| Entity name | `OrderEntity` | `FROM` clause of JPQL |
| Table name | `legacy_tbl_order` | SQL/schema |
| Persistent attribute | `orderNumber` | `o.orderNumber` in JPQL |
| Column name | `order_number_db` | SQL/schema |

### 9.1. Renaming a Database Column May Not Require Changing JPQL

Suppose a migration renames `order_no` to `order_code`, while the Java field remains `orderNumber`:

```java
@Column(name = "order_code")
private String orderNumber;
```

The JPQL query:

```jpql
select o
from SalesOrder o
where o.orderNumber = :number
```

can remain unchanged. The JPA mapping acts as a "translation layer" between the Java model and the physical schema. Conversely, refactoring the Java field `orderNumber` to `number` may require updating JPQL even when the DB column does not change.

### 9.2. Field Access and Property Access

JPA determines persistent attributes according to the access strategy.

**Field access**: `@Id` is placed on a field; the persistent attribute name is generally the field name:

```java
@Id
private Long id;

@Column(name = "display_name")
private String customerName;
```

JPQL uses `c.customerName`.

**Property access**: `@Id` is placed on the getter; the persistent property name follows JavaBeans conventions:

```java
private Long id;
private String customerName;

@Id
public Long getId() {
    return id;
}

@Column(name = "display_name")
public String getCustomerName() {
    return customerName;
}
```

JPQL still uses `c.customerName`, not `c.getCustomerName()` or `c.display_name`.

Do not invoke arbitrary Java methods inside a JPQL path:

```jpql
-- Not valid JPQL syntax for calling object methods:
select c from Customer c
where c.getCustomerName() = :name
```

For an attribute to appear in JPQL, it must be a **persistent attribute** according to the mapping/access strategy, not just an arbitrary utility method.

## 10. Named Parameters and Positional Parameters

### 10.1. Named Parameters: Readable and Maintainable

```jpql
select o
from SalesOrder o
where o.status = :status
  and o.placedAt >= :fromTime
```

Java:

```java
TypedQuery<SalesOrder> query = em.createQuery(
    """
    select o from SalesOrder o
    where o.status = :status
      and o.placedAt >= :fromTime
    """,
    SalesOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setParameter("fromTime", fromInstant);
```

Advantages:

- Easy to see which value corresponds to which condition.
- Independent of parameter order in the string.
- Reduces mistakes when adding new conditions.

Note: in `setParameter("status", ...)`, the name is written **without a colon**. The `:status` notation is only used inside the JPQL string.

### 10.2. Positional Parameters: 1-Based Indexing

```jpql
select o
from SalesOrder o
where o.status = ?1
  and o.totalAmount >= ?2
```

Java:

```java
em.createQuery(
    """
    select o from SalesOrder o
    where o.status = ?1
      and o.totalAmount >= ?2
    """,
    SalesOrder.class
)
.setParameter(1, OrderStatus.PAID)
.setParameter(2, minimumAmount)
.getResultList();
```

In standard JPQL, positional parameters are written as `?1`, `?2`..., rather than using unnumbered `?` placeholders as seen in many JDBC examples.

### 10.3. Do Not Bind Entity Names or Attribute Names as Data

Parameters are for **values**, not for replacing syntactic structures:

```jpql
-- Invalid for dynamically selecting an entity name:
select o from :entityName o
```

```jpql
-- Invalid for passing a property name as a path:
select o from SalesOrder o
order by :sortField
```

If the client can choose the sort field, use a **whitelist** of allowed persistent attributes:

```java
String orderBy = switch (sortKey) {
    case "date" -> "o.placedAt";
    case "total" -> "o.totalAmount";
    case "number" -> "o.orderNumber";
    default -> throw new IllegalArgumentException(
        "Invalid sort field"
    );
};

String jpql =
    "select o from SalesOrder o order by " + orderBy;
```

This code **only concatenates fixed values from a whitelist**, never arbitrary user input directly. Filter values such as email, status, and date must still go through parameter binding.

### 10.4. Avoiding JPQL Injection

Do not do:

```java
String jpql =
    "select c from Customer c where c.email = '" +
    userInput +
    "'";
```

Use:

```java
List<Customer> customers = em.createQuery(
    """
    select c from Customer c
    where c.email = :email
    """,
    Customer.class
)
.setParameter("email", userInput)
.getResultList();
```

Binding lets the provider handle escaping, typing, and proper query structure, while preventing user-supplied values from altering JPQL logic.

## 11. Fetching One Entity, Multiple Entities, and Handling Results

### 11.1. getResultList

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.status = :status
    """,
    SalesOrder.class
)
.setParameter("status", OrderStatus.NEW)
.getResultList();
```

When there are no matching rows, you typically get an **empty list**, not `null`.

### 11.2. getSingleResult

When the query is expected to return exactly one row:

```java
Customer customer = em.createQuery(
    """
    select c
    from Customer c
    where c.email = :email
    """,
    Customer.class
)
.setParameter("email", email)
.getSingleResult();
```

Keep in mind:

- `NoResultException` if there is no result.
- `NonUniqueResultException` if multiple results match.
- These exceptions must be handled according to the API contract and business scenario; do not use `getSingleResult` for an indeterminate multi-row list.

An approach that does not rely on exceptions for the "not found" case:

```java
List<Customer> matches = em.createQuery(
    """
    select c from Customer c
    where c.email = :email
    """,
    Customer.class
)
.setParameter("email", email)
.setMaxResults(1)
.getResultList();

Customer customer = matches.isEmpty() ? null : matches.get(0);
```

This approach does not prove email uniqueness. Even though the query returns one result due to `setMaxResults(1)`, the database still needs a unique constraint if the business logic requires unique emails.

### 11.3. Do Not Call `getSingleResult` on Multi-Row Queries

```jpql
select o
from SalesOrder o
where o.status = :status
```

This may return hundreds of orders. Using `getSingleResult()` is inappropriate. If you only want the most recent order, add `order by` and `setMaxResults(1)`.

## 12. Projections: Selecting Entities, Fields, Multiple Fields, and DTOs

JPQL is not limited to returning only entities.

### 12.1. Returning the Entire Entity

```jpql
select o from SalesOrder o
```

Java:

```java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o",
    SalesOrder.class
).getResultList();
```

When a query selects entities, JPA manages the instances in the persistence context. Entity queries may trigger fetch plans and association loading.

### 12.2. Returning a Single Attribute

```jpql
select o.orderNumber
from SalesOrder o
where o.status = :status
```

Java:

```java
List<String> numbers = em.createQuery(
    """
    select o.orderNumber
    from SalesOrder o
    where o.status = :status
    """,
    String.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

`numbers` are `String` values, **not managed entities**.

### 12.3. Returning Multiple Scalar Columns

```jpql
select o.id, o.orderNumber, o.totalAmount
from SalesOrder o
```

Java:

```java
List<Object[]> rows = em.createQuery(
    """
    select o.id, o.orderNumber, o.totalAmount
    from SalesOrder o
    """,
    Object[].class
).getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String orderNumber = (String) row[1];
    BigDecimal totalAmount = (BigDecimal) row[2];
}
```

This works, but has drawbacks: it depends on positional order and requires casting values. If you want strongly typed results, use DTO projections or `Tuple`.

### 12.4. DTO Constructor Expressions

Define a DTO:

```java
package com.example.shop.readmodel;

import java.math.BigDecimal;

public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName,
    BigDecimal totalAmount
) { }
```

Query:

```jpql
select new com.example.shop.readmodel.OrderSummary(
    o.id,
    o.orderNumber,
    c.customerName,
    o.totalAmount
)
from SalesOrder o
join o.customer c
```

Java:

```java
List<OrderSummary> summaries = em.createQuery(
    """
    select new com.example.shop.readmodel.OrderSummary(
        o.id, o.orderNumber, c.customerName, o.totalAmount
    )
    from SalesOrder o
    join o.customer c
    """,
    OrderSummary.class
).getResultList();
```

Notes:

- JPQL `new` must use the **fully qualified DTO class name** in standard constructor expressions.
- The constructor (or record canonical constructor) must match the number and types of arguments.
- `OrderSummary` does not have `@Entity` and **is not dirty-checked**.
- Entity instances appearing in other expressions within a projection still follow their own rules; do not treat a DTO query as a mechanism that automatically locks every entity out of the context.
- DTO projections are generally well-suited for APIs needing a specific set of columns, reducing the risk of lazy loading outside transaction boundaries.

### 12.5. Tuple

Some applications use `Tuple` to read values by alias:

```java
List<Tuple> rows = em.createQuery(
    """
    select o.id as orderId,
           o.orderNumber as orderNumber
    from SalesOrder o
    """,
    Tuple.class
).getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    String number = row.get("orderNumber", String.class);
}
```

`Tuple` allows access by alias/type, though for stable API contracts, an explicit DTO is usually easier to maintain.

## 13. Aggregate Functions: COUNT, SUM, AVG, MIN, MAX

JPQL supports aggregate calculations over persistent attributes.

### 13.1. COUNT

```jpql
select count(o)
from SalesOrder o
where o.status = :status
```

Java:

```java
Long count = em.createQuery(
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

`COUNT` normally returns `Long` in standard JPQL.

### 13.2. SUM

```jpql
select sum(o.totalAmount)
from SalesOrder o
where o.status = :status
```

With `totalAmount` as `BigDecimal`, the `SUM` result has a corresponding type per JPQL rules, typically `BigDecimal`. When there is no matching data, `SUM` may return `null`, unlike `COUNT` which returns `0`.

```java
BigDecimal sum = em.createQuery(
    """
    select sum(o.totalAmount)
    from SalesOrder o
    where o.status = :status
    """,
    BigDecimal.class
)
.setParameter("status", OrderStatus.PAID)
.getSingleResult();

BigDecimal safeSum =
    sum != null ? sum : BigDecimal.ZERO;
```

### 13.3. GROUP BY

Counting orders by status:

```jpql
select o.status, count(o)
from SalesOrder o
group by o.status
```

Counting orders per customer, including those without orders:

```jpql
select c.id, c.customerName, count(o)
from Customer c
left join c.orders o
group by c.id, c.customerName
```

Here `c.orders` is a collection association; JPQL uses relationship metadata instead of manually writing `sales_order.customer_id = crm_customer.customer_id`.

### 13.4. HAVING

Retrieving only customers with at least three orders:

```jpql
select c.id, count(o)
from Customer c
join c.orders o
group by c.id
having count(o) >= :minimumOrders
```

With `JOIN`, customers without orders will not appear; in this case, the minimum of three orders makes an inner join appropriate.

### 13.5. Distinguishing GROUP BY and DISTINCT

- `DISTINCT` removes duplicates from the result set.
- `GROUP BY` groups rows by keys to compute aggregates.
- A query may use both in appropriate scenarios, but you should not add them out of habit when unnecessary.

## 14. EXISTS, MEMBER OF, and Collection Expressions

Queries based on associations can be expressed in multiple ways.

### 14.1. EXISTS: Customers with PAID Orders

```jpql
select c
from Customer c
where exists (
    select o.id
    from SalesOrder o
    where o.customer = c
      and o.status = :status
)
```

This is a **correlated subquery**: the outer query variable `c` is referenced inside the subquery.

### 14.2. IS EMPTY: Empty Collections

```jpql
select c
from Customer c
where c.orders is empty
```

Queries customers who have no orders. There is no need to remember FK column names in JPQL.

### 14.3. SIZE: Collection Size

```jpql
select c
from Customer c
where size(c.orders) >= :minimumOrders
```

The provider may translate this into a subquery or an appropriate join/aggregate. Using collection functions is semantically convenient, though you should observe the generated SQL on large tables.

### 14.4. MEMBER OF

Given an `OrderLine` entity `:line`, you can check whether that element belongs to the `o.lines` collection:

```jpql
select o
from SalesOrder o
where :line member of o.lines
```

Semantics depend on the collection mapping; bind the parameter as a valid `OrderLine` entity, not an arbitrary ID value if the mapping requires an entity reference.

### 14.5. JOIN or EXISTS?

For the question "contains at least one order line with SKU X", there are two approaches:

```jpql
select distinct o
from SalesOrder o
join o.lines i
where i.productSku = :sku
```

and:

```jpql
select o
from SalesOrder o
where exists (
    select i.id
    from OrderLine i
    where i.order = o
      and i.productSku = :sku
)
```

They express the same intent in this case, but may have different execution plans depending on the database and indexes. `EXISTS` generally avoids having a `JOIN` produce multiple result rows for the same order, while `JOIN` is useful when you need to retrieve or filter directly on the joined elements.

**There is no absolute best choice** without measuring actual SQL, indexes, and data volume.

## 15. ORDER BY and Pagination

### 15.1. ORDER BY Uses Persistent Attributes

```jpql
select o
from SalesOrder o
order by o.placedAt desc, o.id desc
```

Do not write `order by placed_at` if the Java entity only has `placedAt`. You can sort by attributes of an association when the query joins appropriately:

```jpql
select o
from SalesOrder o
join o.customer c
order by c.customerName asc, o.id asc
```

Adding a tie-breaker such as `o.id` makes ordering more deterministic when multiple rows share the same `placedAt` or `customerName`.

### 15.2. setFirstResult and setMaxResults

JPQL does not require using SQL-dialect-specific `LIMIT`/`OFFSET` directly. The JPA API provides:

```java
List<SalesOrder> page = em.createQuery(
    """
    select o
    from SalesOrder o
    order by o.placedAt desc, o.id desc
    """,
    SalesOrder.class
)
.setFirstResult(20)
.setMaxResults(10)
.getResultList();
```

This example fetches a page of up to 10 rows, starting from offset 20 in the specified order.

`setFirstResult` and `setMaxResults` are JPA APIs; the provider translates them into SQL pagination appropriate for the database/dialect.

### 15.3. Avoid Pagination Without ORDER BY

```jpql
select o from SalesOrder o
```

If combined with `setFirstResult`/`setMaxResults` without deterministic ordering, row order is not guaranteed according to business intent; two consecutive reads may return different sets of records.

### 15.4. Large Offsets Can Be Expensive

If deep pagination is needed, a large offset can force the database to skip over many rows. Consider **keyset pagination** using a tuple of the sort attribute and ID:

```jpql
select o
from SalesOrder o
where
    o.placedAt < :lastPlacedAt
    or (
        o.placedAt = :lastPlacedAt
        and o.id < :lastId
    )
order by o.placedAt desc, o.id desc
```

Followed by `setMaxResults(pageSize)`. This pattern assumes `placedAt` and `id` are non-null and follow the chosen sort order. Indexes and handling of concurrent inserts/deletes must be designed according to the use case.

### 15.5. Collection JOIN FETCH and Pagination

Do not assume:

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
order by o.placedAt desc
```

combined with pagination will equate to "fetch exactly 10 Orders with all their lines" across all providers. Collection joins multiply SQL rows; the provider may have to paginate in memory or emit warnings/fail to paginate efficiently.

A common approach:

1. Paginate `SalesOrder` IDs with a simple query.
2. Run a separate query to fetch the entities and related collections for that batch of IDs.
3. Preserve the original page ID order at the application layer if needed.

## 16. JOIN FETCH vs. Regular JOIN

These two queries do not have the same fetch semantics:

```jpql
select o
from SalesOrder o
join o.customer c
where c.email = :email
```

```jpql
select o
from SalesOrder o
join fetch o.customer
where o.orderNumber = :number
```

**JOIN** uses the relationship for filtering or declaring a joined variable; it does not require initializing the association in the returned object graph like a fetch join does.

**JOIN FETCH** requests that the association data be loaded together with the owning entity as part of the query's fetch plan. When `SalesOrder.customer` is LAZY, fetch join can avoid a subsequent association load when the use case needs `Customer`.

### 16.1. Fetch Join for Collections

```jpql
select distinct o
from SalesOrder o
left join fetch o.lines
where o.id = :orderId
```

One `SalesOrder` with multiple `OrderLine` instances can produce multiple SQL rows. The provider must reconstruct the object graph and identity, while data transfer costs can be significant.

Keep in mind:

- Do not fetch join every association just to "avoid LAZY."
- With large collections, this can cause row multiplication and load excessive data.
- Fetch joining multiple collections can create a Cartesian product in SQL or be restricted by the provider.
- Collection fetch joins combined with pagination must be handled carefully.
- Do not assign an alias to a fetch join to use as an identification variable in filters in a non-portable manner; if you need to filter collections, structure query joins or fetch plans appropriately.

### 16.2. JPQL Does Not Automatically Prevent N+1

Example:

```java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o",
    SalesOrder.class
).getResultList();

for (SalesOrder o : orders) {
    System.out.println(o.getCustomer().getCustomerName());
}
```

If `Customer` is LAZY and not yet loaded, and each order points to a different `Customer`, accessing them may trigger multiple additional `SELECT` statements. This is the **N+1** problem.

Ways to address it:

- `JOIN FETCH` for associations that are actually needed.
- Entity graphs to declare the fetch plan.
- DTO projections selecting only `c.customerName` without materializing the entire graph.
- Batch fetching or subselect fetching when supported by the provider and appropriate.

Switching JPQL to native SQL is not an automatic fix for every N+1 issue; queries must be designed around the data actually needed.

## 17. UPDATE and DELETE in JPQL Still Use Entities and Attributes

JPQL is not limited to SELECT. It also supports bulk UPDATE and DELETE based on entity mappings.

### 17.1. Bulk UPDATE

```jpql
update SalesOrder o
set o.status = :newStatus
where o.status = :oldStatus
  and o.placedAt < :cutoff
```

Java:

```java
int changed = em.createQuery(
    """
    update SalesOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
      and o.placedAt < :cutoff
    """
)
.setParameter("newStatus", OrderStatus.CANCELLED)
.setParameter("oldStatus", OrderStatus.NEW)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

`executeUpdate()` returns the number of affected entity instances/rows per the JPA contract, not managed entities updated on the heap.

### 17.2. Bulk DELETE

```jpql
delete from SalesOrder o
where o.status = :status
  and o.placedAt < :cutoff
```

Do not write:

```sql
DELETE FROM sales_order
WHERE order_status = ?;
```

inside `createQuery`. That SQL is only for `createNativeQuery`/JDBC.

### 17.3. Special Warnings for Bulk DML

Bulk UPDATE/DELETE:

- Operates directly via corresponding SQL, **bypassing normal dirty checking for individual managed entities**.
- Does not automatically synchronize entities already loaded in the persistence context.
- Does not trigger per-row entity lifecycle callbacks the way entity-level operations do.
- Does not automatically update optimistic versions according to all rules of single-entity updates; you must manage `@Version`/concurrency explicitly.
- Has restrictions regarding association joins and bulk DML semantics; do not assume SELECT JOIN syntax applies verbatim to UPDATE/DELETE.
- Can hit DB foreign keys and cascades; JPA entity cascades are not applied like looping `em.remove(entity)`.

If the context already holds `SalesOrder` instances with the old status, they may become **stale** after a bulk update. Consider flushing pending changes before the bulk operation, then clearing/refreshing or using a separate transaction/context as appropriate. `clear()` detaches all managed entities and can discard pending unflushed changes.

Bulk JPQL is not a shortcut for "changing SQL column values directly"; it still uses entities/attributes and has distinct lifecycle implications.

## 18. Named Queries: Placing JPQL Alongside the Entity Model

JPA supports defining named queries:

```java
@Entity(name = "SalesOrder")
@Table(name = "sales_order")
@NamedQuery(
    name = "SalesOrder.findByStatus",
    query = """
        select o
        from SalesOrder o
        where o.status = :status
        order by o.placedAt desc
        """
)
public class SalesOrder {
    // Persistent attributes as presented earlier.
}
```

Usage:

```java
List<SalesOrder> orders = em.createNamedQuery(
    "SalesOrder.findByStatus",
    SalesOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

Advantages:

- Names queries after their use cases.
- Can be parsed/validated earlier by the provider depending on configuration.
- Avoids duplicating query strings across the codebase.

Disadvantages:

- JPQL strings still require updates when entity/attribute names are refactored.
- Dynamic queries with many optional filters can be hard to express as a single fixed named query.

A named query is not an SQL stored procedure and does not change the **entity name/attribute** rules.

## 19. JPQL and Criteria API Both Rely on the Entity Model

When a query has many optional conditions, JPQL strings can become long. JPA provides the Criteria API:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<SalesOrder> cq =
    cb.createQuery(SalesOrder.class);

Root<SalesOrder> root = cq.from(SalesOrder.class);

cq.select(root)
  .where(cb.equal(root.get("status"), OrderStatus.PAID));

List<SalesOrder> results =
    em.createQuery(cq).getResultList();
```

Here `root.get("status")` also references the **persistent attribute** `status`, not the SQL column `order_status`.

You can use the static metamodel (if generated) to reduce string errors during refactoring:

```java
root.get(SalesOrder_.status)
```

`SalesOrder_` is a metamodel class generated by build tools/annotation processing depending on project configuration; it is not automatically present in JPA unless the generator is enabled.

The Criteria API and JPQL differ in how they are expressed, but both query the **JPA entity model**. There is no need to switch to native SQL just to build dynamic queries.

## 20. When Is Native SQL Actually Needed?

JPQL suits a wide range of CRUD queries, associations, filtering/sorting, aggregates, and DTOs. However, sometimes you need database-specific features such as:

- Specialized window functions or complex analytic queries without a portable JPQL equivalent.
- Recursive CTEs/hierarchical queries depending on the DB and Jakarta Persistence/provider version.
- Database-specific optimizer hints or features.
- Querying unmapped tables, views, or special structures.
- Database-specific upsert syntax like `ON CONFLICT`/`MERGE`.
- Certain JSON/array/spatial operations or specialized functions.
- Bulk data transformations beyond standard JPQL capabilities.

In those cases, use `createNativeQuery`:

```java
List<?> rows = em.createNativeQuery(
    """
    SELECT id, order_no, total_amount
    FROM sales_order
    WHERE order_status = :status
    """
)
.setParameter("status", "PAID")
.getResultList();
```

In this **native SQL** example, physical table and column names are correct because you are no longer writing JPQL.

If you want to hydrate entities from native SQL:

```java
List<SalesOrder> orders = em.createNativeQuery(
    "SELECT * FROM sales_order WHERE order_status = :status",
    SalesOrder.class
)
.setParameter("status", "PAID")
.getResultList();
```

Things to watch out for:

- Physical table/column names and SQL dialects can make queries less portable.
- Returned SQL columns must be sufficient to hydrate the entity mapping as required by the provider.
- Complex associations, inheritance, embedded IDs, and aliases may require `@SqlResultSetMapping` or specialized mappings.
- Do not use parameter binding to dynamically substitute SQL table/column names.
- Parameter contracts in native SQL and support for named parameter binding may have portability differences across providers; use the API appropriate for your chosen environment.

**Rule:** When writing JPQL, use entities/attributes. When writing native SQL, use tables/columns. Mixing the two models is the root cause of many query errors.

## 21. Common Mistakes and How to Read Error Messages

### 21.1. Querying an SQL Table in JPQL

```jpql
-- Invalid if sales_order is only a table name:
select o from sales_order o
```

Fix:

```jpql
select o from SalesOrder o
```

The provider may phrase the error as "unknown entity", "not mapped", or "could not resolve root entity."

### 21.2. Using a Column Name Instead of a Java Attribute

```jpql
-- Invalid if the entity has field orderNumber:
select o from SalesOrder o
where o.order_no = :number
```

Fix:

```jpql
select o from SalesOrder o
where o.orderNumber = :number
```

Messages usually relate to "could not resolve attribute/path."

### 21.3. Forgetting or Mismatching an Alias

```jpql
-- Invalid: x is not defined:
select x from SalesOrder o
```

Fix:

```jpql
select o from SalesOrder o
```

### 21.4. Using SQL `SELECT *`

```jpql
-- Not JPQL:
select * from SalesOrder o
```

Fix:

```jpql
select o from SalesOrder o
```

### 21.5. Joining by SQL Foreign Key

```jpql
-- Not how JPQL expresses associations:
select o
from SalesOrder o
join crm_customer c on o.customer_id = c.customer_id
```

Fix:

```jpql
select o
from SalesOrder o
join o.customer c
```

### 21.6. Traversing a Collection Without Joining

```jpql
-- Invalid:
where o.lines.productSku = :sku
```

Fix:

```jpql
join o.lines i
where i.productSku = :sku
```

### 21.7. Comparing Against Null with `=`

```jpql
-- Semantically wrong:
where o.shippedAt = null
```

Fix:

```jpql
where o.shippedAt is null
```

### 21.8. Incorrect Enum Name or Parameter Type

```java
query.setParameter("status", "PAID");
```

If the persistent attribute `status` is an `OrderStatus` enum, binding a `String` may cause a type mismatch or provider-specific behavior. Prefer:

```java
query.setParameter("status", OrderStatus.PAID);
```

Do not assume that because the DB stores the enum as `VARCHAR`, the JPQL parameter should be a `String`. **JPQL handles Java types according to the mapping**, not physical column types directly.

### 21.9. Incorrect Property Case or Naming

```jpql
-- Incorrect if the field is named placedAt:
order by o.placed_at
```

Fix:

```jpql
order by o.placedAt
```

### 21.10. Fetching a Scalar/DTO While Declaring Entity as the Result Type

```java
em.createQuery(
    "select o.orderNumber from SalesOrder o",
    SalesOrder.class
);
```

The result expression is `String`, not `SalesOrder`. Fix the query result type to `String.class` or change `select o` to return the entity.

### 21.11. Missing Parameter Binding

```jpql
where o.status = :status
```

If `setParameter("status", ...)` is not called, the provider will usually report an unbound parameter. Verify parameter names and all branches of dynamic query construction.

### 21.12. Hitting N+1 Even When Using JPQL

`select o from SalesOrder o` only specifies fetching order entities; it does not guarantee preloading `Customer` or `lines`. Choose the fetch plan based on the use case rather than switching every association to `EAGER`.

### 21.13. Old In-Memory Entities Unchanged After Bulk Update

Bulk JPQL updates the database without updating already-managed instances. Maintain clear context boundaries and refresh/clear as appropriate.

### 21.14. Querying Using a Column ID Without a Persistent Field

`o.customer_id` is only valid if there really is a Java persistent attribute named `customer_id` (rarely desirable); normally use `o.customer.id` or `o.customer = :customer`.

## 22. Design Choices for Maintainable JPQL

### 22.1. Name Persistent Attributes Meaningfully

Instead of naming fields closely to the SQL schema:

```java
private String order_no;
```

prefer Java conventions:

```java
@Column(name = "order_no")
private String orderNumber;
```

Benefits:

- JPQL uses clear business-domain names.
- Java code is readable and easy to refactor.
- DB migrations can stay more independent of Java names.
- Getters, DTOs, and services express domain meaning rather than physical structure.

### 22.2. Map Associations Instead of Forcing Every Service to Track FKs

If `SalesOrder` genuinely has a relationship to `Customer`, mapping:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

allows querying `o.customer.email`. If you only store `Long customerId` without mapping the relationship, JPQL cannot navigate `o.customer.email`; services must issue two queries or join according to the supported model.

Not every FK must become an association. However, if the application frequently navigates between entities in business logic, mapping the association lets JPQL express the domain model directly.

### 22.3. Do Not Overuse Large Entity Graphs

Although JPQL lets you traverse associations, fetching too many collections in a single query can cause Cartesian row explosion, memory pressure, and unstable pagination.

When you only need a list of orders containing order number, customer name, and total amount, a DTO projection is usually a better fit:

```jpql
select new com.example.shop.readmodel.OrderSummary(
    o.id, o.orderNumber, c.customerName, o.totalAmount
)
from SalesOrder o
join o.customer c
```

### 22.4. Keep Queries Close to Where They Are Used and Test Them

If JPQL lives in repositories/services, write real integration tests against JPA metadata and the corresponding schema. When renaming a persistent attribute, the Java compiler may not catch errors in query strings. Named queries, Criteria metamodels, or query validation tools can reduce this risk.

Do not treat successful Java compilation of a JPQL string as proof that the query is valid.

### 22.5. Pay Attention to Data Access Permissions

JPQL only finds entities matching the written conditions. It **does not automatically add tenant, ownership, or authorization filters** unless the application or provider has an explicit mechanism for them.

For example, fetching only orders of a customer the user is authorized to view:

```jpql
select o
from SalesOrder o
where o.customer.id = :authorizedCustomerId
  and o.id = :orderId
```

The service must obtain `authorizedCustomerId` from a trusted authentication/authorization context, never blindly from the client. Multi-tenancy and soft deletes must also be designed into mappings, queries, or policies as required.

## 23. Illustrating Translations from Familiar SQL to JPQL

### Case A: Fetch All Orders

SQL:

```sql
SELECT * FROM sales_order;
```

JPQL:

```jpql
select o from SalesOrder o
```

### Case B: Order by Code

SQL:

```sql
SELECT * FROM sales_order WHERE order_no = ?;
```

JPQL:

```jpql
select o from SalesOrder o
where o.orderNumber = :orderNumber
```

### Case C: Filter by Customer Name

SQL:

```sql
SELECT o.*
FROM sales_order o
JOIN crm_customer c ON c.customer_id = o.customer_id
WHERE c.display_name = ?;
```

JPQL:

```jpql
select o
from SalesOrder o
join o.customer c
where c.customerName = :name
```

Or:

```jpql
select o
from SalesOrder o
where o.customer.customerName = :name
```

### Case D: Fetch Orders Containing a SKU

SQL:

```sql
SELECT DISTINCT o.*
FROM sales_order o
JOIN sales_order_line i ON i.order_id = o.id
WHERE i.sku = ?;
```

JPQL:

```jpql
select distinct o
from SalesOrder o
join o.lines i
where i.productSku = :sku
```

### Case E: Customers Without Orders

SQL:

```sql
SELECT c.*
FROM crm_customer c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_order o
    WHERE o.customer_id = c.customer_id
);
```

JPQL:

```jpql
select c
from Customer c
where c.orders is empty
```

### Case F: Count Orders per Customer

SQL:

```sql
SELECT c.customer_id, COUNT(o.id)
FROM crm_customer c
LEFT JOIN sales_order o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

JPQL:

```jpql
select c.id, count(o)
from Customer c
left join c.orders o
group by c.id
```

### Case G: Update Status

SQL:

```sql
UPDATE sales_order
SET order_status = ?
WHERE id = ?;
```

JPQL bulk update:

```jpql
update SalesOrder o
set o.status = :status
where o.id = :id
```

Remember that bulk JPQL does not behave like calling a setter on a managed entity; you must consider the persistence context and versioning.

## 24. Practice Exercises

### Exercise 1: Write JPQL by Entity Name

Given:

```java
@Entity(name = "InventoryItem")
@Table(name = "inv_item")
class ProductItem {
    @Id Long id;
}
```

**Task:** Write JPQL to fetch all entities.

**Suggested answer:**

```jpql
select i from InventoryItem i
```

Do not use `inv_item`, and do not automatically use `ProductItem` since the entity name has been overridden.

### Exercise 2: Field Name Differs from Column Name

```java
@Column(name = "product_sku")
private String sku;
```

**Task:** Write a `WHERE` clause to filter by SKU.

**Suggested answer:**

```jpql
where i.sku = :sku
```

Do not write `i.product_sku` unless there is a persistent attribute with that name.

### Exercise 3: A ManyToOne Association

`SalesOrder` has `Customer customer`, and `Customer` has `String email`.

**Task:** Fetch all orders for a given email.

**Suggested answer:**

```jpql
select o
from SalesOrder o
join o.customer c
where c.email = :email
```

Or `where o.customer.email = :email` using a path expression.

### Exercise 4: Querying a Collection-Valued Association

`SalesOrder` has `List<OrderLine> lines`, and `OrderLine` has `String productSku`.

**Task:** Fetch orders containing a given `productSku`.

**Suggested answer:**

```jpql
select distinct o
from SalesOrder o
join o.lines i
where i.productSku = :sku
```

Do not write `o.lines.productSku`.

### Exercise 5: Binding an Enum

`SalesOrder.status` is an `OrderStatus` enum.

**Task:** Query only `PAID` orders.

**Suggested answer:**

```java
em.createQuery(
    """
    select o from SalesOrder o
    where o.status = :status
    """,
    SalesOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
```

Do not convert the enum to a `String` just because the DB stores it as `VARCHAR`.

### Exercise 6: Counting Orders

**Task:** Count `NEW` orders.

**Suggested answer:**

```jpql
select count(o)
from SalesOrder o
where o.status = :status
```

Receive `Long` in Java and bind `OrderStatus.NEW`.

### Exercise 7: DTO Projection

You need `orderNumber` and `totalAmount` without needing managed `SalesOrder` entities.

**Hint:** Create a DTO/record with a matching constructor and use:

```jpql
select new com.example.shop.readmodel.OrderAmount(
    o.orderNumber, o.totalAmount
)
from SalesOrder o
```

That DTO does not participate in dirty checking.

### Exercise 8: Paginating the 20 Most Recent Orders

**Task:** Fetch the first 20 orders ordered by `placedAt desc`; if timestamps tie, sort by ID descending.

**Suggested answer:**

```java
em.createQuery(
    """
    select o from SalesOrder o
    order by o.placedAt desc, o.id desc
    """,
    SalesOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Do not use SQL `LIMIT 20` directly in standard JPQL.

### Exercise 9: Finding Customers Without Orders

**Suggested answer:**

```jpql
select c from Customer c
where c.orders is empty
```

Or use an equivalent `NOT EXISTS`.

### Exercise 10: Distinguishing JOIN and JOIN FETCH

**Question:** Does `join o.customer c` guarantee initializing the `Customer` association in the returned graph like `join fetch o.customer`?

**Hint:** No. `JOIN` is for linking/filtering; `JOIN FETCH` requests loading the association alongside the owner in the fetch plan, though row count and pagination must be considered.

### Exercise 11: getSingleResult

A query by `email` returns no results.

**Question:** Does `getSingleResult()` return `null`?

**Hint:** Under standard JPA semantics, it throws `NoResultException`. If multiple results match, it throws `NonUniqueResultException`. You can use `getResultList` and handle empty results explicitly.

### Exercise 12: Filtering Nullable Fields

An entity has a nullable `shippedAt` field.

**Task:** Fetch unshipped orders.

**Suggested answer:**

```jpql
select o from SalesOrder o
where o.shippedAt is null
```

Do not use `= null`.

### Exercise 13: Refactoring a Java Attribute

Rename `orderNumber` to `number` in the entity while still mapping to column `order_no`.

**Question:** Is `o.orderNumber` still valid in JPQL?

**Hint:** No, if that attribute is no longer persistent. Update JPQL to `o.number`; the SQL column name does not dictate the JPQL path name.

### Exercise 14: Bulk Update and the First-Level Cache

A `SalesOrder` has been loaded in the `EntityManager`. Then a bulk JPQL update changes its status.

**Question:** Does the `SalesOrder` object in memory automatically update its status?

**Hint:** Not guaranteed. Bulk DML does not automatically synchronize managed instances; an appropriate refresh/clear or fresh context is required.

### Exercise 15: Native SQL or JPQL?

Given the query:

```sql
SELECT id, order_no FROM sales_order;
```

**Question:** Can you pass this string directly into `em.createQuery(...)`?

**Hint:** No. `createQuery` expects JPQL; to run this SQL use `createNativeQuery`, or write JPQL `select o.id, o.orderNumber from SalesOrder o`.

### Exercise 16: Injection Risk in ORDER BY

A client sends `sortBy="placedAt desc; delete ..."`, and code concatenates it directly into the query.

**Question:** Can you bind `:sortBy` to substitute a field name?

**Hint:** Parameter binding is for values, not identifier/expression syntax. Whitelist allowed fields and concatenate from trusted fixed strings.

### Exercise 17: Duplicate Results Due to Join

An order has 5 lines; query:

```jpql
select o from SalesOrder o join o.lines i
```

**Question:** Why might the result contain multiple rows for the same `Order`?

**Hint:** Each collection element produces a joined row; use `DISTINCT` when only unique orders are needed, or `EXISTS` when only checking for at least one line.

### Exercise 18: Querying Without a `customerId` Field

`SalesOrder` has `Customer customer` but no `Long customerId`.

**Task:** Filter by `Customer` ID.

**Suggested answer:**

```jpql
select o from SalesOrder o
where o.customer.id = :customerId
```

Or bind a `Customer` entity with `where o.customer = :customer`.

## 25. JPQL Basics Quick Reference Table

| Need | Typical JPQL |
|---|---|
| Fetch all entities | `select o from SalesOrder o` |
| Filter attribute | `where o.orderNumber = :number` |
| Filter enum | `where o.status = :status` |
| Filter time | `where o.placedAt >= :fromTime` |
| Filter null | `where o.shippedAt is null` |
| LIKE | `where lower(c.customerName) like :pattern` |
| Match multiple values | `where o.status in :statuses` |
| Traverse ManyToOne | `where o.customer.email = :email` |
| Join Customer | `join o.customer c` |
| Join OrderLine | `join o.lines i` |
| Join keeping left side with no elements | `left join c.orders o` |
| Empty collection | `where c.orders is empty` |
| Check related existence | `where exists (select ... )` |
| Return unique results | `select distinct o ...` |
| Count | `select count(o) from SalesOrder o` |
| Group | `group by o.status` |
| Condition on groups | `having count(o) >= :min` |
| Return DTO | `select new com.example.dto.X(...) ...` |
| Sort | `order by o.placedAt desc` |
| Eager-load association | `join fetch o.customer` |
| Bulk update | `update SalesOrder o set o.status = :status ...` |
| Bulk delete | `delete from SalesOrder o where ...` |

## 26. Core Takeaways

1. **JPQL queries entities and persistent attributes**, not SQL table and column names directly.
2. In `FROM`, use the **entity name** from `@Entity` (defaulting to the unqualified class name if not overridden), e.g., `SalesOrder`; do not use `@Table(name = "sales_order")`.
3. In `WHERE`, `SELECT`, and `ORDER BY`, use **Java attribute names** such as `o.orderNumber`; do not use `order_no` just because `@Column` maps it that way.
4. **JPQL JOINs traverse associations** such as `join o.customer c` or `join o.lines i`; the provider knows the FK from `@JoinColumn`/`mappedBy`.
5. **Path expressions** like `o.customer.customerName` express navigation through the entity graph; for collection `o.lines`, `JOIN` to get an element variable.
6. **Parameter binding** (`:status`, `:id`) is for values, reducing type errors and injection risks; do not use it to dynamically replace field/table names.
7. **Entity SELECT** returns managed entities in the persistence context; **scalar/DTO SELECT** does not turn result values into managed entities.
8. **DISTINCT, GROUP BY, EXISTS, and IS EMPTY** let you express association-based requirements without rewriting FKs in JPQL.
9. **ORDER BY, pagination, and fetch plans** must be designed around actual data volume; collection `JOIN FETCH` can multiply SQL rows and complicate pagination.
10. **Bulk UPDATE/DELETE** also uses entities/attributes, but bypasses many normal entity-level mechanisms and can leave the persistence context stale.
11. When you need physical table/column syntax or DB-specific SQL features, use **native SQL** intentionally via `createNativeQuery`, without mixing it into `createQuery`.
12. JPQL names depend on mapping metadata and Java property names; **refactoring entity attributes requires reviewing query strings**, even if the DB schema stays the same.

**Conclusion:** The fundamental difference of JPQL is **"querying objects according to the JPA model" instead of "querying tables according to the SQL schema."** A query like `select o from SalesOrder o where o.customer.email = :email` describes the `SalesOrder` entity, its `customer` association, and the `email` attribute; the provider resolves the exact tables, columns, and foreign keys configured in the mapping. Once you get used to thinking in terms of entities and attributes, you can write clear, maintainable JPQL that leverages JPA relationships and reduces direct coupling to the physical database structure.
