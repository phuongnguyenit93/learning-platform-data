# Mapping Scalar Values, Entities, and Multi-Column Results

Native SQL lets a Hibernate/Jakarta Persistence application execute SQL in database syntax rather than writing HQL/JPQL. This is useful when you need Common Table Expressions, window functions, JSON operators, specialized aggregations, dialect-tuned SQL, or a complex report that is awkward to express with entity queries.

However, **SQL running without errors does not mean the results are mapped correctly into Java**. A `ResultSet` may hold a single number, several columns, full entity data, or a combination of entities and scalars. Each case requires a different mapping contract:

- **Scalar**: a single value such as `email`, `COUNT(*)`, or `SUM(total)`.
- **Multiple scalars**: a row containing `id`, `name`, `total`, etc.; typically read from `Object[]` or mapped to a DTO.
- **Entity**: complete columns hydrated into a managed entity object with identity in the persistence context.
- **Mixed result**: an entity plus scalars, two entities per row, or a constructor DTO with metrics.
- **Explicit mapping**: `@SqlResultSetMapping` with `@ColumnResult`, `@EntityResult`, `@FieldResult`, and `@ConstructorResult`.
- **Hibernate-specific APIs**: `NativeQuery.addScalar()`, `addEntity()`, and `TupleTransformer`.

The most frequent issues lie not in SQL syntax, but in **missing entity columns**, **duplicate column aliases in JOINs**, **JDBC return types differing from expected Java types**, **confusing DTOs with managed entities**, or **relying on unprotected column order**.

This lesson progresses from simple native queries to multi-component mappings, along with testing strategies, persistence context handling, and safe usage principles.

## 1. Illustrative Data Model

The system has customers and purchase orders:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_no VARCHAR(60) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    total NUMERIC(18, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Sample data:

**customers**

| id | name | email | status |
| ---: | --- | --- | --- |
| 1 | An | an@example.org | ACTIVE |
| 2 | Bình | binh@example.org | ACTIVE |
| 3 | Chi | chi@example.org | INACTIVE |

**purchase_orders**

| id | order_no | customer_id | total | status |
| ---: | --- | ---: | ---: | --- |
| 101 | PO-101 | 1 | 120.00 | PAID |
| 102 | PO-102 | 1 | 80.50 | DRAFT |
| 103 | PO-103 | 2 | 250.00 | PAID |

Customer Chi has no orders yet. For a total spend report, `Chi` must appear with a total of `0.00` if the business wants to display all customers.

Sample entities:

```java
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

    @Column(nullable = false)
    private String status;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public String getStatus() { return status; }

    public void rename(String newName) {
        this.name = java.util.Objects.requireNonNull(newName);
    }
}
```

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_no", nullable = false)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @Column(nullable = false)
    private String status;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public Customer getCustomer() { return customer; }
    public BigDecimal getTotal() { return total; }
}
```

This is an illustrative model. Key-generation DDL, temporal types, and timezone handling must be adapted to your DBMS/application. Code fragments below assume an initialized `EntityManager em` within an appropriate unit of work and seeded data as shown above.

## 2. From SQL Result Set to Java Result

With HQL, Hibernate knows the entity and attributes:

```hql
select c
from Customer c
where c.status = :status
```

With native SQL:

```sql
select id, name, email, status
from customers
where status = ?
```

Hibernate receives column labels, JDBC types, and rows. Result mapping then determines the output:

```text
SQL string
     |
     v
Database + JDBC ResultSet
     |
     ├─ columns: id, name, email, ...
     ├─ JDBC types: BIGINT, VARCHAR, NUMERIC, ...
     └─ rows
            |
            v
     Result mapping
        |
        ├─ 1 scalar         -> String / Number / BigDecimal / ...
        ├─ N scalars        -> Object[] / DTO
        ├─ entity           -> managed Customer
        ├─ entity + scalar  -> Object[] { Customer, Long }
        └─ 2 entities       -> Object[] { Customer, PurchaseOrder }
```

A query selecting two columns **does not automatically become a full entity**. Conversely, if mapped as an entity, the result is no longer just an array of scalar values—it participates in the persistence context mechanism.

## 3. `createNativeQuery()` Overloads

Three common JPA forms:

```java
Query q1 = em.createNativeQuery(sql);

Query q2 = em.createNativeQuery(sql, Customer.class);

Query q3 = em.createNativeQuery(sql, "CustomerMapping");
```

| Call | Intent |
| --- | --- |
| `createNativeQuery(sql)` | Uses default scalar/multi-scalar results |
| `createNativeQuery(sql, Customer.class)` | Maps each row to a `Customer` entity |
| `createNativeQuery(sql, "CustomerMapping")` | Uses a registered `@SqlResultSetMapping` |

Newer JPA versions may add typed overloads for certain result types; do not copy code relying on an overload from another major version without checking your project's API.

### 3.1. `getResultList()` and `getSingleResult()`

```java
List<?> rows = em.createNativeQuery(
    "select name from customers"
).getResultList();
```

`getResultList()` returns a list of 0..N rows.

```java
Object value = em.createNativeQuery(
    "select name from customers where id = ?"
).setParameter(1, 1L).getSingleResult();
```

`getSingleResult()` expects exactly one row; it may throw `NoResultException` or `NonUniqueResultException`.

Note that one row containing a **SQL NULL value** is different from **zero rows**.

### 3.2. Parameter Binding in Native SQL

Positional parameter example:

```java
List<?> rows = em.createNativeQuery("""
    select id, name
    from customers
    where status = ?
      and id > ?
    """)
    .setParameter(1, "ACTIVE")
    .setParameter(2, 0L)
    .getResultList();
```

In applications requiring portability across JPA providers, use positional binding for native SQL. Hibernate supports named parameters in many situations, but do not treat that extension as guaranteed across all providers.

Values can be bound, whereas **table names, column names, function names, and ORDER BY directions** are SQL structure, not value parameters. Those choices must be whitelisted.

## 4. Scalar Results: One Column

Native query:

```sql
select email from customers where id = ?
```

Java:

```java
String email = (String) em.createNativeQuery("""
    select email
    from customers
    where id = ?
    """)
    .setParameter(1, 1L)
    .getSingleResult();
```

For a `VARCHAR` column, JDBC typically returns `String`.

`COUNT(*)` example:

```java
Object raw = em.createNativeQuery("""
    select count(*)
    from customers
    where status = ?
    """)
    .setParameter(1, "ACTIVE")
    .getSingleResult();

long count = ((Number) raw).longValue();
```

Why not cast directly to `Long`? Different JDBC drivers/dialects/providers may return `BigInteger`, `BigDecimal`, `Long`, or another numeric type for aggregates. When no explicit mapping is declared, `Number` is generally a more flexible way to handle counts.

### 4.1. Do Not Convert Currency to Integer

```java
Object raw = em.createNativeQuery(
    "select sum(total) from purchase_orders"
).getSingleResult();
```

If the result is `BigDecimal("450.50")`, calling:

```java
((Number) raw).longValue();
```

loses the fractional part. For monetary amounts, retain `BigDecimal` and an appropriate SQL `NUMERIC/DECIMAL` type.

### 4.2. Aggregates and Empty Sets

- `COUNT(*)` on an empty set usually returns `0`.
- `SUM(column)` on an empty set usually returns `NULL`.
- `AVG(column)` may return `NULL`.
- `MIN`/`MAX` with no matching rows may return `NULL`.

If the domain wants a sum of 0:

```sql
select coalesce(sum(total), 0) as total_spent
from purchase_orders
```

Do not apply `COALESCE` blindly if `NULL` has a different business meaning from 0.

## 5. Multiple Columns: `Object[]`

Query:

```sql
select id, name, email
from customers
where status = ?
order by id
```

Reading results:

```java
List<?> rawRows = em.createNativeQuery("""
    select id, name, email
    from customers
    where status = ?
    order by id
    """)
    .setParameter(1, "ACTIVE")
    .getResultList();

for (Object value : rawRows) {
    Object[] row = (Object[]) value;

    long id = ((Number) row[0]).longValue();
    String name = (String) row[1];
    String email = (String) row[2];

    System.out.println(id + " / " + name + " / " + email);
}
```

Positions depend on `SELECT` order:

```text
SELECT id, name, email
        |    |      |
        v    v      v
row[0]  row[1]  row[2]
```

If the query changes to `select email, id, name`, the code above will misread the columns. An explicit DTO mapping is more resilient when a query is used in multiple places.

### 5.1. One Column Is Not Always `Object[]`

If a query shrinks from three columns to one:

```sql
select id from customers
```

each row is normally a scalar `Number`, **not an `Object[]` of length 1** under default native query mapping. Do not write a mapper that always casts to `Object[]` without checking the result shape.

### 5.2. Column Labels and Positions Are Distinct Concepts

With raw `Object[]`, code typically reads by position. However, in `@SqlResultSetMapping`, `addScalar`, or tuple transformers, **SQL column aliases** become part of the contract. Even when not mapping by alias yet, giving clear aliases helps refactoring and SQL inspection.

## 6. Returning Managed Entities via `resultClass`

When SQL selects **sufficient entity columns**:

```java
Customer customer = (Customer) em.createNativeQuery("""
    select id, name, email, status
    from customers
    where id = ?
    """, Customer.class)
    .setParameter(1, 1L)
    .getSingleResult();
```

Hibernate uses entity metadata to hydrate `Customer`.

| SQL column | Java property |
| --- | --- |
| `id` | `Customer.id` |
| `name` | `Customer.name` |
| `email` | `Customer.email` |
| `status` | `Customer.status` |

The resulting object is managed by the provider in the persistence context if the entity result maps successfully. Therefore:

```java
customer.rename("New Name");
em.flush();
```

can trigger an `UPDATE` via dirty checking inside a valid transaction.

### 6.1. Entity Mapping Requires Complete Data

If you write:

```java
em.createNativeQuery(
    "select id, name from customers",
    Customer.class
);
```

while `Customer` also has `email` and `status`, the query **does not supply full entity state**. The result when mapped columns are missing is undefined by the specification; in practice it usually causes hydration or alias/column lookup errors.

For complex entities, account for:

- Primary key and composite identifier components.
- Basic fields.
- Foreign key columns for to-one associations belonging to entity state.
- `@Version` column.
- `@Embedded`/`@EmbeddedId`.
- Discriminator column for inheritance.
- Columns mapped from secondary tables or special mappings.

Only want `id, name`? Use a DTO/scalar projection instead of asking for a partial managed entity.

### 6.2. Entity Results vs. DTOs

| Characteristic | Entity result | DTO/scalar result |
| --- | --- | --- |
| Object participates in persistence context | Yes, per entity mapping | No |
| Identity map by PK | Yes | No |
| Dirty checking | Yes if managed | No |
| Requires full entity columns | Yes | Only needed projection columns |
| Can have lazy associations | Yes | No, unless holding an entity itself |
| Suitable for in-transaction updates | Yes | Not directly |
| Suitable for read-only reports | Possible but usually heavier | Usually appropriate |

## 7. Why Avoid `SELECT *` Across Multiple Tables?

For a single simple table:

```sql
select * from customers where id = ?
```

it may provide enough columns for Hibernate to construct `Customer`.

However, with a JOIN:

```sql
select *
from customers c
join purchase_orders o on o.customer_id = c.id
```

both tables share `id` and `status`. The `ResultSet` has duplicate column labels, easily causing a **duplicate discovered SQL alias** error or ambiguity during entity mapping.

Select columns and aliases explicitly:

```sql
select
    c.id as c_id,
    c.name as c_name,
    c.email as c_email,
    c.status as c_status,
    o.id as o_id,
    o.order_no as o_order_no,
    o.customer_id as o_customer_id,
    o.total as o_total,
    o.status as o_status,
    o.created_at as o_created_at,
    o.version as o_version
from customers c
join purchase_orders o
  on o.customer_id = c.id
```

Unique aliases are especially important when using multiple `@EntityResult` entries or mapping by column name.

## 8. `@SqlResultSetMapping`: Declaring Results

JPA supports declaring:

```java
@SqlResultSetMapping(
    name = "SomeMapping",
    entities = { ... },
    classes = { ... },
    columns = { ... }
)
```

Three groups:

| Element | Inner Annotation | Meaning |
| --- | --- | --- |
| `entities` | `@EntityResult` | Maps rows into entities |
| `classes` | `@ConstructorResult` | Calls a Java constructor, typically creating a DTO |
| `columns` | `@ColumnResult` | Maps scalar columns |

`@SqlResultSetMapping` is declared on a managed type such as an entity and registered in the persistence unit; it does not have to be placed on the DTO class itself.

### 8.1. Result Shape and Array Order

If a mapping has **exactly one** result mapping component (one `EntityResult`, one `ConstructorResult`, or one `ColumnResult`), each row is directly that entity/DTO/scalar.

If a mapping has **multiple components**, each row is an `Object[]`. Per Jakarta Persistence 3.2, the order is:

1. Entity results in the order declared in `entities`.
2. Constructor results in the order declared in `classes`.
3. Scalar results in the order declared in `columns`.

**The order of `Object[]` follows the order of mapping components, not the order of SELECT columns.** Distinguish between “column order used to hydrate each component” and “component order in each result row.”

## 9. `@ColumnResult` for Explicitly Typed Scalars

SQL:

```sql
select count(*) as paid_order_count
from purchase_orders
where status = ?
```

Declaration on an entity:

```java
@SqlResultSetMapping(
    name = "PaidOrderCountMapping",
    columns = {
        @ColumnResult(
            name = "paid_order_count",
            type = Long.class
        )
    }
)
@Entity
@Table(name = "customers")
public class Customer {
    // Entity fields...
}
```

Execution:

```java
Object value = em.createNativeQuery("""
    select count(*) as paid_order_count
    from purchase_orders
    where status = ?
    """, "PaidOrderCountMapping")
    .setParameter(1, "PAID")
    .getSingleResult();

long count = ((Number) value).longValue();
```

`name` is the **column name in the result set**, i.e., the SQL column label/alias. `type` requests the Java scalar type per the mapping.

If SQL returns `"abc"` while the mapping specifies `Long.class`, it will not magically become a valid number; fix the SQL/type.

### 9.1. Mapping Two Scalars

```java
@SqlResultSetMapping(
    name = "CustomerIdAndName",
    columns = {
        @ColumnResult(name = "customer_id", type = Long.class),
        @ColumnResult(name = "customer_name", type = String.class)
    }
)
```

SQL:

```sql
select id as customer_id, name as customer_name
from customers
```

Because the mapping has two scalar components, each row is:

```text
Object[]
  [0] Long customerId
  [1] String customerName
```

No managed `Customer` is hydrated.

## 10. `@EntityResult` and `@FieldResult`

When SQL aliases differ from standard entity column names:

```sql
select
    c.id as c_id,
    c.name as c_name,
    c.email as c_email,
    c.status as c_status
from customers c
```

Mapping declaration:

```java
@SqlResultSetMapping(
    name = "CustomerAliasEntity",
    entities = {
        @EntityResult(
            entityClass = Customer.class,
            fields = {
                @FieldResult(name = "id", column = "c_id"),
                @FieldResult(name = "name", column = "c_name"),
                @FieldResult(name = "email", column = "c_email"),
                @FieldResult(name = "status", column = "c_status")
            }
        )
    }
)
```

- `@FieldResult.name`: persistent Java field/property name.
- `@FieldResult.column`: SQL result column label/alias.
- `@EntityResult.entityClass`: entity class to hydrate.

Using the mapping:

```java
List<?> rows = em.createNativeQuery("""
    select c.id as c_id,
           c.name as c_name,
           c.email as c_email,
           c.status as c_status
    from customers c
    where c.status = ?
    order by c.id
    """, "CustomerAliasEntity")
    .setParameter(1, "ACTIVE")
    .getResultList();

for (Object value : rows) {
    Customer customer = (Customer) value;
    System.out.println(customer.getName());
}
```

Because there is only one `EntityResult`, each row is `Customer`, not a single-element array.

### 10.1. FieldResult and Association FKs

If an entity has:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

then when mapping `PurchaseOrder`, the SQL still needs to select `customer_id` if it belongs to persistent state. The FK alias can be mapped with:

```java
@FieldResult(name = "customer", column = "o_customer_id")
```

For composite foreign keys or embedded paths, multiple field mappings and corresponding JPA naming rules are required; do not assume one column alias suffices for every relationship.

## 11. `@ConstructorResult`: Constructor-Based DTOs

Record:

```java
package com.example.dto;

import java.math.BigDecimal;

public record CustomerSpendRow(
    Long customerId,
    String customerName,
    BigDecimal totalSpent
) {}
```

Reporting SQL:

```sql
select
    c.id as customer_id,
    c.name as customer_name,
    coalesce(sum(o.total), 0) as total_spent
from customers c
left join purchase_orders o
  on o.customer_id = c.id
group by c.id, c.name
order by c.id
```

Mapping:

```java
@SqlResultSetMapping(
    name = "CustomerSpendDto",
    classes = {
        @ConstructorResult(
            targetClass = com.example.dto.CustomerSpendRow.class,
            columns = {
                @ColumnResult(
                    name = "customer_id", type = Long.class
                ),
                @ColumnResult(
                    name = "customer_name", type = String.class
                ),
                @ColumnResult(
                    name = "total_spent", type = BigDecimal.class
                )
            }
        )
    }
)
```

Execution:

```java
List<?> rows = em.createNativeQuery("""
    select c.id as customer_id,
           c.name as customer_name,
           coalesce(sum(o.total), 0) as total_spent
    from customers c
    left join purchase_orders o
      on o.customer_id = c.id
    group by c.id, c.name
    order by c.id
    """, "CustomerSpendDto")
    .getResultList();

for (Object value : rows) {
    CustomerSpendRow row = (CustomerSpendRow) value;

    System.out.println(
        row.customerName() + ": " + row.totalSpent()
    );
}
```

Expected output:

```text
An: 200.50
Bình: 250.00
Chi: 0.00
```

### 11.1. Order of `ColumnResult` Entries Must Match the Constructor

The constructor takes:

```text
(Long customerId, String customerName, BigDecimal totalSpent)
```

Therefore `@ConstructorResult.columns` must be declared in this exact order, even if the SQL SELECT lists columns in a different order.

Do not assume the provider matches constructors by **parameter name**. It relies on the column list and constructor parameter types/positions.

### 11.2. DTOs Are Not Managed Entities

`CustomerSpendRow` is a read-only value object and does not participate in dirty checking. Hibernate does not issue an UPDATE if the application creates a new DTO.

Special case: `@ConstructorResult(targetClass=SomeEntity.class)` does not automatically produce a managed entity like `@EntityResult`. The specification states that entity objects constructed via constructor results can be in **new or detached** state depending on whether the primary key is populated. Therefore, do not use `ConstructorResult` to build a “partial managed entity.”

## 12. Combining Entity and Scalar

Requirement: return a managed `Customer` along with that customer's order count.

SQL:

```sql
select
    c.id as c_id,
    c.name as c_name,
    c.email as c_email,
    c.status as c_status,
    count(o.id) as order_count
from customers c
left join purchase_orders o on o.customer_id = c.id
group by c.id, c.name, c.email, c.status
order by c.id
```

Mapping:

```java
@SqlResultSetMapping(
    name = "CustomerWithOrderCount",
    entities = {
        @EntityResult(
            entityClass = Customer.class,
            fields = {
                @FieldResult(name = "id", column = "c_id"),
                @FieldResult(name = "name", column = "c_name"),
                @FieldResult(name = "email", column = "c_email"),
                @FieldResult(name = "status", column = "c_status")
            }
        )
    },
    columns = {
        @ColumnResult(
            name = "order_count", type = Long.class
        )
    }
)
```

Reading:

```java
List<?> result = em.createNativeQuery(sql, "CustomerWithOrderCount")
    .getResultList();

for (Object value : result) {
    Object[] row = (Object[]) value;

    Customer customer = (Customer) row[0];
    long count = ((Number) row[1]).longValue();

    System.out.println(customer.getName() + ": " + count);
}
```

Each row contains `[managed Customer, Long orderCount]`. With the sample data: An = 2, Bình = 1, Chi = 0.

### 12.1. Why Use `count(o.id)`?

With `LEFT JOIN`, a customer with no orders still produces a NULL-extended row on the order side.

- `COUNT(o.id)` counts 0 when there are no orders.
- `COUNT(*)` counts the null-extended row as well, yielding 1.

Therefore, choose `count(o.id)` if the goal is the actual number of orders.

### 12.2. Mixed Results Do Not Alter Entity Lifecycle

The scalar `order_count` is not a field of `Customer`. Hibernate does not automatically keep it in sync after another order is created. To get fresh counts, re-query taking transaction isolation and caching into account.

## 13. Two Entities in the Same Row

When a query JOINs `Customer` and `PurchaseOrder`, a single row can contain both entities.

The SQL must select all mapped columns of each entity with distinct aliases:

```sql
select
    c.id as c_id,
    c.name as c_name,
    c.email as c_email,
    c.status as c_status,
    o.id as o_id,
    o.order_no as o_order_no,
    o.customer_id as o_customer_id,
    o.total as o_total,
    o.status as o_status,
    o.created_at as o_created_at,
    o.version as o_version
from customers c
join purchase_orders o on o.customer_id = c.id
order by c.id, o.id
```

Mapping:

```java
@SqlResultSetMapping(
    name = "CustomerAndOrder",
    entities = {
        @EntityResult(
            entityClass = Customer.class,
            fields = {
                @FieldResult(name = "id", column = "c_id"),
                @FieldResult(name = "name", column = "c_name"),
                @FieldResult(name = "email", column = "c_email"),
                @FieldResult(name = "status", column = "c_status")
            }
        ),
        @EntityResult(
            entityClass = PurchaseOrder.class,
            fields = {
                @FieldResult(name = "id", column = "o_id"),
                @FieldResult(
                    name = "orderNumber", column = "o_order_no"
                ),
                @FieldResult(
                    name = "customer", column = "o_customer_id"
                ),
                @FieldResult(name = "total", column = "o_total"),
                @FieldResult(name = "status", column = "o_status"),
                @FieldResult(
                    name = "createdAt", column = "o_created_at"
                ),
                @FieldResult(name = "version", column = "o_version")
            }
        )
    }
)
```

Execution:

```java
List<?> raw = em.createNativeQuery(sql, "CustomerAndOrder")
    .getResultList();

for (Object value : raw) {
    Object[] row = (Object[]) value;

    Customer customer = (Customer) row[0];
    PurchaseOrder order = (PurchaseOrder) row[1];
}
```

Because there are two `EntityResult` entries, each row is an `Object[]` containing two entities.

### 13.1. One Customer Can Appear in Multiple SQL Rows

Sample data:

```text
Customer#1 | Order#101
Customer#1 | Order#102
Customer#2 | Order#103
```

Within the same persistence context, Hibernate typically reuses **one managed `Customer` instance** for identity `(Customer, 1)`, even though the SQL returns `Customer#1` in two result rows.

Do not confuse:
- Number of SQL rows.
- Number of elements in the result list.
- Number of distinct entity identities.
- Number of managed Java instances in the persistence context.

If you need a single customer along with a list of orders, you can group DTO rows in Java or use a different fetch plan/JPQL query; do not assume a two-entity native result mapping builds a populated owner collection.

## 14. Mapping Entity + DTO + Scalar

`@SqlResultSetMapping` allows `entities`, `classes`, and `columns` groups to coexist.

For example, if a mapping has:

```text
entities = [Customer]
classes  = [CustomerSpendRow]
columns  = [rank_no, order_count]
```

each row is packed in the order:

```text
row[0] = managed Customer
row[1] = CustomerSpendRow DTO
row[2] = rank_no scalar
row[3] = order_count scalar
```

This is the order of **mapping components**. The actual SQL SELECT order may differ as long as each alias points to the right column and constructor arguments are ordered properly.

Avoid mixing too many components if the UI only needs a single DTO: complex result shapes increase the risk of cast errors. Combine entities and scalars only when the use case genuinely requires a **managed entity alongside aggregated metrics**.

## 15. `@NamedNativeQuery` and Registered Mappings

When native SQL is stable and reused, it can be named:

```java
@NamedNativeQuery(
    name = "Customer.spendReport",
    query = """
        select c.id as customer_id,
               c.name as customer_name,
               coalesce(sum(o.total), 0) as total_spent
        from customers c
        left join purchase_orders o
          on o.customer_id = c.id
        group by c.id, c.name
        order by c.id
        """,
    resultSetMapping = "CustomerSpendDto"
)
@Entity
@Table(name = "customers")
public class Customer {
    // Fields...
}
```

Usage:

```java
List<?> results = em.createNamedQuery("Customer.spendReport")
    .getResultList();
```

Place `@SqlResultSetMapping` and `@NamedNativeQuery` on a managed type/metadata scanned by the provider. Do not place them solely on a DTO record expecting the ORM to register it as entity metadata.

Mapping names must be unique within the persistence unit and clear, such as `CustomerSpendDto` or `CustomerAndOrder`.

## 16. Hibernate `NativeQuery.addScalar()` API

When you do not want to define static annotations, Hibernate supports programmatic mapping:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery("""
    select c.id as customer_id,
           c.name as customer_name
    from customers c
    where c.status = :status
    order by c.id
    """);

query.addScalar("customer_id", Long.class);
query.addScalar("customer_name", String.class);
query.setParameter("status", "ACTIVE");

List<?> rows = query.getResultList();
```

This is Hibernate-specific, not JPA-portable. The result is two scalars according to the declared aliases, normally packed into `Object[]` per row.

### 16.1. Benefits of `addScalar`

- Identifies the column aliases to read.
- Declares the corresponding Java types.
- Reduces reliance on JDBC metadata inference.
- Useful for aggregates, custom SQL functions, and vendor types.
- Avoids creating one-off annotation mappings if the codebase already depends on Hibernate.

Overloads accepting `Class`, basic types, or type references may vary by Hibernate version. Consult the Javadoc for your exact Hibernate major version.

### 16.2. `addScalar` Does Not Create Entities

The mapping:

```java
query.addScalar("customer_id", Long.class);
query.addScalar("customer_name", String.class);
```

does not create a managed `Customer`, even if the two scalars share names with entity attributes.

## 17. Hibernate `NativeQuery.addEntity()` API

Hibernate also allows declaring entity results:

```java
Session session = entityManager.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery("""
    select id, name, email, status
    from customers
    where status = :status
    """);

query.addEntity(Customer.class);
query.setParameter("status", "ACTIVE");

List<?> customers = query.getResultList();
```

Similar to `resultClass=Customer.class`, Hibernate hydrates the entity. Complete persistent state must be selected.

There are `addEntity` overloads taking table aliases/entity names for complex SQL joins. When returning multiple entities, read the Javadoc and ensure unique aliases, avoiding `SELECT c.*, o.*` which causes duplicate labels.

### 17.1. When to Choose JPA Mapping vs. Hibernate API?

| Need | Choose |
| --- | --- |
| Portable, static, reusable mapping | `@SqlResultSetMapping` |
| Simple entity, full columns | `createNativeQuery(sql, Entity.class)` |
| Flexible scalar mapping | Hibernate `addScalar` |
| SQL query shape changes by use case | Hibernate result mapping/transformer |
| Two entities + scalar with stable aliases | `@EntityResult` + `@ColumnResult` |
| Read-only reports | `@ConstructorResult` DTO or explicit mapper |

## 18. `TupleTransformer` for Creating DTOs

Hibernate provides `TupleTransformer` per row. Example:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery("""
    select c.id as customer_id,
           c.name as customer_name,
           coalesce(sum(o.total), 0) as total_spent
    from customers c
    left join purchase_orders o
      on o.customer_id = c.id
    group by c.id, c.name
    """);

query.addScalar("customer_id", Long.class);
query.addScalar("customer_name", String.class);
query.addScalar("total_spent", BigDecimal.class);

var mappedQuery = query.setTupleTransformer(
    (tuple, aliases) -> new CustomerSpendRow(
        ((Number) tuple[0]).longValue(),
        (String) tuple[1],
        (BigDecimal) tuple[2]
    )
);

List<?> rows = mappedQuery.getResultList();
```

Each element is a DTO produced by the transformer. Exact generic signatures may vary by Hibernate version; the example focuses on the callback receiving `tuple` and `aliases`.

### 18.1. Use Aliases Carefully

`aliases` represents the labels/aliases of mapped columns. You can use them to look up positions:

```java
Map<String, Integer> indexByAlias = new HashMap<>();
for (int i = 0; i < aliases.length; i++) {
    indexByAlias.put(aliases[i], i);
}
```

However, you must ensure aliases are non-duplicate, not unexpectedly null, and handle driver/database case folding.

`TupleTransformer` operates **row by row**, while Hibernate APIs like `ResultListTransformer` transform the entire list. Do not introduce complex transformers if `@ConstructorResult` already suffices.

## 19. JPA `Tuple`, Maps, and Portability

In JPQL/Criteria, `Tuple` enables accessing projections by alias/type. Native SQL with result type `Tuple` may be supported by Hibernate in certain overloads/versions, but **should not be treated as an identical portable contract across all JPA providers**.

With an unmapped native query:

```java
Object row = em.createNativeQuery(
    "select id, name from customers"
).getResultList().get(0);
```

do not arbitrarily cast:

```java
Map<String, Object> map = (Map<String, Object>) row;
```

Default JPA mapping does not turn each row into a map keyed by column names.

To map by alias, use a transformer, JDBC adapter, or projection mapping explicitly supported in your stack.

## 20. JDBC Types and Java Types

A value passes through multiple layers:

```text
SQL type: NUMERIC(18,2)
     |
     v
JDBC metadata/extraction
     |
     v
Hibernate basic type / result mapping
     |
     v
Java BigDecimal
```

Do not conflate the three concepts:

- SQL database type: `BIGINT`, `NUMERIC`, `DATE`, `TIMESTAMP`, `JSONB`, etc.
- JDBC type code/driver representation.
- Java type: `Long`, `BigDecimal`, `LocalDateTime`, `UUID`, `String`, etc.

### 20.1. Numbers and Currency

`COUNT`/`SUM` can be inferred by the provider into different Java numeric types depending on the SQL expression and dialect.

- Counts: `Number.longValue()` when values fit safely in range.
- Money: retain `BigDecimal` and precision/scale; avoid `double`.
- Decimal aggregates: verify `SUM`/`AVG` type derivation.
- DTO constructors: declare `@ColumnResult(type=BigDecimal.class)` when explicit types are needed.

### 20.2. Date/Time and Timezone

`TIMESTAMP` in a raw scalar query may be returned by JDBC as `java.sql.Timestamp` or an appropriate `java.time` type depending on provider/version. Do not cast straight to `LocalDateTime` without knowing the actual type.

`TIMESTAMP WITH TIME ZONE`, `Instant`, `OffsetDateTime`, and `LocalDateTime` do not have the same semantics. When building DTOs, check the mapping and the application/database timezone policy.

### 20.3. Boolean, Enum, UUID, JSON

- `BOOLEAN`/`BIT`/`SMALLINT` can yield different Java types.
- Entity enums use `@Enumerated`/converters, whereas raw scalars usually reflect the DB representation unless a converter/type is declared.
- UUIDs may be native DB UUIDs, binary, or VARCHAR.
- Vendor JSON types may return `String`, a driver object, or a configured Hibernate type.
- LOBs/arrays may require separate JDBC/streaming lifecycles.

**Entity result mapping** has attribute/converter metadata. **Raw scalars** do not automatically know which entity field converter a column label belonged to.

## 21. NULLs and OUTER JOINs in Multi-Column Results

Example:

```sql
select c.id as customer_id,
       o.total as order_total
from customers c
left join purchase_orders o on o.customer_id = c.id
```

Customer Chi has no orders, so `order_total` is NULL.

```java
Object[] row = (Object[]) value;

long customerId = ((Number) row[0]).longValue();
BigDecimal total = (BigDecimal) row[1]; // May be null.
```

Do not write:

```java
long total = ((Number) row[1]).longValue();
```

if the column can be null: it will throw a `NullPointerException`, in addition to truncating fractional digits.

DTOs should usually use wrapper/nullable types for outer-joined scalars. If the domain needs a default of 0, use `coalesce` intentionally.

## 22. Inheritance, Discriminator, and Embedded State

An entity hierarchy:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
public abstract class Payment {
    @Id
    private Long id;
}
```

When native SQL returns `Payment`, the provider needs enough metadata to determine the concrete subtype. `@EntityResult` has an attribute:

```java
@EntityResult(
    entityClass = Payment.class,
    discriminatorColumn = "p_type",
    fields = {
        @FieldResult(name = "id", column = "p_id")
    }
)
```

The SQL must select `payment_type AS p_type` and the relevant persistent columns. This snippet is an illustrative structure, **not a complete mapping** for a real hierarchy.

With `JOINED` inheritance, secondary tables, composite IDs, or embedded state, mapping becomes more complex. Do not select only the base ID and expect the ORM to figure out all subtype columns on its own.

## 23. Native Entity Results and First-Level Cache

If the same `EntityManager` already manages `Customer#1`:

```java
Customer byFind = em.find(Customer.class, 1L);

Customer byNative = (Customer) em.createNativeQuery("""
    select id, name, email, status
    from customers
    where id = ?
    """, Customer.class)
    .setParameter(1, 1L)
    .getSingleResult();

System.out.println(byFind == byNative); // Usually true.
```

The persistence context enforces an identity map: the same persistent key is represented by a single managed instance within the context.

Therefore:

- Native SQL may still execute to identify returned rows.
- The provider can reuse the managed instance rather than creating a second object.
- Do not assume a native SELECT **overwrites already-managed state** with the freshly queried data.
- If you need to reload DB state, use `refresh()` under appropriate transaction/isolation settings.
- DTO/scalar results do not share these identity-map semantics.

### 23.1. DTOs Are Not Dirty-Checked by Hibernate

```java
CustomerSpendRow row = ...;
```

DTOs do not automatically generate SQL UPDATEs when values change. For large reports, this is an advantage: there is no need to manage numerous entities in the L1 cache.

## 24. Native Queries, Flush, and Query Synchronization

A transaction with pending changes:

```java
Customer customer = em.find(Customer.class, 1L);
customer.rename("New Name");

Object value = em.createNativeQuery(
    "select name from customers where id = ?"
).setParameter(1, 1L).getSingleResult();
```

Whether the native query sees the new or old state can depend on flush mode, the API used to bootstrap Hibernate (JPA `EntityManager` vs. native `Session`), version, and query synchronization.

If business logic requires ensuring pending DML has been sent:

```java
em.flush();
Object value = em.createNativeQuery(
    "select name from customers where id = ?"
).setParameter(1, 1L).getSingleResult();
```

**Flush is not commit**: DML can still be rolled back within the transaction.

Hibernate `NativeQuery` has APIs like `addSynchronizedEntityClass()` to notify it of related entity spaces for auto-flush and query cache synchronization according to version semantics. Do not assume native SQL always automatically detects all affected tables.

## 25. Native DML Differs from Native Entity SELECT

Native UPDATE:

```java
int affected = em.createNativeQuery("""
    update customers
    set status = ?
    where id = ?
    """)
    .setParameter(1, "INACTIVE")
    .setParameter(2, 1L)
    .executeUpdate();
```

executes directly at the database and **does not go through dirty checking of each managed `Customer`** the way modifying an entity field normally does.

If `Customer#1` was already in the L1 cache, the object's status may still be stale. Plan `flush()`, `refresh()`/`clear()`, and transaction boundaries accordingly.

If an entity has `@Version`, native bulk SQL does not automatically increment or check the version like a Hibernate-managed entity update. All write paths must agree on a concurrency control mechanism.

Do not call `clear()` arbitrarily when unflushed pending changes exist: it can discard Java changes that have not been synchronized.

## 26. Pagination and Multiple Rows per Entity

JPA allows:

```java
List<?> page = em.createNativeQuery("""
    select id, name, email, status
    from customers
    order by id
    """, Customer.class)
    .setFirstResult(20)
    .setMaxResults(10)
    .getResultList();
```

Hibernate/dialect applies pagination according to SQL capabilities. Always include a deterministic `ORDER BY` when paginating; never rely on physical table order.

If a query JOINs customers with orders, one customer can appear across multiple SQL rows. Limiting SQL rows is not equivalent to limiting **distinct customers**.

One approach:

1. Query the IDs of root entities for the desired page.
2. Query details/DTOs for those IDs.
3. Preserve page order via sorting/reordering.
4. Build a separate count query using `count(distinct root.id)` or `EXISTS` with proper semantics.

Do not write a native query that fetches an entire entity graph just to display two columns on a summary screen.

## 27. Manual DTO Mapper When There Are Few Columns

For small queries, `Object[]` can be converted to a record in Java:

```java
public record SimpleCustomerRow(
    Long id,
    String name
) {}

List<?> rawRows = em.createNativeQuery("""
    select id, name
    from customers
    where status = ?
    order by id
    """)
    .setParameter(1, "ACTIVE")
    .getResultList();

List<SimpleCustomerRow> customers = new ArrayList<>();

for (Object value : rawRows) {
    Object[] columns = (Object[]) value;
    customers.add(new SimpleCustomerRow(
        ((Number) columns[0]).longValue(),
        (String) columns[1]
    ));
}
```

Pros: SQL and Java mapper sit close together and are easy to inspect.

Cons: depends on position and runtime casts; hard to maintain if reused widely. When projections are complex or long-lived, `@ConstructorResult`/a dedicated tested mapper is usually clearer.

## 28. Security: Raw SQL Must Enforce Access Control Explicitly

Native SQL written directly against tables:

```sql
select * from purchase_orders
```

does not automatically inherit all application-level conditions from JPQL repositories, Hibernate filters, or soft-delete mappings. Depending on provider mechanisms, the SQL may bypass tenant predicates or soft-delete restrictions if you do not write them.

In a multi-tenant system:

- Obtain `tenantId` from the authenticated context, never trusting a client-supplied parameter.
- Filter by tenant on the root table and in joins/subqueries per the data model.
- Use database row-level security if available, and test it thoroughly.
- Never allow raw native queries to return another tenant's data.
- Bind values, whitelist column/ORDER BY names, and never concatenate raw input.

Example:

```java
em.createNativeQuery("""
    select id, order_no, total
    from purchase_orders
    where tenant_id = ?
    """)
  .setParameter(1, currentTenantId)
  .getResultList();
```

This query assumes the real schema has `tenant_id`, which was not part of the initial example DDL; add the corresponding column/schema/constraints when implementing multi-tenancy.

Do not enable SQL bind-parameter logging in production when queries involve emails, tokens, personal information, or payment data.

## 29. Performance: Choose Entity or DTO?

| Use case | Suitable Approach |
| --- | --- |
| Single aggregate value | Single scalar `Number` or `@ColumnResult` |
| List of a few fields for UI | `Object[]`-mapped DTO/`@ConstructorResult` |
| Entity needing further edits in transaction | `resultClass` or `@EntityResult` |
| Entity + one aggregate metric | `@EntityResult` + `@ColumnResult` |
| SQL JOIN of two entities needing managed objects | Two `@EntityResult` entries |
| Runtime-flexible projection | `NativeQuery.addScalar`/transformer |
| Very large report | DTO projection/streaming/appropriate JDBC |
| Query portable across multiple DBMSs | Prefer HQL/JPQL/Criteria when possible |

A query issuing few statements but returning millions of SQL rows and hydrating millions of managed entities can create heavy memory/GC pressure. `ResultSet` streaming and transaction/connection lifetimes must be managed carefully; never open a database cursor and hold it across minutes of uncontrolled processing.

### 29.1. Indexes and Query Plans Matter More Than Mapper Syntax

`@ConstructorResult` does not make SQL faster if the database still scans a large table. Measure:

- Number of statements and SQL rows.
- `EXPLAIN`/query plan.
- Indexes on FKs and filter columns.
- Data distribution/cardinality.
- Cost of DISTINCT/GROUP BY/ORDER BY.
- Heap, GC, timeouts, and connection duration.

## 30. Integration Tests for Result Shapes

Test against a production-like database to catch differences in JDBC numeric/time/UUID types and SQL alias handling.

### 30.1. Scalar COUNT

```java
@Test
void countIsNumeric() {
    Object raw = em.createNativeQuery(
        "select count(*) from customers"
    ).getSingleResult();

    assertEquals(3L, ((Number) raw).longValue());
}
```

### 30.2. Multi-Column Result

```java
@Test
void twoColumnsAreInSelectOrder() {
    Object value = em.createNativeQuery("""
        select id, name
        from customers
        where id = ?
        """)
        .setParameter(1, 1L)
        .getSingleResult();

    Object[] row = (Object[]) value;
    assertEquals(1L, ((Number) row[0]).longValue());
    assertEquals("An", row[1]);
}
```

### 30.3. Managed Entity

```java
@Test
void nativeEntitySharesPersistenceContextIdentity() {
    Customer fromFind = em.find(Customer.class, 1L);

    Customer fromNative = (Customer) em.createNativeQuery("""
        select id, name, email, status
        from customers
        where id = ?
        """, Customer.class)
        .setParameter(1, 1L)
        .getSingleResult();

    assertSame(fromFind, fromNative);
    assertTrue(em.contains(fromNative));
}
```

### 30.4. Constructor Mapping

```java
@Test
void nativeDtoConstructorMappingReturnsRecord() {
    List<?> rows = em.createNativeQuery("""
        select c.id as customer_id,
               c.name as customer_name,
               coalesce(sum(o.total), 0) as total_spent
        from customers c
        left join purchase_orders o
          on o.customer_id = c.id
        group by c.id, c.name
        order by c.id
        """, "CustomerSpendDto")
        .getResultList();

    assertFalse(rows.isEmpty());
    assertInstanceOf(CustomerSpendRow.class, rows.get(0));
}
```

### 30.5. Entity + Scalar

```java
@Test
void mixedMappingHasEntityAndCount() {
    List<?> rows = em.createNativeQuery("""
        select c.id as c_id,
               c.name as c_name,
               c.email as c_email,
               c.status as c_status,
               count(o.id) as order_count
        from customers c
        left join purchase_orders o on o.customer_id = c.id
        group by c.id, c.name, c.email, c.status
        order by c.id
        """, "CustomerWithOrderCount")
        .getResultList();

    Object[] first = (Object[]) rows.get(0);
    assertInstanceOf(Customer.class, first[0]);
    assertEquals(2L, ((Number) first[1]).longValue());
}
```

These snippets are **illustrative test bodies** without JUnit fixture/seed/cleanup setup. They require a real `EntityManagerFactory`, proper `EntityManager` lifecycle, and provider-discovered classes/mappings. In JUnit 5, `assertInstanceOf` is available in suitable versions; older versions can use `instanceof`.

Tests must verify **specific values, exact types, and row counts**, not merely that the query “does not throw an exception.”

## 31. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ClassCastException: Object[] -> Customer` | Returning multiple scalars while casting to entity | Use `resultClass`/`EntityResult` |
| `ClassCastException: Number -> Object[]` | Query selects only one column | Read scalar |
| `Column not found` | Mapping alias differs from SQL label | Align aliases |
| Non-unique discovered SQL alias | Two tables share `id`/`status` | Use unique aliases |
| Unable to hydrate entity | Missing persistent columns/FK/version | Select all required fields |
| DTO constructor mismatch | Wrong column type/order | Check `ConstructorResult.columns` |
| Casting COUNT to Long fails | Driver returns another numeric type | Use `Number`/`ColumnResult` type |
| `SUM(total)` is null | No matching rows | Use `COALESCE` per business logic |
| Wrong LEFT JOIN count | Used `COUNT(*)` | Use `COUNT(child.id)` |
| Customer appears twice | One customer has multiple orders | Aggregate/DTO/distinct count |
| Native result entity has old state | L1 reuses managed object | Refresh/new context when appropriate |
| Native UPDATE does not update managed object | DML bypasses dirty checking | Proper transaction/refresh/clear |
| Mapping name not found | Annotation not scanned | Place on managed type, verify persistence unit |
| Query runs on H2 but fails on PostgreSQL | Different SQL/driver/dialect | Test on the real database |
| SQL leaks tenant data | Native query missing tenant predicate | Explicit security/tenant scope |

## 32. Result Mapping Selection Workflow

1. **Identify what needs to be returned:** one scalar, multiple columns, an entity, or a mixed result?
2. **Is a managed entity needed?** If not, prefer DTO/projection to avoid hydrating full entities.
3. **Does the SQL select enough persistent columns?** With entity mapping, ID/FK/version/discriminator must be included when needed.
4. **Do columns have unique aliases?** Especially in multi-table JOINs sharing `id` or `status`.
5. **What are the JDBC/Java types?** Check numeric, temporal, UUID, JSON, boolean, and nullable values.
6. **Is the mapping one-off or reusable?** Manual `Object[]` for small queries; `@ConstructorResult`/`@EntityResult` for stable contracts.
7. **Are Hibernate-specific APIs needed?** Use `addScalar`, `addEntity`, `TupleTransformer` when there is a clear benefit.
8. **Is the result array ordered properly?** `entities -> classes -> columns` for multi-component mappings.
9. **Does L1 context hold stale state?** Native entity mapping does not refresh already-managed objects by default.
10. **Does DML/flush affect the query?** Choose appropriate transaction boundaries and synchronization.
11. **Are there tenant/security policies?** Never drop protective predicates because raw SQL is used.
12. **Test the production dialect.** Verify SQL, aliases, result shape, nulls, precision, and query plan.

## 33. Scenario Exercises

### Exercise 1 — Scalar or Entity?

```sql
select name from customers where id = ?
```

Can the default result be cast directly to `Customer`?

**Answer:** No. This is a `String` scalar; there is not enough data to hydrate a managed entity.

### Exercise 2 — Multi-Column Result

```sql
select id, name, status from customers
```

What type does a single row typically return by default?

**Answer:** `Object[]`, with three elements in SELECT order.

### Exercise 3 — COUNT Type Differences

DB A returns `Long`, DB B returns `BigInteger` for COUNT. How can you read it flexibly?

**Answer:** `((Number) query.getSingleResult()).longValue()`, assuming the result fits in `long`. An explicit typed mapping can also be declared if needed.

### Exercise 4 — Partial Entity

SQL selects only `id, name`, while `Customer` also has `email` and `status`. Should `Customer.class` be used as the result?

**Answer:** No. Entity mapping requires full persistent state; use a two-column DTO.

### Exercise 5 — Two ID Columns

JOINing `customer` and `order` both have `id`. How do you avoid ambiguous column labels?

**Answer:** `c.id AS c_id`, `o.id AS o_id` and map them separately.

### Exercise 6 — FieldResult

```java
@FieldResult(name="orderNumber", column="o_order_no")
```

What do these two attributes refer to?

**Answer:** `name` is the Java property; `column` is the SQL result alias.

### Exercise 7 — Constructor Order

A record takes `(Long, String, BigDecimal)`, while the mapping specifies `(BigDecimal, String, Long)`. Result?

**Answer:** Constructor mismatch or type conversion error; `ColumnResult` order must match the constructor.

### Exercise 8 — Mixed Mapping

A mapping has one `EntityResult(Customer)` and one `ColumnResult(order_count)`. What is each row?

**Answer:** `Object[]` where `[0]` is the managed `Customer` and `[1]` is the scalar count.

### Exercise 9 — Two Entity Results

Both `Customer` and `PurchaseOrder` appear in one SQL row. What does a mapping with two `EntityResult`s return?

**Answer:** `Object[]` containing the two entities in the order declared in `entities`.

### Exercise 10 — ConstructorResult Entity

Does `ConstructorResult(targetClass=Customer.class)` automatically produce a managed `Customer`?

**Answer:** No. Entity objects created by constructor results may be new/detached; use `EntityResult` if a managed entity is required.

### Exercise 11 — Null via LEFT JOIN

Customer Chi has no orders. What does `SUM(o.total)` return?

**Answer:** Typically NULL; use `COALESCE(SUM(o.total),0)` if a 0 total is desired.

### Exercise 12 — COUNT(*) via LEFT JOIN

Customer Chi has no orders yet. What can `COUNT(*)` return in Chi's group?

**Answer:** One, because of the null-extended row. `COUNT(o.id)` returns 0.

### Exercise 13 — Native DML

A native UPDATE changes `Customer.status`, yet an already-loaded entity still has the old value. Why?

**Answer:** Bulk native SQL does not automatically synchronize managed state in the persistence context. Intentional refresh/clear is required.

### Exercise 14 — Monetary Scalar

You have `BigDecimal("200.50")`. Is `.longValue()` safe?

**Answer:** Not for currency, because the fractional part is lost.

### Exercise 15 — Result-Set Mapping Group Order

A mapping has `entities=[Customer]`, `classes=[CustomerSpendRow]`, `columns=[rank]`. What is the `Object[]` order?

**Answer:** `Customer`, `CustomerSpendRow`, `rank`; that follows the mapping-component order rather than SQL SELECT order alone.

### Exercise 16 — Multi-Tenant

A native query omits the tenant predicate while the HQL repository includes it. Is it automatically safe?

**Answer:** No. Native SQL must be protected by tenant/security predicates or verified database RLS.

## 34. Official References

- [Jakarta Persistence 3.2 Specification — Native SQL & SQL result set mappings](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity, constructor, scalar, and composite query results.
- [Jakarta Persistence 3.2 — `SqlResultSetMapping`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/SqlResultSetMapping.html): `entities`, `classes`, `columns`.
- [Jakarta Persistence 3.2 — `EntityResult`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityResult.html): entity mapping and requirement for complete persistent state columns.
- [Jakarta Persistence 3.2 — `FieldResult`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/FieldResult.html): Java property and SQL alias mapping.
- [Jakarta Persistence 3.2 — `ConstructorResult`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/ConstructorResult.html): DTO constructor, column order, entity constructor result lifecycle.
- [Jakarta Persistence 3.2 — `ColumnResult`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/ColumnResult.html): scalar results and explicit Java types.
- [Jakarta Persistence 3.2 — `NamedNativeQuery`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/NamedNativeQuery.html): named native queries and result mappings.
- [Hibernate ORM User Guide — Native SQL](https://docs.hibernate.org/stable/orm/userguide/html_single/#sql): native result handling, entity returns, scalar returns, synchronization.
- [Hibernate ORM Javadoc — `NativeQuery`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/query/NativeQuery.html): `addScalar`, `addEntity`, typed native mapping.
- [Hibernate ORM Javadoc — `TupleTransformer`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/query/TupleTransformer.html): transforming each row into a Java object.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/stable/orm/userguide/html_single/#pc): identity map and managed state.
- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): COUNT/SUM/AVG and null behavior.

**Version scope:** `SqlResultSetMapping`, `EntityResult`, `ColumnResult`, and `ConstructorResult` belong to Jakarta Persistence. `NativeQuery.addScalar/addEntity` and transformers are Hibernate-specific; signatures may change across major versions. SQL grammar, alias folding, and Java/JDBC types depend on the DBMS/driver. Verify against your exact deployment versions.

## Conclusion

**Native SQL mapping must start from the desired result shape**, not from a habit of casting `Object`. One column is normally a scalar; multiple columns are a tuple/DTO; an entity requires full persistent columns and is managed by the persistence context; an entity + scalar or multi-entity result requires an explicit mixed mapping.

`@SqlResultSetMapping` describes these elements using `@ColumnResult`, `@EntityResult`, `@FieldResult`, and `@ConstructorResult`. With multiple mapping components, each row is an `Object[]` ordered **entity -> constructor -> scalar**. Hibernate also offers `NativeQuery.addScalar`, `addEntity`, and tuple transformers for programmatic mapping.

To keep systems resilient, **assign unique SQL aliases, preserve accurate JDBC/Java types, select full state when returning entities, use DTOs for reports, distinguish L1-managed data from scalar snapshots, control flushes/native DML and tenant/security constraints**, and test everything against the real DBMS. A native query that executes without error does not prove the Java data has the right types, lifecycle, or business meaning.
