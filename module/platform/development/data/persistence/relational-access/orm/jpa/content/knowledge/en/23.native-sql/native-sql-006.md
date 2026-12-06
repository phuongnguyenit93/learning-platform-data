# Using `EntityResult`, `FieldResult`, and `ColumnResult` in JPA Native SQL

## 1. The Problem: SQL Returns Rows and Columns, JPA Needs Entities or Java Values

When using **Jakarta Persistence (JPA)**, JPQL queries normally work with entity names and Java property names:

```java
List<Customer> customers = em.createQuery(
    "SELECT c FROM Customer c WHERE c.tier = :tier",
    Customer.class
).setParameter("tier", "GOLD")
 .getResultList();
```

The provider knows which table `Customer` maps to, which column is the primary key, which column belongs to `fullName`, and how to convert database rows into entities.

However, certain problems require **Native SQL**:

- Reports using SQL queries already tuned for a specific database.
- Using CTEs, window functions, database-specific aggregations, or functions not yet supported by the JPQL version.
- Joining multiple tables or views and returning renamed columns.
- Needing both a **managed entity** and **computed metrics**, such as each customer's order count.
- An SQL query returning aliases such as `customer_key`, `display_name`, while the entity maps original columns `id` and `full_name`.

SQL example:

```sql
SELECT
    c.id AS customer_key,
    c.full_name AS display_name,
    c.tier AS customer_tier,
    c.row_version AS customer_version,
    COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN purchase_orders o
       ON o.customer_id = c.id
GROUP BY c.id, c.full_name, c.tier, c.row_version;
```

The SQL result looks like:

| `customer_key` | `display_name` | `customer_tier` | `customer_version` | `order_count` |
|---:|---|---|---:|---:|
| 1 | An | GOLD | 2 | 2 |
| 2 | Bình | STANDARD | 0 | 0 |
| 3 | Chi | SILVER | 1 | 1 |

The application may want each row turned into:

```text
Object[] {
    Customer managedEntity,
    Long orderCount
}
```

Here there are **two kinds of results**:

1. `Customer` columns forming **an entity**.
2. `order_count` as **a scalar value**, not a property stored on the entity.

JPA provides `@SqlResultSetMapping` along with three key components:

- **`@EntityResult`**: a group of columns in the result set representing an entity.
- **`@FieldResult`**: which column/alias feeds which persistent attribute of that entity.
- **`@ColumnResult`**: a single column/expression in the result set returned as a scalar value.

These are the central tools of this lesson.

### 1.1. Goals After This Lesson

After studying this, you will be able to:

1. Choose between `createNativeQuery(sql, Entity.class)` and `@SqlResultSetMapping`.
2. Map SQL aliases differing from original column names using `@EntityResult` and `@FieldResult`.
3. Retrieve `COUNT`, `SUM`, and SQL expression results using `@ColumnResult`.
4. Combine **entity + scalar** in a single result row and unpack `Object[]` accurately.
5. Handle entities with **composite keys / `@EmbeddedId`**.
6. Use mappings with `@NamedNativeQuery`.
7. Distinguish managed entity results from DTOs built via `@ConstructorResult`.
8. Avoid missing primary keys, mismatched aliases, type mismatches, and accidentally using under-loaded entities.

---

## 2. Overview Diagram

```text
                            Native SQL
                                |
                                v
                      JDBC ResultSet rows
             +------------------+----------------+
             |                  |                |
         customer_key       display_name     order_count
             |                  |                |
             +---------+--------+                |
                       |                         |
                       v                         v
                @EntityResult               @ColumnResult
                       |                         |
              +--------+--------+                |
              |                 |                |
          @FieldResult     @FieldResult          |
          id <- alias      fullName <- alias     |
              |                 |                |
              +--------+--------+                |
                       |                         |
                       v                         v
                Customer entity                Long
                       |                         |
                       +------------+------------+
                                    |
                                    v
                              Object[] row
                       [ Customer, orderCount ]
```

`@SqlResultSetMapping` is **pre-declared metadata** describing how to transform an SQL result set into Java results. It is not an SQL query, does not execute queries itself, and does not replace `@Entity` / `@Column` entity mappings.

**Key takeaway:** SQL determines **which columns are returned**; `@SqlResultSetMapping` determines **which objects/values those columns are interpreted as**.

## 3. Annotations You Need to Know

### 3.1. `@SqlResultSetMapping`

A named mapping:

```java
@SqlResultSetMapping(
    name = "CustomerNativeMapping",
    entities = @EntityResult(
        entityClass = Customer.class
    )
)
```

Key attributes of `@SqlResultSetMapping`:

| Attribute | Purpose |
|---|---|
| `name` | Mapping name, referenced in `createNativeQuery(..., mappingName)` or `@NamedNativeQuery(resultSetMapping=...)`. |
| `entities` | One or more `@EntityResult` entries. |
| `columns` | One or more `@ColumnResult` entries. |
| `classes` | One or more `@ConstructorResult` entries to build objects via constructors. |

Multiple kinds can be combined in **one mapping** when each row returns multiple result parts.

### 3.2. `@EntityResult`

```java
@EntityResult(
    entityClass = Customer.class,
    fields = {
        @FieldResult(name = "id", column = "customer_key"),
        @FieldResult(name = "fullName", column = "display_name")
    }
)
```

- `entityClass`: the `@Entity` class to instantiate/manage.
- `fields`: explicit mapping for each attribute returned by SQL.
- `discriminatorColumn`: used in certain **entity inheritance** cases to identify the subclass from a discriminator in the result set.

`EntityResult` **does not turn an arbitrary POJO into an entity**. The target class must still be a valid JPA entity managed by the provider and belonging to the persistence unit.

### 3.3. `@FieldResult`

```java
@FieldResult(
    name = "fullName",
    column = "display_name"
)
```

- `name` is the **persistent attribute name in the entity**, e.g. `fullName`.
- `column` is the **column name or alias present in the SQL result set**, e.g. `display_name`.

Not:

```java
// Wrong if Customer has no attribute named display_name:
@FieldResult(name = "display_name", column = "fullName")
```

In JPQL, we write `c.fullName`. In native SQL, we write `c.full_name AS display_name`. `FieldResult` bridges those two names.

### 3.4. `@ColumnResult`

```java
@ColumnResult(name = "order_count")
```

or:

```java
@ColumnResult(
    name = "order_count",
    type = Long.class
)
```

- `name` is the column/alias in the result set.
- `type` indicates the desired Java type for the scalar result, where conversion is supported by the provider/database.

`ColumnResult` **does not require** the entity to have an `orderCount` attribute. It is ideal for sums, counts, arithmetic expressions, SQL functions, and returned columns that do not need entity management.

### 3.5. How Do the Three Annotations Work Together?

```java
@SqlResultSetMapping(
    name = "CustomerWithOrderCount",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "c_id"),
            @FieldResult(name = "fullName", column = "c_name")
        }
    ),
    columns = @ColumnResult(
        name = "order_count",
        type = Long.class
    )
)
```

Each query row can return one `Customer` and one `Long`. Because there are **multiple result components**, the application receives each row as an `Object[]`.

---

## 4. When Is `@SqlResultSetMapping` Not Needed?

Before adding metadata, check simpler cases first.

### 4.1. Returning One Entity Whose Column Names Match Mapping

Suppose entity:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    protected Customer() {}
}
```

SQL:

```java
List<?> raw = em.createNativeQuery(
    """
    SELECT id, full_name
    FROM customers
    WHERE id = ?
    """,
    Customer.class
)
.setParameter(1, customerId)
.getResultList();
```

For simple entities where SQL returns all mapped columns with names matching what the provider expects, `createNativeQuery(sql, Customer.class)` is more concise.

Conditions to evaluate:

- Are primary key columns and all required columns present to build a valid entity?
- Do SQL names/aliases match the entity mapping?
- Are there version columns, discriminators, embedded fields, or relationship FKs needing extra columns?
- Does the provider/dialect resolve column types properly?

### 4.2. Retrieving a Simple Scalar

```java
Object result = em.createNativeQuery(
    "SELECT COUNT(*) FROM customers"
).getSingleResult();

long count = ((Number) result).longValue();
```

If it is just a quick count, declaring `@ColumnResult` is not strictly necessary.

However, when queries become complex, return multiple scalars, require reusable mappings, or need explicit types, `@SqlResultSetMapping` usually makes code easier to read and maintain.

### 4.3. When Should Explicit Mapping Be Used?

| Scenario | Suggestion |
|---|---|
| `SELECT` has all entity columns using original names. | Consider `createNativeQuery(sql, Entity.class)`. |
| SQL uses aliases differing from mapped column names. | `EntityResult` + `FieldResult`. |
| SQL joins multiple tables both having `id`/`name`. | Use distinct aliases and `FieldResult` to avoid ambiguity. |
| SQL returns entity along with `COUNT`/`SUM`. | `EntityResult` + `ColumnResult`. |
| SQL returns multiple typed scalars only. | One or more `ColumnResult` entries. |
| SQL returns data for a read-only DTO. | `ConstructorResult` or manual result/projection mapping. |
| Entity has `@EmbeddedId` / embedded fields. | `FieldResult` with dotted paths when needed. |
| Do not want managed entities, reporting only. | Prefer scalars/DTOs instead of forcing partial entities. |

---

## 5. Data Model Used Throughout the Lesson

We use two tables:

```text
customers
  id (PK)
  full_name
  tier
  row_version

purchase_orders
  id (PK)
  customer_id (FK -> customers.id)
  total_amount
  status
```

Sample data:

**Customers**

| id | full_name | tier | row_version |
|---:|---|---|---:|
| 1 | An | GOLD | 2 |
| 2 | Bình | STANDARD | 0 |
| 3 | Chi | SILVER | 1 |

**Orders**

| id | customer_id | total_amount | status |
|---:|---:|---:|---|
| 101 | 1 | 300000.00 | PAID |
| 102 | 1 | 90000.00 | DRAFT |
| 103 | 3 | 120000.00 | PAID |

Desired report output:

| Customer | Order Count | Total PAID Amount |
|---|---:|---:|
| An | 2 | 300000.00 |
| Bình | 0 | 0.00 |
| Chi | 1 | 120000.00 |

Bình has no orders yet **must still appear** in the report; therefore SQL uses `LEFT JOIN`.

### 5.1. Reference DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    tier VARCHAR(30) NOT NULL,
    row_version BIGINT NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE INDEX ix_orders_customer_id
ON purchase_orders(customer_id);
```

This is illustrative DDL. `GENERATED BY DEFAULT AS IDENTITY` syntax and numeric details may differ across RDBMSs.

### 5.2. Entity `PurchaseOrder`

```java
package com.example.nativesql;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal totalAmount;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public String getStatus() {
        return status;
    }
}
```

The entity uses `@ManyToOne` to represent the FK. In native SQL, you are still free to write `o.customer_id = c.id` because this is **SQL using real table/column names**, not JPQL relationship navigation.

### 5.3. Entity `Customer` with Result-Set Mappings

The example below illustrates **three independent mappings** on one entity:

- `CustomerEntityAliased`: single entity only.
- `CustomerOrderOverview`: entity + two scalars.
- `CustomerTierCounts`: scalars only.

```java
package com.example.nativesql;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")

@SqlResultSetMapping(
    name = "CustomerEntityAliased",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id",
                         column = "c_id"),
            @FieldResult(name = "fullName",
                         column = "c_name"),
            @FieldResult(name = "tier",
                         column = "c_tier"),
            @FieldResult(name = "version",
                         column = "c_version")
        }
    )
)

@SqlResultSetMapping(
    name = "CustomerOrderOverview",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id",
                         column = "c_id"),
            @FieldResult(name = "fullName",
                         column = "c_name"),
            @FieldResult(name = "tier",
                         column = "c_tier"),
            @FieldResult(name = "version",
                         column = "c_version")
        }
    ),
    columns = {
        @ColumnResult(
            name = "order_count",
            type = Long.class
        ),
        @ColumnResult(
            name = "paid_total",
            type = BigDecimal.class
        )
    }
)

@SqlResultSetMapping(
    name = "CustomerTierCounts",
    columns = {
        @ColumnResult(
            name = "tier_label",
            type = String.class
        ),
        @ColumnResult(
            name = "customer_count",
            type = Long.class
        )
    }
)

@NamedNativeQuery(
    name = "Customer.orderOverview",
    query = """
        SELECT
            c.id AS c_id,
            c.full_name AS c_name,
            c.tier AS c_tier,
            c.row_version AS c_version,
            COUNT(o.id) AS order_count,
            COALESCE(
                SUM(
                    CASE WHEN o.status = 'PAID'
                         THEN o.total_amount
                         ELSE 0
                    END
                ),
                0
            ) AS paid_total
        FROM customers c
        LEFT JOIN purchase_orders o
               ON o.customer_id = c.id
        GROUP BY
            c.id, c.full_name, c.tier, c.row_version
        ORDER BY c.id
        """,
    resultSetMapping = "CustomerOrderOverview"
)

public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "tier", nullable = false, length = 30)
    private String tier;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getTier() {
        return tier;
    }

    public Long getVersion() {
        return version;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
```

The annotations are placed at the **entity class level** so the provider discovers and registers the metadata when initializing the persistence unit. `@SqlResultSetMapping` is a repeatable annotation in modern JPA versions; the `@SqlResultSetMappings` container can also be used if the codebase prefers that style.

These entities are **read-oriented models**, so the examples only need getters and a `protected` no-arg constructor. In a real application, domain methods, validation, and modification permissions must be designed separately.

### 5.4. Why Does the Mapping Include `version`?

`Customer` contains:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

Because the query returns an **entity**, all required data must be supplied so the provider can reconstruct a valid managed entity. For entities with `@Version`, the version column is especially critical for optimistic locking.

Partial entity queries omitting `row_version` can lead to mapping errors, unreliable versions, or behavior not guaranteed by the specification. Never drop a column merely because the UI does not display it.

---

## 6. Example 1: `@EntityResult` with `@FieldResult`

### 6.1. SQL Renaming Columns

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version
FROM customers c
WHERE c.id = ?;
```

SQL returns column labels `c_id`, `c_name`, `c_tier`, `c_version`.

On the entity, the attributes are named:

```text
Customer.id
Customer.fullName
Customer.tier
Customer.version
```

`@FieldResult` creates the lookup mapping:

| Java persistent attribute | SQL alias in result set |
|---|---|
| `id` | `c_id` |
| `fullName` | `c_name` |
| `tier` | `c_tier` |
| `version` | `c_version` |

### 6.2. Mapping Declaration

Excerpt from entity `Customer`:

```java
@SqlResultSetMapping(
    name = "CustomerEntityAliased",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "c_id"),
            @FieldResult(name = "fullName", column = "c_name"),
            @FieldResult(name = "tier", column = "c_tier"),
            @FieldResult(name = "version", column = "c_version")
        }
    )
)
```

Here:

- `entityClass = Customer.class` specifies that the group of result columns builds a `Customer`.
- `FieldResult(name="id",column="c_id")` binds the **primary key** from its alias.
- The remaining fields map to persistent attributes.
- There is no separate `@ColumnResult` because the entire projection is used to build one entity.

### 6.3. Running the Query by Mapping Name

```java
String sql = """
    SELECT
        c.id AS c_id,
        c.full_name AS c_name,
        c.tier AS c_tier,
        c.row_version AS c_version
    FROM customers c
    WHERE c.id = ?
    """;

List<?> rows = em.createNativeQuery(
        sql,
        "CustomerEntityAliased"
    )
    .setParameter(1, customerId)
    .getResultList();

for (Object row : rows) {
    Customer customer = (Customer) row;

    System.out.println(
        customer.getId() + " - " +
        customer.getFullName()
    );
}
```

Because the mapping has **only one entity result** and no scalar/class results, each result element is a `Customer` under that mapping, **without casting to `Object[]`**.

### 6.4. Why Use Clear Aliases?

An SQL join can contain multiple columns with the same name:

```sql
SELECT c.id, o.id
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

The result set has **two `id` labels**. The provider/JDBC driver may handle duplicate column names unexpectedly.

Assign distinct aliases:

```sql
SELECT
    c.id AS c_id,
    o.id AS o_id
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

Then declare `FieldResult` pointing to each corresponding alias.

**Rule:** with native SQL joins and explicit entity mappings, alias names must be **meaningful and unique** across the entire selected projection.

## 7. `@FieldResult` Maps by Java Name, Not Original Column Name

Suppose:

```java
@Column(name = "full_name")
private String fullName;
```

And SQL:

```sql
SELECT c.full_name AS display_name
FROM customers c;
```

Correct mapping:

```java
@FieldResult(name = "fullName", column = "display_name")
```

Not:

```java
@FieldResult(name = "full_name", column = "display_name")
```

because `FieldResult`'s `name` references the **Java persistent attribute**.

### 7.1. Field Access and Property Access

JPA supports two access styles:

- **Field access**: mapping annotations placed on fields.
- **Property access**: annotations placed on getters.

When using property access:

```java
@Id
public Long getId() {
    return id;
}
```

`FieldResult.name` still references the **persistent property name** `id`, not the method name `getId` and not the SQL column name.

Wrongly setting:

```java
@FieldResult(name = "getId", column = "c_id")
```

cannot substitute for `name = "id"`.

### 7.2. Do Not Map Transient Fields with `FieldResult`

Suppose the entity has:

```java
@Transient
private long orderCount;
```

Because `orderCount` is not a persistent attribute, do not try attaching:

```java
@FieldResult(
    name = "orderCount",
    column = "order_count"
)
```

inside `EntityResult` as though it were a normal entity column. Instead, use **`ColumnResult`** to receive a scalar value, or use `ConstructorResult` to build a DTO with `orderCount`.

---

## 8. Example 2: `@ColumnResult` for Scalar-Only Results

Requirement:

> Count how many customers belong to each tier (`tier`).

SQL:

```sql
SELECT
    c.tier AS tier_label,
    COUNT(*) AS customer_count
FROM customers c
GROUP BY c.tier
ORDER BY c.tier;
```

There is no need to load `Customer` entities, since each row is a **summary group**, not an individual customer.

### 8.1. Two-Scalar Mapping

```java
@SqlResultSetMapping(
    name = "CustomerTierCounts",
    columns = {
        @ColumnResult(
            name = "tier_label",
            type = String.class
        ),
        @ColumnResult(
            name = "customer_count",
            type = Long.class
        )
    }
)
```

### 8.2. Querying and Reading Results

```java
String sql = """
    SELECT
        c.tier AS tier_label,
        COUNT(*) AS customer_count
    FROM customers c
    GROUP BY c.tier
    ORDER BY c.tier
    """;

List<?> rows = em.createNativeQuery(
        sql,
        "CustomerTierCounts"
    ).getResultList();

for (Object row : rows) {
    Object[] values = (Object[]) row;

    String tier = (String) values[0];
    Long customerCount = (Long) values[1];

    System.out.println(tier + ": " + customerCount);
}
```

With the sample data, there are three groups: GOLD, SILVER, STANDARD; each has one customer.

Key points:

- `@ColumnResult` interprets **one scalar**.
- When a mapping has **two scalar results**, each row has two elements: `Object[]`.
- Value order follows the **declaration order of `columns` in the mapping**, rather than guessing from initial SELECT column positions.
- Every alias must exist in the SQL result set.

### 8.3. Single `ColumnResult`

Mapping:

```java
@SqlResultSetMapping(
    name = "SingleCount",
    columns = @ColumnResult(
        name = "total_rows",
        type = Long.class
    )
)
```

SQL:

```sql
SELECT COUNT(*) AS total_rows FROM customers;
```

A row containing a single scalar result can be returned directly as a `Long`, without wrapping in `Object[]`:

```java
Object result = em.createNativeQuery(
        "SELECT COUNT(*) AS total_rows FROM customers",
        "SingleCount"
    ).getSingleResult();

Long count = (Long) result;
```

In projects targeting multiple drivers/providers, testing `type = Long.class` in practice is important; omitting `type` allows `COUNT(*)` to be returned as `BigInteger`, `Long`, or another `Number` type by the driver/provider.

### 8.4. Why Is `type` Helpful?

Without an explicit type:

```java
@ColumnResult(name = "order_count")
```

the scalar result follows the provider's default JDBC type mapping rules.

Declaring:

```java
@ColumnResult(
    name = "order_count",
    type = Long.class
)
```

states expectations clearly and asks the provider for compatible conversion. However, `type` cannot fix an unconvertible SQL expression or a value exceeding the Java type's range.

**Example:** `SUM(total_amount)` should use a suitable decimal type like `BigDecimal` in monetary reports, rather than arbitrarily casting to `Double` and accepting precision loss.

---

## 9. Example 3: Combining `EntityResult` + `ColumnResult`

This is a very common native SQL scenario.

Requirement:

> Return the **Customer entity** to continue using it in the persistence context, along with the customer's **order count and total paid amount**.

SQL declared in `@NamedNativeQuery`:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version,
    COUNT(o.id) AS order_count,
    COALESCE(
        SUM(
            CASE WHEN o.status = 'PAID'
                 THEN o.total_amount
                 ELSE 0
            END
        ),
        0
    ) AS paid_total
FROM customers c
LEFT JOIN purchase_orders o
       ON o.customer_id = c.id
GROUP BY c.id, c.full_name, c.tier, c.row_version
ORDER BY c.id;
```

### 9.1. Why Use `LEFT JOIN`?

Using `INNER JOIN` would drop customer Bình (who has no orders) before `GROUP BY`.

With `LEFT JOIN`:

- Customers with multiple orders → SQL join creates multiple rows, then `GROUP BY` aggregates them.
- Customers with no orders → still produce one row with `o.id = NULL`.
- `COUNT(o.id)` counts real orders, not null-extended rows.
- `SUM(CASE...)` totals amounts only for PAID orders.
- `COALESCE(...,0)` returns 0 when the sum expression yields no values.

**Note:** `COUNT(*)` on a LEFT JOIN would give Bình **1** because the joined row still exists. Use `COUNT(o.id)` to count **child rows**.

### 9.2. Combined Mapping

```java
@SqlResultSetMapping(
    name = "CustomerOrderOverview",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "c_id"),
            @FieldResult(name = "fullName", column = "c_name"),
            @FieldResult(name = "tier", column = "c_tier"),
            @FieldResult(name = "version", column = "c_version")
        }
    ),
    columns = {
        @ColumnResult(
            name = "order_count",
            type = Long.class
        ),
        @ColumnResult(
            name = "paid_total",
            type = BigDecimal.class
        )
    }
)
```

Result element order:

```text
row[0] -> Customer
row[1] -> Long orderCount
row[2] -> BigDecimal paidTotal
```

### 9.3. Executing with `createNamedQuery`

Because `Customer` already declares:

```java
@NamedNativeQuery(
    name = "Customer.orderOverview",
    query = "...",
    resultSetMapping = "CustomerOrderOverview"
)
```

we can call:

```java
List<?> rows = em.createNamedQuery(
    "Customer.orderOverview"
).getResultList();

for (Object item : rows) {
    Object[] row = (Object[]) item;

    Customer customer = (Customer) row[0];
    Long orderCount = (Long) row[1];
    BigDecimal paidTotal = (BigDecimal) row[2];

    System.out.printf(
        "%s: %d orders, paid total=%s%n",
        customer.getFullName(),
        orderCount,
        paidTotal.toPlainString()
    );
}
```

At the Java result level, `Customer` is an entity, while the two summary values are not managed state fields on the entity. They belong strictly to the **query projection**.

### 9.4. Running Dynamic SQL by Mapping Name

`@NamedNativeQuery` is not mandatory. You can reuse the same mapping above with SQL supplied at runtime:

```java
String sql = """
    SELECT
        c.id AS c_id,
        c.full_name AS c_name,
        c.tier AS c_tier,
        c.row_version AS c_version,
        COUNT(o.id) AS order_count,
        COALESCE(SUM(CASE WHEN o.status = 'PAID'
                          THEN o.total_amount ELSE 0 END), 0)
            AS paid_total
    FROM customers c
    LEFT JOIN purchase_orders o
           ON o.customer_id = c.id
    WHERE c.tier = ?
    GROUP BY c.id, c.full_name, c.tier, c.row_version
    ORDER BY c.id
    """;

List<?> rows = em.createNativeQuery(
        sql,
        "CustomerOrderOverview"
    )
    .setParameter(1, "GOLD")
    .getResultList();
```

The `WHERE` clause changed, yet as long as SQL returns the exact mapped aliases and types, `CustomerOrderOverview` can be reused.

**Portability note:** native SQL is not shielded by the JPQL parser from dialect differences. For positional parameters, `?` with `setParameter(1, value)` is the basic portable JPA approach. Native named parameters like `:tier` are supported by many providers but should not be taken as a universal guarantee across all providers.

---

## 10. How Do Entity Results Differ from Scalar Results?

### 10.1. Entity Results Belong to the JPA Persistence Context

If a native query builds `Customer` via `EntityResult`, the resulting object has **persistent identity** by primary key and is managed by the provider within the persistence context.

In an appropriate transaction:

```java
Customer customer = (Customer) em.createNativeQuery(
        """
        SELECT
            c.id AS c_id,
            c.full_name AS c_name,
            c.tier AS c_tier,
            c.row_version AS c_version
        FROM customers c
        WHERE c.id = ?
        """,
        "CustomerEntityAliased"
    )
    .setParameter(1, customerId)
    .getSingleResult();

// customer is an entity result.
System.out.println(em.contains(customer));
```

When the entity result is managed by `em`, `em.contains(customer)` reflects that the object belongs to the persistence context.

When a managed entity is modified via domain methods inside a transaction, the provider can use dirty checking to persist changes on flush/commit.

### 10.2. ColumnResult Does Not Create Managed Entities

```java
@ColumnResult(name = "order_count", type = Long.class)
```

only produces `Long`. This value has no JPA identity, receives no dirty checking, and does not automatically “attach” to a `@Transient` field on `Customer`.

Do not write code assuming:

```java
// Does not happen automatically just because SELECT has order_count:
customer.getOrderCount();
```

unless you explicitly design a computation method or a separate DTO.

### 10.3. Entities with the Same Primary Key in One Persistence Context

A persistence context maintains an **identity map**: the same entity type and primary key are normally represented by the same managed instance in that context.

Suppose:

```java
Customer first = em.find(Customer.class, customerId);

Customer second = (Customer) em.createNativeQuery(
    """
    SELECT c.id AS c_id,
           c.full_name AS c_name,
           c.tier AS c_tier,
           c.row_version AS c_version
    FROM customers c
    WHERE c.id = ?
    """,
    "CustomerEntityAliased"
)
.setParameter(1, customerId)
.getSingleResult();
```

When both are managed by the same context, they share the same persistent identity. Never treat a native query as “guaranteed to create a brand-new independent Java object” to bypass identity-map behavior.

### 10.4. Native Queries Do Not Automatically Refresh Already-Managed Entities

Suppose the context already loaded `Customer#1` and holds state:

```text
fullName = "An"
version = 2
```

Another transaction changes the name and commits. Calling the native entity query again in the same context must not be used as a guaranteed way to obtain **the latest snapshot** of entity fields.

The provider must preserve managed entity identity; cache/persistence-context state can affect the entity values the application observes. If fresh data is needed, consider:

- A new transaction/context.
- `em.refresh(managedEntity)` if overwriting pending local changes is acceptable.
- `@Version` and optimistic locking when updating.
- Isolation levels matching business requirements.

**`EntityResult` is a mapping tool, not an automatic mechanism to resolve stale data.**

### 10.5. Entity Results Are Not Read-Only DTOs

When SQL only serves a report and the application does not want:

- Managed entities.
- Dirty checking.
- Identity map effects.
- Lazy relationships.
- Risk of accidentally mutating persistent state.

then use `ColumnResult`, `ConstructorResult`, or a separate DTO mapping. Do not drag entities into every report merely because `EntityResult` is available.

---

## 11. Critically Important: EntityResult Requires Complete Mapping Information

A common mistake:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name
FROM customers c;
```

trying to build `Customer`, while the entity also has `tier` and `@Version version`.

### 11.1. Why Are Partial Entities Dangerous?

A JPA entity is not a DTO that can arbitrarily populate only a couple of fields. The provider needs complete data to build consistent entity state.

Under JPA result-set mapping rules, results are **undefined** when SQL does not return all data required by the entity mapping. Missing the primary key is especially severe; missing version, discriminator, or required persistent fields can also trigger errors or non-portable behavior.

**Never interpret it as:** “FieldResult only maps two fields; the remaining fields can just default to null.”

### 11.2. Which Columns Must Be Included?

Depending on entity mapping, at minimum check:

- `@Id` primary key column(s) or the entire composite key.
- Basic persistent fields of the entity.
- `@Version` column if the entity uses optimistic locking.
- Discriminator column if inheritance needs subclass resolution.
- Embedded/secondary table columns belonging to the mapping.
- Association foreign keys needed by the provider to build entity state.
- Any other columns required by the mapping/provider.

The exact list depends on the entity; **there is no universal trick where “selecting just id makes JPA lazy-fetch the rest”** for native entity results.

### 11.3. Only Need a Few Fields? Use a DTO

If the dashboard only needs:

```text
customer ID
customer name
number of orders
```

then the query:

```sql
SELECT c.id AS customer_id,
       c.full_name AS customer_name,
       COUNT(o.id) AS order_count
...
```

should be mapped via scalars/DTO, **not forced into building a Customer entity missing tier and version**.

### 11.4. Is `SELECT c.*` Always Sufficient?

```sql
SELECT c.*
FROM customers c;
```

can work for a simple entity when mapped columns match. However:

- Joining other tables with overlapping column names makes aliases ambiguous.
- Entities with secondary tables or complex inheritance require extra columns.
- Schema migrations or alias conventions can break the query.
- `SELECT c.*` does not define how to map an extra scalar `COUNT` alongside it.

Thus, once queries grow complex, **listing columns explicitly with clear aliases** is a much easier habit to review.

---

## 12. Mapping SQL Aliases: Standardize Naming from the Start

A convention for native SQL joins:

| Entity / Value | Suggested Alias |
|---|---|
| Customer ID | `c_id` |
| Customer fullName | `c_name` |
| Customer tier | `c_tier` |
| Customer version | `c_version` |
| Order ID | `o_id` |
| Order total | `o_total` |
| Count of orders | `order_count` |
| Sum of paid orders | `paid_total` |

In SQL:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    o.id AS o_id,
    o.total_amount AS o_total
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

In the mapping:

```java
@FieldResult(name = "id", column = "c_id")
@FieldResult(name = "fullName", column = "c_name")
```

Clear aliases help:

- Avoid `id` collisions across two tables.
- Separate physical SQL column names from Java persistent properties.
- Reduce confusion when adding columns.
- Read `column not found` errors easily.
- Reuse mappings across multiple SQL queries sharing the same output contract.

### 12.1. Quoting and Case Sensitivity

Some databases/JDBC drivers normalize column labels to uppercase/lowercase or handle quoted identifiers differently.

For example:

```sql
SELECT c.id AS "cId" FROM customers c;
```

and:

```sql
SELECT c.id AS cId FROM customers c;
```

can produce different metadata column labels depending on the database.

To minimize bugs:

- Pick simple aliases like `c_id`, `order_count`.
- Avoid SQL reserved keywords as aliases.
- Avoid case-sensitive quoted aliases unless genuinely needed.
- Test queries on the target database.
- Keep exact SQL labels aligned with `@FieldResult(column=...)` and `@ColumnResult(name=...)`.

`@FieldResult.name` does not depend on SQL casing because it is a Java property; `column` must match the result set label seen by the provider.

---

## 13. `@EmbeddedId` and Dotted Paths in `FieldResult`

An advanced but very important case is an **entity with a composite key**.

Suppose an invoice line table:

```text
invoice_lines
  invoice_id       (PK part 1)
  line_number      (PK part 2)
  sku
  quantity
```

The primary key is the pair:

```text
(invoice_id, line_number)
```

### 13.1. Embedded Key `InvoiceLineId`

```java
package com.example.nativesql;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class InvoiceLineId implements Serializable {

    @Column(name = "invoice_id")
    private Long invoiceId;

    @Column(name = "line_number")
    private Integer lineNumber;

    protected InvoiceLineId() {}

    public InvoiceLineId(Long invoiceId, Integer lineNumber) {
        this.invoiceId = Objects.requireNonNull(invoiceId);
        this.lineNumber = Objects.requireNonNull(lineNumber);
    }

    public Long getInvoiceId() {
        return invoiceId;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof InvoiceLineId that)) return false;

        return Objects.equals(invoiceId, that.invoiceId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(invoiceId, lineNumber);
    }
}
```

`equals`/`hashCode` let the ID class express stable identity. An embeddable key must comply with JPA rules on constructors/access/serialization and should not be mutated arbitrarily once used as an identity.

### 13.2. Entity `InvoiceLine`

```java
package com.example.nativesql;

import jakarta.persistence.*;

@Entity
@Table(name = "invoice_lines")

@SqlResultSetMapping(
    name = "InvoiceLineNativeMapping",
    entities = @EntityResult(
        entityClass = InvoiceLine.class,
        fields = {
            @FieldResult(
                name = "id.invoiceId",
                column = "invoice_key_alias"
            ),
            @FieldResult(
                name = "id.lineNumber",
                column = "line_no_alias"
            ),
            @FieldResult(
                name = "sku",
                column = "sku_alias"
            ),
            @FieldResult(
                name = "quantity",
                column = "quantity_alias"
            )
        }
    )
)

public class InvoiceLine {

    @EmbeddedId
    private InvoiceLineId id;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    protected InvoiceLine() {}

    public InvoiceLineId getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public Integer getQuantity() {
        return quantity;
    }
}
```

The paths:

```java
name = "id.invoiceId"
name = "id.lineNumber"
```

are not SQL column names. They describe **properties inside the embeddable ID**.

### 13.3. SQL and Results

```sql
SELECT
    il.invoice_id AS invoice_key_alias,
    il.line_number AS line_no_alias,
    il.sku AS sku_alias,
    il.quantity AS quantity_alias
FROM invoice_lines il
WHERE il.invoice_id = ?;
```

Java:

```java
List<?> raw = em.createNativeQuery(
        """
        SELECT
            il.invoice_id AS invoice_key_alias,
            il.line_number AS line_no_alias,
            il.sku AS sku_alias,
            il.quantity AS quantity_alias
        FROM invoice_lines il
        WHERE il.invoice_id = ?
        """,
        "InvoiceLineNativeMapping"
    )
    .setParameter(1, invoiceId)
    .getResultList();

for (Object item : raw) {
    InvoiceLine line = (InvoiceLine) item;
    InvoiceLineId id = line.getId();

    System.out.println(
        id.getInvoiceId() + "-" +
        id.getLineNumber() + ": " +
        line.getSku()
    );
}
```

### 13.4. Never Omit Part of a Composite Key

Wrong:

```sql
SELECT
    il.invoice_id AS invoice_key_alias,
    il.sku AS sku_alias
FROM invoice_lines il;
```

Because the key is **`(invoice_id, line_number)`**, omitting `line_number` leaves the provider unable to distinguish two lines in the same invoice.

This cannot be patched by setting `lineNumber = null`: an entity with an incomplete composite key is invalid for portable native entity results.

---

## 14. Standard `@Embedded` and Dotted Paths in `FieldResult`

Dotted `FieldResult` paths are also helpful when referencing properties inside an **embeddable**.

Suppose `Customer` has an address:

```java
@Embeddable
public class Address {

    @Column(name = "city")
    private String city;

    @Column(name = "postal_code")
    private String postalCode;

    protected Address() {}
}

@Embedded
private Address shippingAddress;
```

Native SQL with aliases:

```sql
SELECT
    c.city AS ship_city,
    c.postal_code AS ship_zip
FROM customers c;
```

In a complete mapping for the entity, embedded attribute paths can be used:

```java
@FieldResult(
    name = "shippingAddress.city",
    column = "ship_city"
),
@FieldResult(
    name = "shippingAddress.postalCode",
    column = "ship_zip"
)
```

This is an **extension of the example**; when actually adding `Address` to `Customer`, the query must also return **all required entity fields** (id, fullName, tier, version, and relevant embedded attributes), not just the two address columns.

### 14.1. Distinguishing Embedded Fields from Relationships

`shippingAddress.city` is a field path inside an **embeddable value object** owned by the entity.

With `@ManyToOne` or `@OneToOne`, relationships are governed by FK metadata and have distinct rules when returning entities; never arbitrarily treat `relationship.someField` like an embedded property assuming two `FieldResult` entries will assemble an entire object graph properly.

If native SQL returns multiple related entities:

- Return full primary keys of each entity.
- Declare `EntityResult` for each entity to retrieve.
- Return all FKs/related columns required by the mappings.
- Test lazy/eager associations and identity map behavior on the real provider.

---

## 15. Mapping Multiple Entities in One Result Set

Beyond entity + scalar, `@SqlResultSetMapping` can declare **multiple `@EntityResult` entries**.

Example SQL join retrieving customer and order:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version,

    o.id AS o_id,
    o.customer_id AS o_customer_id,
    o.total_amount AS o_total,
    o.status AS o_status
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

A conceptual two-entity mapping:

```java
@SqlResultSetMapping(
    name = "CustomerAndOrder",
    entities = {
        @EntityResult(
            entityClass = Customer.class,
            fields = {
                @FieldResult(name = "id", column = "c_id"),
                @FieldResult(name = "fullName", column = "c_name"),
                @FieldResult(name = "tier", column = "c_tier"),
                @FieldResult(name = "version", column = "c_version")
            }
        ),
        @EntityResult(
            entityClass = PurchaseOrder.class,
            fields = {
                @FieldResult(name = "id", column = "o_id"),
                @FieldResult(name = "totalAmount", column = "o_total"),
                @FieldResult(name = "status", column = "o_status"),
                @FieldResult(name = "customer", column = "o_customer_id")
            }
        )
    }
)
```

The mapping above must be **placed on an entity class or appropriate metadata** so the persistence unit registers it. For a single-column `@ManyToOne` FK like `PurchaseOrder.customer`, `@FieldResult` can specify the join column alias. If a relationship uses **multiple FK columns or derived identity**, follow the path/mapping rules for that relationship type; do not assume a single FK alias always suffices.

When the query succeeds, each row can be:

```text
Object[] {
    Customer,
    PurchaseOrder
}
```

Example:

```java
List<?> rows = em.createNativeQuery(
    sql,
    "CustomerAndOrder"
).getResultList();

for (Object rawRow : rows) {
    Object[] row = (Object[]) rawRow;
    Customer customer = (Customer) row[0];
    PurchaseOrder order = (PurchaseOrder) row[1];

    System.out.println(
        customer.getFullName() + " / " +
        order.getId()
    );
}
```

### 15.1. To-Many Joins Do Not Create Multiple Independent Customer Objects

If customer An has two orders, SQL returns:

```text
(An, Order#101)
(An, Order#102)
```

The list has **two rows**, yet `Customer#1` inside the same persistence context has a single persistent identity. Do not confuse:

- **SQL result set row count**.
- **Number of provider-managed Java objects**.
- **Number of elements in the `customer.orders` collection**.

### 15.2. Two EntityResults Do Not Automatically Populate Collections

Returning both `Customer` and `PurchaseOrder` **does not mean** `customer.getOrders()` has been fully populated by the provider from the SQL rows like a collection-mapped fetch join.

The provider manages entity references and relationships per metadata, yet do not rely on a simple result-set mapping to automatically reconstruct collections.

To load an entire graph, evaluate:

- JPQL `JOIN FETCH` or entity graphs if expressible.
- Provider-specific native SQL result transformers/fetch mappings when truly needed.
- Two queries: fetch parents, then fetch children by IDs.
- DTO projection if only reporting is needed.

### 15.3. Scope and Portability of FK Mapping

The `@FieldResult(name="customer", column="o_customer_id")` pattern illustrates a single FK. If `PurchaseOrder` switches to `@EmbeddedId`/`@MapsId` or an association with a composite foreign key, mapping becomes more complex. For multi-key, multi-table, or inheritance cases, check the specification and test your provider rather than applying the single-FK example mechanically.

**Important:** an application is not required to create a multi-entity mapping merely because SQL uses `JOIN`. A query wanting only Customer + order count as in section 9 is much simpler with **one EntityResult and one ColumnResult**.

---

## 16. `@NamedNativeQuery` and `resultSetMapping`

`@NamedNativeQuery` declares a named native SQL query, which can reference a result-set mapping.

```java
@NamedNativeQuery(
    name = "Customer.orderOverview",
    query = """
        SELECT ...
        FROM customers c
        LEFT JOIN purchase_orders o
               ON o.customer_id = c.id
        ...
        """,
    resultSetMapping = "CustomerOrderOverview"
)
```

At the call site:

```java
List<?> rows = em.createNamedQuery(
    "Customer.orderOverview"
).getResultList();
```

Distinguish the two names:

- `Customer.orderOverview` is the **query name**.
- `CustomerOrderOverview` is the **result-set mapping name**.

One mapping can be reused by multiple SQL queries as long as they return the required set of aliases and types.

### 16.1. `@NamedNativeQuery` Does Not Force “Returning Entities”

A named native query can return:

- Entities.
- Scalar columns.
- DTOs from constructor results.
- A combination of entity + scalar + DTO, depending on the mapping.

The SQL content and `resultSetMapping` determine the output contract.

### 16.2. Where Does Mapping Configuration Live?

`@SqlResultSetMapping` is typically placed on an entity class or inside persistence-unit-managed ORM XML metadata.

It is **not an annotation placed on an arbitrary DTO** hoping JPA scans every class on the classpath. The provider must know about the metadata of the class declaring the mapping.

A clean layout:

```text
src/main/java/
  com/example/nativesql/
    Customer.java        <- @Entity + @SqlResultSetMapping(s)
    PurchaseOrder.java   <- @Entity
    CustomerReportDto.java
    CustomerRepository.java
```

Mapping names should be unique within the persistence unit. Do not declare duplicate names across different entities expecting the provider to pick the “nearest mapping”.

### 16.3. Must `@NamedNativeQuery` Be Used for Every SQL Query?

No. A query with dynamic SQL or varying filters can use:

```java
em.createNativeQuery(sql, "CustomerOrderOverview");
```

Static mapping does not mandate static SQL.

Conversely, when a query is reused in many places with fixed structure, a named native query keeps the SQL and mapping contract close together for review.

---

## 17. `ColumnResult` with `COUNT`: Easily Mistaken Java Types

One of the most common runtime errors:

```java
Long count = (Long) em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_orders"
).getSingleResult();
```

Unmapped native queries may return `BigInteger` or another `Number` type depending on provider/driver. Casting directly to `Long` can throw:

```text
ClassCastException:
java.math.BigInteger cannot be cast to java.lang.Long
```

### 17.1. Two Ways to Handle It

**Approach A — Regular scalar:**

```java
Number number = (Number) em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_orders"
).getSingleResult();

long count = number.longValue();
```

This accommodates compatible `Number` types, though it **does not guard against overflow** if the value exceeds `long` range.

**Approach B — `ColumnResult(type=Long.class)`:**

```java
@ColumnResult(
    name = "order_count",
    type = Long.class
)
```

with SQL providing the alias `AS order_count`.

### 17.2. `SUM` on DECIMAL

For monetary amounts:

```sql
SELECT SUM(total_amount) AS total_revenue
FROM purchase_orders;
```

design projections/DTOs expecting `BigDecimal` to preserve decimal precision:

```java
@ColumnResult(
    name = "total_revenue",
    type = BigDecimal.class
)
```

Do not convert `BigDecimal` to `Double` just to “make casting easier”; binary floating-point loses exact decimal precision.

### 17.3. `COUNT` and `SUM` Differ on Null

`COUNT` returns a quantity; with zero rows, `COUNT(*)` still returns **0**.

`SUM(expression)` can return **null** when there are no values to sum. To report 0, consider:

```sql
COALESCE(SUM(o.total_amount), 0) AS total_revenue
```

However, check DB/type coercion because literal `0` is an integer while the sum may be DECIMAL. Depending on requirements, handling `null` in the DTO avoids dialect differences.

### 17.4. `ColumnResult(type=...)` Does Not Replace Java Validation

If a DB value cannot be converted to the requested type:

```java
@ColumnResult(name = "text_amount", type = Long.class)
```

while SQL returns `'N/A'`, the provider can throw a conversion error. The annotation declares a **type expectation**; it does not clean dirty data or synthesize valid values.

---

## 18. `@ConstructorResult`: When Is It Better Than Entity + Scalar?

This lesson focuses on `EntityResult`, `FieldResult`, and `ColumnResult`, yet it is important to recognize `@ConstructorResult` because it is often the right choice for **read-only reports**.

Suppose a screen only needs:

```text
Customer name
Order count
```

No managed entity, version, or collections needed.

### 18.1. DTO

```java
package com.example.nativesql;

public record CustomerCountDto(
    String customerName,
    Long orderCount
) {}
```

### 18.2. Constructor Mapping

Declared on a suitable managed entity class, such as `Customer`:

```java
@SqlResultSetMapping(
    name = "CustomerCountDtoMapping",
    classes = @ConstructorResult(
        targetClass = CustomerCountDto.class,
        columns = {
            @ColumnResult(
                name = "customer_name",
                type = String.class
            ),
            @ColumnResult(
                name = "order_count",
                type = Long.class
            )
        }
    )
)
```

### 18.3. SQL

```sql
SELECT
    c.full_name AS customer_name,
    COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN purchase_orders o
       ON o.customer_id = c.id
GROUP BY c.id, c.full_name
ORDER BY c.id;
```

### 18.4. Retrieving DTOs

```java
List<?> rows = em.createNativeQuery(
    sql,
    "CustomerCountDtoMapping"
).getResultList();

for (Object row : rows) {
    CustomerCountDto dto = (CustomerCountDto) row;

    System.out.println(
        dto.customerName() + ": " + dto.orderCount()
    );
}
```

When `classes` declares only one `ConstructorResult`, each row is an instance of the DTO built via its constructor.

**Comparison:**

| Criterion | `EntityResult` | `ConstructorResult` |
|---|---|---|
| Target class | JPA entity. | Java class with a matching constructor, usually a DTO. |
| Primary key required? | Yes, full entity identity needed. | No, unless required by business constructor. |
| Managed lifecycle? | Yes, per entity result semantics. | Plain DTOs are not managed by JPA. |
| Dirty checking? | Yes on managed entities in a valid transaction. | Does not apply to DTOs. |
| Suitable for read-only reports? | Possible, but sometimes heavy/unneeded. | Usually an ideal fit. |
| Need entity + scalar side by side? | `EntityResult` + `ColumnResult`. | Can design an alternative DTO or combine complex mappings. |

**Note:** if `ConstructorResult`'s `targetClass` is an actual entity class, result state follows special rules depending on primary keys and should not be treated simply like a DTO. For read-only reports, using a separate DTO class is clearest.

### 18.5. DTO Constructor Must Match Order and Types

In:

```java
columns = {
    @ColumnResult(name = "customer_name", type = String.class),
    @ColumnResult(name = "order_count", type = Long.class)
}
```

the constructor must accept:

```java
CustomerCountDto(String customerName, Long orderCount)
```

You cannot swap the two parameters expecting JPA to match by record component name. `ConstructorResult` resolves constructors by `columns` order and types.

---

## 19. Combining `EntityResult`, `ColumnResult`, and `ConstructorResult`

`@SqlResultSetMapping` allows declaring multiple components in a single result set. Visualize:

```java
@SqlResultSetMapping(
    name = "MixedReport",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "c_id"),
            @FieldResult(name = "fullName", column = "c_name"),
            @FieldResult(name = "tier", column = "c_tier"),
            @FieldResult(name = "version", column = "c_version")
        }
    ),
    columns = @ColumnResult(
        name = "order_count",
        type = Long.class
    )
)
```

Result:

```text
Object[] row:
  [0] Customer
  [1] Long
```

If a mapping also includes constructor results, result order is specified by **result group**: entity results, constructor results, then scalar column results, preserving declaration order within each group. Never assume `SELECT` column order automatically matches `Object[]` order when a mapping mixes multiple groups.

For new code, avoid overly long `Object[]` arrays mixing many kinds unnecessarily. If an API output is a clear view/report, a single DTO from `ConstructorResult` is easier to maintain.

### 19.1. Do Not Map One Alias Arbitrarily to Confusing Multiple Meanings

For example:

```java
@FieldResult(name = "id", column = "id"),
@ColumnResult(name = "id")
```

is not conceptually invalid if SQL genuinely needs both the entity ID and a scalar ID, yet it misleads readers into thinking they are independent values. Use explicit aliases or avoid redundant scalars duplicating entity fields.

### 19.2. Mapping Order and SQL Order Can Differ

Suppose SQL:

```sql
SELECT
    COUNT(o.id) AS order_count,
    c.full_name AS c_name,
    c.id AS c_id,
    c.tier AS c_tier,
    c.row_version AS c_version
...
```

The mapping can still use aliases to locate columns by name. The Java result for `CustomerOrderOverview` still obeys the contract:

```text
[ Customer, orderCount, paidTotal ]
```

as long as SQL provides every alias and type requested by the mapping. If `paid_total` is missing, fix the SQL or mapping; never expect JPA to fill a default.

---

## 20. Parameterized Native SQL: SQL Syntax and Query Portability

`createNativeQuery` accepts raw SQL directly, for instance:

```java
Query query = em.createNativeQuery(
    """
    SELECT
        c.id AS c_id,
        c.full_name AS c_name,
        c.tier AS c_tier,
        c.row_version AS c_version
    FROM customers c
    WHERE c.tier = ?
      AND c.id >= ?
    """,
    "CustomerEntityAliased"
);

query.setParameter(1, "GOLD");
query.setParameter(2, 100L);
```

Notes:

- Native SQL uses **SQL table/column names**, not `Customer.fullName`.
- `?` and `setParameter(1,...)` demonstrate **positional parameter binding**.
- Avoid concatenating user input directly into SQL.
- Never try parameterizing table names, column names, or function names using query value parameters; query structure must be code-controlled.
- Provider support for native named parameters may vary; if JPA portability is required, do not rely on unverified extension syntax.
- Native query result mappings do not automatically convert PostgreSQL-specific SQL into valid Oracle/MySQL SQL.

### 20.1. SQL Injection Remains a Risk

Do not write:

```java
String sql = "SELECT * FROM customers WHERE tier = '"
        + userTier + "'";
```

Even with a valid `@EntityResult` mapping, the query is still vulnerable to injection due to how SQL was constructed.

Use:

```java
String sql = """
    SELECT c.id AS c_id,
           c.full_name AS c_name,
           c.tier AS c_tier,
           c.row_version AS c_version
    FROM customers c
    WHERE c.tier = ?
    """;

em.createNativeQuery(sql, "CustomerEntityAliased")
  .setParameter(1, userTier);
```

Result mapping handles **result conversion**; parameter binding handles **query safety**. Neither replaces the other.

---

## 21. `discriminatorColumn` in `@EntityResult` for Inheritance

JPA supports entity inheritance, e.g.:

```text
PaymentRecord
   |
   +-- CardPaymentRecord
   |
   +-- BankTransferRecord
```

With `InheritanceType.SINGLE_TABLE`, multiple subclasses share one table, using a discriminator column to identify the entity type.

Base entity example:

```java
@Entity
@Table(name = "payment_records")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_kind")
public abstract class PaymentRecord {

    @Id
    private Long id;

    @Column(name = "amount")
    private BigDecimal amount;

    protected PaymentRecord() {}
}
```

If native SQL uses:

```sql
SELECT
    p.id AS payment_id,
    p.amount AS payment_amount,
    p.payment_kind AS payment_type,
    ...
FROM payment_records p;
```

the mapping can declare:

```java
@EntityResult(
    entityClass = PaymentRecord.class,
    discriminatorColumn = "payment_type",
    fields = {
        @FieldResult(name = "id", column = "payment_id"),
        @FieldResult(name = "amount", column = "payment_amount")
    }
)
```

`discriminatorColumn` is the **result set alias** used to identify the subtype, not the Java property name `paymentKind`.

This snippet only illustrates the concept. A complete inheritance mapping must also handle **specific subclass columns**, the right hierarchy, and the database inheritance strategy. You cannot simply SELECT two base fields and expect the provider to populate all properties of `CardPaymentRecord`.

**Common pitfall:** an inherited entity has a discriminator, yet native SQL omits the discriminator/child columns, leaving the provider unable to pick the class or fully hydrate state.

---

## 22. `EntityResult` Is Not an Automatic Fix for Schema-Mapping Mismatches

A frequent question:

> The database has column `customer_id`, while the entity has `Customer.id`; can `@FieldResult` simply replace `@Column`?

No. The two metadata types serve different purposes.

```java
@Id
@Column(name = "id")
private Long id;
```

is the regular **entity ↔ database schema** mapping.

In result-set mapping:

```java
@FieldResult(name = "id", column = "c_id")
```

only states that **alias `c_id` of a specific SQL result set** holds the value for property `id`.

If SQL is:

```sql
SELECT c.id AS c_id FROM customers c;
```

then `c_id` is merely a label on the selected column. It does not rename the real database column to `c_id`.

### 22.1. Use the Right Tool for Each Problem

| Problem | Tool |
|---|---|
| Database column has a different name from Java property. | `@Column(name=...)` or `@JoinColumn(name=...)`. |
| Native SQL SELECT uses aliases different from mapped column names. | `@FieldResult`. |
| Query returns a computed value that is not a persistent property. | `@ColumnResult`. |
| Want to build a read-only DTO from multiple columns. | `@ConstructorResult`. |
| Want to alter table structure or FKs. | Database migration / DDL. |
| Want to query by entity name instead of SQL tables. | JPQL / Criteria API. |
| Want custom database-specific SQL. | Native SQL / provider-specific functions. |

### 22.2. Native Result Mapping Does Not Alter Schema

Declaring:

```java
@ColumnResult(name = "paid_total")
```

does not create a `paid_total` column in the table. It only points to the query expression alias, e.g.:

```sql
SUM(...) AS paid_total
```

If SQL does not output that alias, the mapping has nothing to read.

---

## 23. Aggregate Queries and Aliases: Proper `GROUP BY` Belongs in SQL

To map a `Customer` alongside `COUNT(o.id)`, SQL must aggregate properly:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version,
    COUNT(o.id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_amount
FROM customers c
LEFT JOIN purchase_orders o
  ON o.customer_id = c.id
GROUP BY c.id, c.full_name, c.tier, c.row_version;
```

Non-aggregated columns of `Customer` are explicitly included in `GROUP BY`, avoiding reliance on database SQL extensions that allow grouping solely by PK.

In particular, if persistent fields are later added to the entity, any SQL query “reconstructing the whole entity” alongside aggregates must be re-audited:

- Does SELECT include all entity columns?
- Does GROUP BY cover non-aggregated columns?
- Does the query still produce one row per customer?
- Do alias mappings still align?

### 23.1. An SQL Report May Be Simpler as a DTO

If `Customer` has dozens of persistent fields, selecting every field and grouping by all of them just to fetch name and count is unnecessarily heavy.

Instead:

```sql
SELECT
    c.full_name AS customer_name,
    COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN purchase_orders o
  ON o.customer_id = c.id
GROUP BY c.id, c.full_name;
```

with `ConstructorResult` is a cleaner design.

### 23.2. Never Assume Counts Are Right When Joining Multiple Collections

If SQL joins both orders and shipping addresses:

```sql
FROM customers c
LEFT JOIN purchase_orders o ON ...
LEFT JOIN shipping_addresses a ON ...
```

a customer with 2 orders and 3 addresses can yield **6 rows**. Then `COUNT(o.id)` may return 6 instead of 2.

This is an **SQL join/aggregation bug**, which `@ColumnResult` cannot fix. Consider:

- `COUNT(DISTINCT o.id)` when semantically appropriate.
- Pre-aggregating in a subquery before joining.
- Splitting metrics into separate queries.
- Choosing the proper grain for the report data.

---

## 24. Entities with Associations: Understanding FK Columns and Lazy Loading

In `PurchaseOrder`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

A native entity result for `PurchaseOrder` must include the FK column `customer_id`. The provider can use the FK to represent the `Customer` reference/proxy per the mapping.

If the query omits the FK while attempting to construct a `PurchaseOrder` entity, the provider may lack the data needed to establish association state.

**However:** having `customer_id` in SQL **does not mean** `Customer` itself is fully fetched. Having the FK to identify a reference differs from loading all fields of the related entity.

### 24.1. Native Entity Results Do Not Turn LAZY into EAGER

The query:

```sql
SELECT o.id, o.customer_id, o.total_amount, o.status
FROM purchase_orders o;
```

with result class `PurchaseOrder.class` does not instruct JPA to load Customer collections automatically.

If code later calls:

```java
order.getCustomer().getFullName()
```

the provider may need to load the customer per fetch plan, transaction, and persistence context.

### 24.2. SQL Join Does Not Equal JPQL Fetch Join

```sql
SELECT o.*, c.*
FROM purchase_orders o
JOIN customers c
  ON c.id = o.customer_id;
```

does not automatically become:

```sql
SELECT o FROM PurchaseOrder o JOIN FETCH o.customer
```

from JPQL. Native SQL and JPQL fetch joins use different mapping mechanisms; if returning two entities, an explicit mapping is required, while if returning only one entity, the joined columns are not automatically treated as a fully loaded graph by the provider.

### 24.3. N+1 and Round-Trips

Complex SQL does not automatically guarantee better performance than JPQL. A native query can return many rows; when accessing LAZY associations afterward, the application can still hit N+1 queries.

Choose native SQL when SQL capabilities are genuinely needed, not because “writing native is automatically optimal”.

---

## 25. Updating Entities from Native Results: Transactions and Optimistic Locking

If `EntityResult` returns a managed `Customer`, JPA transaction rules still apply.

For example, suppose the entity has a domain method:

```java
public void changeTier(String newTier) {
    if (newTier == null || newTier.isBlank()) {
        throw new IllegalArgumentException("Invalid tier");
    }
    this.tier = newTier;
}
```

Inside a resource-local transaction:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = (Customer) em.createNativeQuery(
            """
            SELECT c.id AS c_id,
                   c.full_name AS c_name,
                   c.tier AS c_tier,
                   c.row_version AS c_version
            FROM customers c
            WHERE c.id = ?
            """,
            "CustomerEntityAliased"
        )
        .setParameter(1, customerId)
        .getSingleResult();

    customer.changeTier("PLATINUM");

    // Managed entity undergoes dirty checking.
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

To run this snippet, add `changeTier` to `Customer` and import `jakarta.persistence.*`. The example focuses strictly on lifecycle; authorization to change tiers and domain invariants belong to the application/domain layers.

### 25.1. `@Version` Still Matters

When `Customer` has `@Version`, the provider uses version in optimistic locking to detect updates based on stale state.

Native entity queries must not turn optimistic locking into “version no longer needed”; `@FieldResult(name="version",column="c_version")` is an essential part of mapped state.

### 25.2. Native SQL UPDATE Does Not Synchronize Managed State Automatically

Distinguish selecting entities via native SQL from running a native UPDATE directly:

```java
em.createNativeQuery(
    "UPDATE customers SET tier = ? WHERE id = ?"
)
.setParameter(1, "GOLD")
.setParameter(2, customerId)
.executeUpdate();
```

This native UPDATE bypasses dirty checking, entity callbacks, and managed-entity version handling of standard entity updates.

If the same persistence context already holds `Customer#1`, `tier` on the managed object can become **stale** after the direct UPDATE. When needed:

- Avoid mixing managed entity writes with bulk native SQL in the same unit of work unnecessarily.
- Explicitly `flush` before SQL that depends on pending changes.
- `refresh` or `clear` in a deliberate sequence.
- Ensure the DB UPDATE handles version/constraints properly if concurrency is required.

### 25.3. Rollback Does Not Automatically Revert Java Objects

If a transaction rolls back after `customer.changeTier`, the Java object in memory may still hold the new tier even though the database rolled back. Never reuse the context of a failed transaction for business decisions as if state were completely restored.

---

## 26. Major Pitfall: Native SQL Returning Multiple Rows per Entity

Suppose the query:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

With An having 2 orders, SQL returns Customer An **twice** in two rows.

With the `CustomerEntityAliased` mapping, `getResultList()` can yield multiple result rows with the same persistent identity `Customer#1`. The persistence context maintains **the same instance**, yet the list element count does not necessarily equal the unique identity count.

Do not confuse:

```text
Result row list:       [Customer#1, Customer#1, Customer#3]
Identity map:          Customer#1, Customer#3
```

### 26.1. Deduplicate in the Right Place

When wanting each customer once:

```sql
SELECT DISTINCT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id;
```

or use `EXISTS` in SQL when only checking order existence:

```sql
SELECT
    c.id AS c_id,
    c.full_name AS c_name,
    c.tier AS c_tier,
    c.row_version AS c_version
FROM customers c
WHERE EXISTS (
    SELECT 1
    FROM purchase_orders o
    WHERE o.customer_id = c.id
);
```

`DISTINCT` in native SQL applies across **all projected columns**; it does not mean “distinct by customer ID” if you also select differing child columns.

### 26.2. Paginating Over a JOIN

If you run:

```sql
SELECT c.*, o.id
FROM customers c
JOIN purchase_orders o
  ON o.customer_id = c.id
ORDER BY c.id
```

and limit to 10 SQL rows, you may receive only a couple of customers who have many orders, rather than 10 distinct customers.

Depending on requirements:

1. Paginate customer IDs first.
2. Load entities/reports for that list of IDs.
3. Or use SQL window/CTE queries designed at the proper grain.

Result mapping cannot fix a pagination bug that occurred **before data reached JPA**.

---

## 27. Choosing Between `@FieldResult` and Matching Original Column Names

Sometimes you can avoid listing many `FieldResult` entries if native SQL returns all entity columns using names/aliases matching the mapping.

Example:

```java
@SqlResultSetMapping(
    name = "CustomerDirect",
    entities = @EntityResult(
        entityClass = Customer.class
    )
)
```

SQL:

```sql
SELECT
    c.id,
    c.full_name,
    c.tier,
    c.row_version
FROM customers c;
```

When mappings are straightforward and the provider matches columns accurately, `FieldResult` may be unnecessary.

However, if SQL changes to:

```sql
c.full_name AS customer_display_name
```

then declare:

```java
@FieldResult(
    name = "fullName",
    column = "customer_display_name"
)
```

**Avoid mixing the two strategies haphazardly in a complex query:** if using explicit aliases for most columns, consider listing every field explicitly so readers can verify the output contract clearly.

### 27.1. FieldResult Should Not Map Scalars

```sql
COUNT(o.id) AS order_count
```

is not a persistent field on `Customer`. Map it with `ColumnResult`; do not invent a `@FieldResult(name="orderCount",...)`.

### 27.2. Entity Column Sharing Name with Another Table's Column

If both entities have `row_version` and both are selected:

```sql
SELECT c.row_version, o.row_version
```

the provider may not know which label belongs to which entity. Instead use:

```sql
SELECT
    c.row_version AS c_version,
    o.row_version AS o_version
```

and map them separately.

---

## 28. Handling Results Based on Mapping Component Count

A practical rule:

| Declared Mapping | Typical Result Element Shape |
|---|---|
| 1 `EntityResult` | Entity object. |
| 1 `ColumnResult` | Scalar object. |
| 1 `ConstructorResult` | DTO/class instance. |
| 2 `ColumnResult` | `Object[]` of 2 scalars. |
| 1 entity + 1 scalar | `Object[]` containing entity, scalar. |
| 2 entities | `Object[]` containing two entities. |
| 1 entity + 2 scalars | `Object[]` containing entity and two scalars. |

Never write a helper forcing all native query results to `Object[]` if some queries return a single entity or a single scalar.

### 28.1. Converting Output Before Returning to an API

A simple DTO class:

```java
package com.example.nativesql;

import java.math.BigDecimal;

public record CustomerOverviewDto(
    Long customerId,
    String fullName,
    String tier,
    long orderCount,
    BigDecimal paidTotal
) {}
```

Mapping results in the service:

```java
List<CustomerOverviewDto> dtos = new ArrayList<>();

for (Object item : em.createNamedQuery(
        "Customer.orderOverview"
    ).getResultList()) {

    Object[] row = (Object[]) item;
    Customer customer = (Customer) row[0];
    Long count = (Long) row[1];
    BigDecimal paid = (BigDecimal) row[2];

    dtos.add(
        new CustomerOverviewDto(
            customer.getId(),
            customer.getFullName(),
            customer.getTier(),
            count,
            paid
        )
    );
}
```

The DTO can be returned by the API without exposing managed entities. If the entire goal is a DTO, `ConstructorResult` eliminates constructing unnecessary entities altogether.

### 28.2. Do Not Keep Entities Outside Transactions as DTOs

An entity with remaining LAZY relationships can throw exceptions when accessed outside the persistence context. Moreover, serializing an entity directly can accidentally leak internal fields or trigger circular references across associations.

DTOs define cleaner response contracts; mapping native queries to managed entities does not eliminate API-layer design needs.

---

## 29. When Is Result Mapping Not Portable?

**`@SqlResultSetMapping` is a standard JPA API**, yet the SQL inside can still be **database-dependent**.

Example:

```sql
SELECT
    DATE_TRUNC('month', o.placed_at) AS month_bucket,
    SUM(o.total_amount) AS total
FROM purchase_orders o
GROUP BY DATE_TRUNC('month', o.placed_at);
```

`DATE_TRUNC` is a function in certain DBMSs, not portable SQL across all databases.

You can write:

```java
@SqlResultSetMapping(
    name = "MonthlyTotals",
    columns = {
        @ColumnResult(name = "month_bucket"),
        @ColumnResult(name = "total", type = BigDecimal.class)
    }
)
```

yet that **does not make `DATE_TRUNC` run on every database**.

### 29.1. Layers Where Differences Arise

- SQL syntax: `LIMIT`, `FETCH FIRST`, CTEs, window functions.
- Column types: `JSONB`, `UUID`, arrays, native enums.
- Alias normalization by JDBC drivers.
- Return types of `COUNT`/`SUM`.
- Timestamp/timezone conversions.
- Collation and case sensitivity.
- Arithmetic/rounding rules.
- Function signatures.
- Row counts and result set handling in stored procedures.

### 29.2. Practical Portability Levels

We can classify:

1. **Portable JPA mapping**: valid annotations, accurate field names.
2. **Portable SQL semantics**: uses SQL constructs supported by target databases.
3. **Portable Java result types**: provider/driver returns compatible types.

Verify **all three**, not merely that annotations compile.

---

## 30. Integration Testing: Do Not Check Only Compilation

`@SqlResultSetMapping` is metadata. The Java compiler validates annotation types, but cannot know whether an SQL alias exists in the database.

Therefore, this requires **integration tests on the target JPA provider and database**.

### 30.1. Testing Entity-Only Mapping

Assume:

- `EntityManagerFactory emf` has configured the persistence unit.
- Test database contains Customer#1.
- JUnit 5 is used.

```java
@Test
void nativeEntityMappingReadsCustomer() {
    EntityManager em = emf.createEntityManager();

    try {
        Customer customer = (Customer) em.createNativeQuery(
            """
            SELECT
                c.id AS c_id,
                c.full_name AS c_name,
                c.tier AS c_tier,
                c.row_version AS c_version
            FROM customers c
            WHERE c.id = ?
            """,
            "CustomerEntityAliased"
        )
        .setParameter(1, 1L)
        .getSingleResult();

        assertEquals(1L, customer.getId());
        assertEquals("An", customer.getFullName());
        assertTrue(em.contains(customer));
    } finally {
        em.close();
    }
}
```

This verifies:

- The mapping name is registered.
- SQL aliases match.
- Primary key is read.
- Entity result is managed in the context.

### 30.2. Testing Entity + Scalars

```java
@Test
void nativeOverviewPreservesCustomersWithNoOrders() {
    EntityManager em = emf.createEntityManager();

    try {
        List<?> rows = em.createNamedQuery(
            "Customer.orderOverview"
        ).getResultList();

        Map<String, Long> counts = new HashMap<>();

        for (Object item : rows) {
            Object[] row = (Object[]) item;

            Customer c = (Customer) row[0];
            Long count = (Long) row[1];
            BigDecimal total = (BigDecimal) row[2];

            assertNotNull(total);
            counts.put(c.getFullName(), count);
        }

        assertEquals(2L, counts.get("An"));
        assertEquals(0L, counts.get("Bình"));
        assertEquals(1L, counts.get("Chi"));
    } finally {
        em.close();
    }
}
```

Tests specifically need a **customer with zero orders** to catch accidental switches from `LEFT JOIN` to `INNER JOIN`.

### 30.3. Testing Composite IDs

```java
@Test
void nativeMappingBuildsEmbeddedId() {
    EntityManager em = emf.createEntityManager();

    try {
        List<?> rows = em.createNativeQuery(
            """
            SELECT
                il.invoice_id AS invoice_key_alias,
                il.line_number AS line_no_alias,
                il.sku AS sku_alias,
                il.quantity AS quantity_alias
            FROM invoice_lines il
            WHERE il.invoice_id = ?
            """,
            "InvoiceLineNativeMapping"
        )
        .setParameter(1, knownInvoiceId)
        .getResultList();

        for (Object item : rows) {
            InvoiceLine line = (InvoiceLine) item;

            assertNotNull(line.getId());
            assertEquals(
                knownInvoiceId,
                line.getId().getInvoiceId()
            );
            assertNotNull(line.getId().getLineNumber());
        }
    } finally {
        em.close();
    }
}
```

`knownInvoiceId` is a fixture created in the test, not a variable built into JPA. The test must prepare the `invoice_lines` table and matching data.

### 30.4. Testing Numeric Types

```java
@Test
void columnResultCountUsesLong() {
    EntityManager em = emf.createEntityManager();

    try {
        Object item = em.createNativeQuery(
            "SELECT COUNT(*) AS total_rows FROM customers",
            "SingleCount"
        ).getSingleResult();

        assertInstanceOf(Long.class, item);
    } finally {
        em.close();
    }
}
```

If the test fails on the target provider/database, examine supported conversions and fix either the mapping or how results are read. Never “patch” it with a cast that mismatches the runtime type.

### 30.5. Testing on a Production-Like Database

If production runs PostgreSQL while tests only use an in-memory database, many details can go undetected:

- Alias casing.
- `COUNT` return type.
- `SUM` and DECIMAL precision.
- SQL-specific syntax.
- Null/coalesce numeric types.
- Timezone behavior.
- How the JDBC driver reports duplicate column labels.

For critical mappings, run integration tests against a production-similar database/container to catch issues early.

---

## 31. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| `Unknown SqlResultSetMapping` / mapping not found | Mapping not registered by JPA or misspelled name | Place annotation on scanned entity/metadata; verify exact mapping name |
| `@FieldResult` fails to read property | `name` uses SQL column name instead of Java property | Use `name="fullName"`, not `name="full_name"` |
| Provider reports missing column alias | `column`/`name` mismatches SQL result label | Check `AS alias` and JDBC metadata |
| Joining two tables both having `id` yields ambiguous results | Duplicate `id` label | Use `c_id`, `o_id` and declare FieldResult |
| Entity result missing primary key | SQL only selects a few fields | Select full ID; for composite IDs include all parts |
| Entity has `@Version` yet query omits version | Result mapping lacks required entity data | Select `row_version` and matching FieldResult |
| Entity inheritance instantiates wrong subtype | Missing discriminator/required subclass columns | Use `discriminatorColumn` and SELECT required columns per strategy |
| Query returns entity yet code casts to `Object[]` | Mapping has only one `EntityResult` | Read result directly as entity |
| Query returns `Object[]` yet code casts to entity | Mapping has entity + scalar or multiple results | Unpack `Object[]` in proper order |
| `COUNT(*)` throws `ClassCastException` casting to Long | JDBC/provider returns `BigInteger` or other Number | Use `@ColumnResult(type=Long.class)` or handle `Number` |
| `SUM` throws NPE | SQL matched no rows, SUM returned null | `COALESCE` or handle null in DTO |
| Mapping money as Double loses decimal accuracy | Binary floating-point inaccuracy | Use BigDecimal matching DECIMAL |
| One customer appears multiple times | SQL one-to-many join multiplies rows | DISTINCT/EXISTS/aggregate at proper grain |
| Customer with zero orders counted as 1 | `COUNT(*)` on LEFT JOIN | Use `COUNT(o.id)` |
| Native SQL returns Customer, `orders` uninitialized | Native result mapping does not auto-fetch collections | Fetch plan, separate query, or DTO as needed |
| Native query returns fresh data yet managed object stays stale | Persistence context holds entity with same identity | Fresh context or intentional refresh |
| After native UPDATE, managed entity disagrees with DB | Native SQL bypasses object dirty checking | Appropriate flush/clear/refresh/version policy |
| `@FieldResult` on `@Transient` field fails | Field is not a persistent attribute | Use `ColumnResult`/DTO instead of forcing entity property |
| `ConstructorResult` cannot find constructor | Column result order/types mismatch | Match exact constructor signature, test at runtime |
| Using `@SqlResultSetMapping` thinking it alters schema | Confusing result mapping with `@Column`/DDL | Separate query result metadata from entity schema |
| Mapping placed on DTO goes undiscovered | DTO is not picked up by default metadata scanning | Declare mapping on managed entity/metadata |
| SQL works on test DB, fails in production | Native SQL/dialect/type differences | Integration test on production-compatible DB |
| Concatenating user input into SQL | SQL injection | Use positional parameters and whitelisted structures |
| Adding a new entity column breaks old mapping | Native result lacks full entity state | Review SQL aliases and FieldResults when entity mappings change |
| Returning entities directly over HTTP fails lazy loading | Entity is not an API DTO | Convert to DTO at transaction boundary |

---

## 32. Debugging a Mapping Error Step by Step

Suppose the log shows:

```text
Could not resolve column position by name: c_version
```

Check layer by layer.

**Step 1 — Inspect the actual SQL sent to the database.**

Does SQL contain `AS c_version`? Was an alias renamed while refactoring `SELECT`?

**Step 2 — Inspect result set metadata.**

Which column labels does the JDBC driver report? Was an alias folded to upper/lower case or quoted differently than expected?

**Step 3 — Inspect `@FieldResult(column=...)` or `@ColumnResult(name=...)`.**

Does metadata point to the exact alias? Even a single character mismatch prevents the provider from reading the column.

**Step 4 — Inspect the entity persistent property.**

Does `@FieldResult(name="version")` match the exact property name on the entity? Was the field renamed to `rowVersion` during refactoring?

**Step 5 — Check required columns.**

Are ID, version, discriminator, composite ID components, and required mapped fields present?

**Step 6 — Check Java types.**

Does SQL return `NUMERIC` while code casts to `Long`? Can `SUM` be null? Does the DTO constructor have the right signature?

**Step 7 — Check Java row shape.**

Is it one entity, one scalar, or multiple results requiring `Object[]`?

**Step 8 — Check the persistence context.**

If a value appears “not fresh”, was the entity already loaded in the same context? Did a native UPDATE bypass managed state?

**Step 9 — Check provider/dialect.**

If SQL uses CTEs/window/database functions, the error might originate from backend SQL rather than result mapping.

This workflow cleanly separates **SQL query errors**, **mapping metadata errors**, **Java type errors**, and **persistence lifecycle bugs**.

---

## 33. Design Choices for Production Systems

### 33.1. Explicit Mappings Work Well for Stable Queries

When reporting SQL is reused in many places and the output contract stays stable:

```text
@NamedNativeQuery + @SqlResultSetMapping
```

offers advantages:

- SQL and metadata are named.
- Aliases can be reviewed like an internal API.
- Mappings can be verified at startup/integration tests.
- Fewer scattered casts in business services.

### 33.2. DTOs Are Best When Only Read Data Is Needed

If a query only returns a 5-column report with no entity edits:

```text
Native SQL -> ConstructorResult -> DTO
```

is clearer and less coupled to entity lifecycle:

```text
Native SQL
   |
   +-- customer_name
   +-- order_count
   +-- paid_total
   |
   v
CustomerReportDto
```

Do not instantiate managed entities just to read summary numbers.

### 33.3. EntityResult Is Best When Entity Identity Is Truly Needed

If a use case needs a managed Customer entity plus a metric to drive subsequent decisions:

```text
Native SQL
   |
   +-- all Customer fields -> EntityResult
   +-- metric              -> ColumnResult
   |
   v
[Customer, metric]
```

Here `EntityResult` has a clear purpose. Still, watch whether that metric could change after the query runs; it remains only a **point-in-time value computed when the query ran**.

### 33.4. Some Reports Should Not Be Tied to Entities

A result like:

```text
month
total_sales
unique_buyers
conversion_rate
```

has no primary key of a concrete entity. Never invent a fake entity with an unstable `@Id` just to use `EntityResult`.

Use `ColumnResult`/`ConstructorResult` or an appropriate read-only view model.

### 33.5. Treat Aliases as an Interface Contract When SQL Changes

If a mapping expects:

```java
@FieldResult(name = "fullName", column = "c_name")
```

then SQL must always return `c_name`. Renaming the alias to `customer_name` is a **breaking change** for the mapping, even if business values stay identical.

To avoid refactoring bugs:

- Use consistent alias conventions.
- Write tests for named native queries.
- Reuse a mapping name only when the output contract truly remains compatible.
- Never reuse a full-entity mapping for a SELECT returning fewer entity fields.

---

## 34. Practice Exercises with Solutions

### Exercise 1 — Customer Entity with Aliases Differing from Column Names

**Task:** SQL returns `cust_pk`, `display_name`, `membership`, `version_no`; build `Customer`.

**Solution:**

```java
@SqlResultSetMapping(
    name = "CustomerExercise",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "cust_pk"),
            @FieldResult(name = "fullName", column = "display_name"),
            @FieldResult(name = "tier", column = "membership"),
            @FieldResult(name = "version", column = "version_no")
        }
    )
)
```

Matching SQL:

```sql
SELECT c.id AS cust_pk,
       c.full_name AS display_name,
       c.tier AS membership,
       c.row_version AS version_no
FROM customers c;
```

### Exercise 2 — Counting Orders per Customer Without an Entity

**Task:** retrieve `customer_id` and `order_count` as two scalars.

**Solution:**

```java
@SqlResultSetMapping(
    name = "CustomerCountScalars",
    columns = {
        @ColumnResult(name = "customer_id", type = Long.class),
        @ColumnResult(name = "order_count", type = Long.class)
    }
)
```

```sql
SELECT c.id AS customer_id,
       COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN purchase_orders o
       ON o.customer_id = c.id
GROUP BY c.id;
```

Each row is `Object[] {Long customerId, Long orderCount}`.

### Exercise 3 — Only a Single Total Revenue Needed

**Task:** return the total amount of PAID orders.

**Solution:**

```java
@SqlResultSetMapping(
    name = "PaidRevenue",
    columns = @ColumnResult(
        name = "paid_revenue",
        type = BigDecimal.class
    )
)
```

```sql
SELECT COALESCE(SUM(o.total_amount), 0)
       AS paid_revenue
FROM purchase_orders o
WHERE o.status = 'PAID';
```

The result is a single scalar. Integration-test the actual numeric return type.

### Exercise 4 — Entity + Order Count

**Task:** each row holds a managed `Customer` and its order count.

**Solution:** use `entities = @EntityResult(...)` for all mapped fields of Customer, plus:

```java
columns = @ColumnResult(
    name = "order_count",
    type = Long.class
)
```

In Java:

```java
Object[] row = (Object[]) raw;
Customer c = (Customer) row[0];
Long count = (Long) row[1];
```

### Exercise 5 — Composite Key

**Task:** entity has `@EmbeddedId InvoiceLineId` with `invoiceId` and `lineNumber`.

**Solution:**

```java
@FieldResult(
    name = "id.invoiceId",
    column = "invoice_key_alias"
),
@FieldResult(
    name = "id.lineNumber",
    column = "line_no_alias"
)
```

SQL must return **both aliases**.

### Exercise 6 — SQL SELECT Missing Version

**Scenario:** entity has `@Version`, yet native SQL returns only `id` and `full_name`.

**Answer:** should not be used as a full EntityResult. Return all persistent fields and `row_version`; if only id/name are needed, use `ColumnResult`/`ConstructorResult` to construct a DTO.

### Exercise 7 — Native COUNT Returning BigInteger

**Scenario:** `(Long) query.getSingleResult()` throws `ClassCastException`.

**Answer:** use `Number.longValue()` when type-compatible and mindful of range limits, or use `@ColumnResult(name="...",type=Long.class)` with the corresponding query alias. Test on provider/database.

### Exercise 8 — Customer with 0 Orders Missing from Report

**Scenario:** SQL uses `INNER JOIN purchase_orders`.

**Answer:** use `LEFT JOIN`, `COUNT(o.id)`, and `GROUP BY` to preserve the customer with count 0. `FieldResult` cannot fix rows dropped by SQL.

### Exercise 9 — Returning Multiple Entities from One SQL Query

**Task:** SELECT customer and order, wanting both entities per row.

**Answer:** declare two `@EntityResult` entries with distinct aliases; read `Object[] {Customer, PurchaseOrder}`. Do not infer that `customer.orders` collection is fully fetched.

### Exercise 10 — Revenue Summary Needing Response DTO

**Task:** HTTP API returns customer name, order count, and PAID amount, with no dirty checking needed.

**Answer:** prefer `@ConstructorResult` with a DTO constructor taking `String, Long, BigDecimal`. No need to build managed entities just because the query joins `customers`.

---

## 35. Self-Check Questions

**1. What does `@EntityResult` do?**

It declares that a subset of the SQL result set represents a JPA-managed entity class.

**2. Which two layers do the two names in `@FieldResult(name="fullName",column="display_name")` belong to?**

`fullName` is the Java persistent attribute; `display_name` is the alias/label in the SQL result set.

**3. Must `@ColumnResult` attach to an entity property?**

No. It captures a scalar result from an SQL column or expression, such as `COUNT` or `SUM`.

**4. To return one entity and one count, what do you use?**

A `@SqlResultSetMapping` containing `@EntityResult` and `@ColumnResult`; each result row is usually `Object[]`.

**5. What does a mapping with a single EntityResult return?**

Normally each row returns the entity instance directly, rather than a one-element `Object[]`.

**6. Why shouldn't you SELECT half the attributes when requesting an EntityResult?**

An entity needs complete state/identity; mappings missing required data are not guaranteed by the specification and can cause errors or inconsistent state.

**7. What must native entity SQL watch out for when an entity has `@Version`?**

It must return and map the version column properly so the provider has valid entity state for optimistic locking.

**8. How does `@FieldResult` map an `@EmbeddedId` composite key?**

Using dot notation for ID components, such as `id.invoiceId` and `id.lineNumber`, pointing to separate aliases.

**9. Can Native SQL return multiple entities in one row?**

Yes, using multiple `@EntityResult` entries. Each row holds the entities at `Object[]` positions per the mapping.

**10. Does an SQL join between Customer and Order automatically populate `customer.orders` completely?**

Do not assume so. Native result mapping and fetch plans/collection initialization are separate concerns.

**11. Is `@NamedNativeQuery.name` the same as `@SqlResultSetMapping.name`?**

No. A named query has its own name, and its `resultSetMapping` attribute references the mapping name.

**12. Can `@SqlResultSetMapping` be used to rename database columns?**

No. It only describes how to read the result set; schema mapping/DDL belongs to another layer.

**13. If one customer has three orders, how many rows can an SQL JOIN return?**

Three rows representing the three combinations, even though the persistence context holds only one entity identity for that customer.

**14. Why can `COUNT(*)` on a LEFT JOIN be wrong?**

A parent with no child still gets one null-extended row, so `COUNT(*)` counts one. To count children, use `COUNT(child.id)`.

**15. When a native query returns `COUNT(*)`, can you always cast directly to `Long`?**

Not without verifying the type. Drivers/providers can return another Number type; `ColumnResult(type=...)` or handling `Number` clarifies the contract.

**16. Can you place `@SqlResultSetMapping` on a plain Java DTO and expect the provider to scan it?**

No. The mapping must reside in metadata recognized by the persistence unit, typically declared on an entity class.

**17. Does `EntityResult` automatically solve stale data?**

No. Persistence context/identity map still govern managed entities; use fresh transactions, refresh, and optimistic locking as required.

**18. When is `ConstructorResult` better than EntityResult?**

When only read-only DTOs/reports are needed without managed entities, dirty checking, or identity.

**19. Does `@ColumnResult(type=BigDecimal.class)` make every database SUM return exact monetary values?**

Not automatically. Check SQL types, precision/scale, and conversion support, then test.

**20. Are `:id` named parameters in native SQL as portable as in JPQL?**

Do not assume so. Many providers support native named parameters, yet positional binding is the basic portable approach guaranteed by JPA for native queries.

**21. Does a query mixing multiple result kinds follow SQL column order or mapping declaration?**

JPA orders result components according to `SqlResultSetMapping` metadata; aliases map columns, while `Object[]` follows the declared result groups and column results rather than copying raw SQL columns positionally.

**22. Why does a query with `@EntityResult` still need index/SQL plan analysis?**

Annotations only map results; they do not optimize SQL, reduce joined rows, or resolve missing indexes.

---

## 36. Summary

The three core annotations of native result mapping serve three distinct duties:

```text
@SqlResultSetMapping
  |
  +-- @EntityResult
  |      |
  |      +-- @FieldResult
  |              name   = Java persistent attribute
  |              column = SQL result alias
  |
  +-- @ColumnResult
  |      |
  |      +-- name = SQL result alias
  |      +-- type = Desired Java scalar type
  |
  +-- @ConstructorResult
         |
         +-- Construct DTO via constructor
```

**Entity-only pattern:**

```java
@SqlResultSetMapping(
    name = "CustomerEntityAliased",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = {
            @FieldResult(name = "id", column = "c_id"),
            @FieldResult(name = "fullName", column = "c_name"),
            @FieldResult(name = "tier", column = "c_tier"),
            @FieldResult(name = "version", column = "c_version")
        }
    )
)
```

**Entity + scalar pattern:**

```java
@SqlResultSetMapping(
    name = "CustomerWithCount",
    entities = @EntityResult(
        entityClass = Customer.class,
        fields = { /* all required fields */ }
    ),
    columns = @ColumnResult(
        name = "order_count",
        type = Long.class
    )
)
```

**Scalar-only pattern:**

```java
@SqlResultSetMapping(
    name = "CustomerTierCounts",
    columns = {
        @ColumnResult(name = "tier_label", type = String.class),
        @ColumnResult(name = "customer_count", type = Long.class)
    }
)
```

When choosing, ask yourself:

1. **Do I need a managed entity or just a DTO/report?**
2. **Does SQL return enough columns to construct a valid entity?**
3. **Do SQL aliases match `FieldResult.column` and `ColumnResult.name`?**
4. **Are primary keys, version, discriminator, FKs, and embedded IDs handled properly?**
5. **Are scalar types compatible with JDBC/provider?**
6. **Do JOIN/COUNT/GROUP BY yield the exact business result set?**
7. **Are there tests on a real database for this mapping?**

**Quick takeaway:**

- `EntityResult` says **“this group of columns is an entity”**.
- `FieldResult` says **“this alias belongs to that entity property”**.
- `ColumnResult` says **“this alias is a scalar result”**.
- `SqlResultSetMapping` says **“this is the structure used to interpret the entire SQL row”**.

Understanding and separating those four ideas lets an application combine the power of Native SQL with JPA without confusing column names, data types, entity lifecycle, or SQL aggregations.

### References

- [Jakarta Persistence — official specification versions](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1 — Native SQL Queries and SqlResultSetMapping](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence API — `SqlResultSetMapping`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/sqlresultsetmapping)
- [Jakarta Persistence API — `EntityResult`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entityresult)
- [Jakarta Persistence API — `FieldResult`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/fieldresult)
- [Jakarta Persistence API — `ColumnResult`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/columnresult)
- [Jakarta Persistence API — `ConstructorResult`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/constructorresult)
- [Jakarta Persistence API — `NamedNativeQuery`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/namednativequery)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
