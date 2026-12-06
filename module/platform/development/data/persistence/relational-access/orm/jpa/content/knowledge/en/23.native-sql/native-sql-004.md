# Mapping Native Queries to Entities with Sufficient Required Data in JPA

**Native SQL** lets a JPA application write SQL statements in terms of database tables, columns, and syntax instead of expressing queries in JPQL or Criteria API. This is very useful when leveraging database-specific features, optimizing complex queries, or reading from structures awkward to express in JPQL. However, an SQL query returning data **does not automatically become a valid JPA entity**.

For JPA to construct an entity from native query results, the ResultSet must contain **all the information required by the entity's mapping**, especially the **identifier**, persistent columns, and columns needed to resolve relationships, inheritance, or versioning. When SQL columns are aliased, or when a query returns multiple result items, an appropriate mapping must be specified, such as `@SqlResultSetMapping`, `@EntityResult`, `@FieldResult`, or a DTO projection.

Simple example:

```java
List<Product> products = entityManager
    .createNativeQuery(
        """
        SELECT
            p.id,
            p.sku,
            p.display_name,
            p.unit_price,
            p.product_status,
            p.version,
            p.created_at
        FROM catalog_product p
        WHERE p.product_status = ?1
        """,
        Product.class
    )
    .setParameter(1, "ACTIVE")
    .getResultList();
```

Here `Product.class` instructs JPA to map each result row into a `Product` entity. The crucial condition is that the columns supplied by the ResultSet must match the columns mapped in `Product`. Passing `Product.class` **cannot fill in columns omitted from SELECT**.

This lesson belongs to the **Native SQL** chapter of the *Data Persistence Relational Access ORM JPA* module. It focuses on identifying what constitutes “sufficient information to construct an entity”, using `createNativeQuery` and `@SqlResultSetMapping`, handling aliases/joins/inheritance/composite keys, managed entity state, and practical pitfalls.

---

## 1. At What Level Does a Native Query Differ from JPQL?

Suppose we have an entity:

```java
@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    private Long id;

    @Column(name = "display_name")
    private String name;
}
```

**JPQL** uses the entity name and Java property:

```jpql
select p
from Product p
where p.name = :name
```

**Native SQL** uses the table name and column name:

```sql
SELECT p.id, p.display_name
FROM catalog_product p
WHERE p.display_name = ?;
```

Comparison:

| Aspect | JPQL | Native SQL |
|---|---|---|
| Source in `FROM` | Entity `Product` | Table `catalog_product` |
| Property to filter | `p.name` | `p.display_name` |
| Provider generates SQL? | Yes, based on mapping | Base SQL written by application |
| Can return managed entities? | Yes | Yes, **when result mapping is configured properly** |
| Database independence | Higher within standard JPQL | Depends on dialect, driver, and schema |
| SQL-specific syntax | Limited by JPQL/provider | Usable as supported by the database |
| Need physical column names? | Usually no | Yes |
| Missing mapped columns issue | Provider manages SELECT | **Application must pay special attention** |

The JPA provider still manages the persistence context, entity identity, and lifecycle for native queries returning entities. Therefore, an entity returned by a native query **is not an arbitrary POJO instantiated by constructor and populated field-by-field**, but must adhere to the JPA mapping.

## 2. Model Used Throughout This Lesson

Suppose a sales system has three entities:

- `Product` — product in the catalog.
- `Customer` — customer.
- `SalesOrder` — order, with a many-to-one relationship to Customer.

An `order_line` table also links orders to products, helping illustrate JOINs and aggregates.

### 2.1. Illustrative SQL Schema

```sql
CREATE TABLE catalog_product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(18,2) NOT NULL,
    product_status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE crm_customer (
    id BIGINT PRIMARY KEY,
    email_address VARCHAR(254) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    order_no VARCHAR(64) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES crm_customer(id)
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES sales_order(id),
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id) REFERENCES catalog_product(id)
);
```

The DDL above is educational. Identity/sequence syntax, `TIMESTAMP` types, and numeric limits may vary across PostgreSQL, MySQL, Oracle, SQL Server, and other databases. In a real project, mappings must match the migration-managed schema.

Diagram:

```text
        crm_customer                  catalog_product
        +-----------------+           +------------------+
        | id (PK)         |           | id (PK)          |
        | email_address   |           | sku              |
        | display_name    |           | display_name     |
        +--------+--------+           | unit_price       |
                 |                    | product_status   |
                 | 1:N                | version          |
                 v                    | created_at       |
           sales_order                +--------+---------+
           +-----------------+                 |
           | id (PK)         |                 | 1:N
           | order_no        |                 |
           | customer_id FK  |                 |
           | order_status    |                 |
           | total_amount    |                 |
           | version         |                 |
           | created_at      |                 |
           +--------+--------+                 |
                    |                          |
                    | 1:N                      |
                    v                          v
                  order_line ------------------+
                  +---------------------+
                  | id (PK)             |
                  | order_id (FK)       |
                  | product_id (FK)     |
                  | quantity            |
                  +---------------------+
```

### 2.2. Entity Product

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "display_name", nullable = false)
    private String name;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "product_status", nullable = false)
    private ProductStatus status;

    @Version
    private Long version;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public ProductStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }
}
```

With the enum:

```java
package com.example.shop.persistence;

public enum ProductStatus {
    ACTIVE,
    INACTIVE,
    DISCONTINUED
}
```

To stay focused on **reading from native queries**, creation constructors and ID generation strategies are omitted. An application creating Products via `persist` would add business constructors, ID strategies, and appropriate validation.

The seven persistent columns to pay special attention to in the sample entity are:

| Java attribute | Database column | Role |
|---|---|---|
| `id` | `id` | Primary key, identifies entity identity |
| `sku` | `sku` | Business key |
| `name` | `display_name` | String attribute |
| `price` | `unit_price` | BigDecimal attribute |
| `status` | `product_status` | Enum mapped as String |
| `version` | `version` | Optimistic locking metadata |
| `createdAt` | `created_at` | Creation timestamp |

### 2.3. Entities Customer and SalesOrder

```java
@Entity
@Table(name = "crm_customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "email_address", nullable = false)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String name;

    protected Customer() {
    }
}
```

```java
@Entity(name = "SalesOrder")
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private Long id;

    @Column(name = "order_no", nullable = false)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Version
    private Long version;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected SalesOrder() {
    }
}
```

`SalesOrder.customer` is an association; in SQL, it is represented by the foreign key column `sales_order.customer_id`. For JPA to construct SalesOrder properly from native SQL, never arbitrarily omit this foreign key column just because Java does not declare a separate field named `customerId`.

## 3. The Simplest Way: createNativeQuery(sql, Entity.class)

JPA supports:

```java
Query query = em.createNativeQuery(sql, Product.class);
```

With a SELECT containing all columns of Product:

```java
String sql = """
    SELECT
        p.id,
        p.sku,
        p.display_name,
        p.unit_price,
        p.product_status,
        p.version,
        p.created_at
    FROM catalog_product p
    WHERE p.product_status = ?1
    ORDER BY p.id
    """;

@SuppressWarnings("unchecked")
List<Product> products = em
    .createNativeQuery(sql, Product.class)
    .setParameter(1, "ACTIVE")
    .getResultList();
```

Analysis:

1. `createNativeQuery(...)` takes **real SQL**: table `catalog_product`, column `display_name`.
2. `Product.class` requests results be constructed per Product entity metadata.
3. `?1` is a positional parameter bound via `setParameter(1, ...)`.
4. `getResultList()` returns the result list.
5. When entities are loaded in an active persistence context, they participate in JPA's **managed identity** mechanism.

### 3.1. Why Is @SuppressWarnings("unchecked") Present?

In traditional JPA APIs, `EntityManager.createNativeQuery` returns `Query` rather than always returning a `TypedQuery<Product>` with a generic signature like `createQuery(JPQL, Product.class)`. Therefore, the compiler may warn about an unchecked conversion when assigning to `List<Product>`.

`@SuppressWarnings("unchecked")` performs no mapping validation. It only suppresses the compile warning where the developer has chosen the matching `resultClass` and verified the outcome.

### 3.2. Is the Entity Created via Reflection or Business Constructor?

The provider uses instantiation and hydration mechanisms matching the JPA mapping, rather than calling Product's business constructor or assigning every field via public setters. Entities require a public/protected no-arg constructor per standard entity rules and valid mappings.

Do not confuse the presence of columns in a ResultSet with “JPA definitely calls the corresponding setter”: that depends on **field access vs. property access** on the entity.

### 3.3. Can You Use SELECT p.*?

Example:

```java
List<?> products = em.createNativeQuery(
    "SELECT p.* FROM catalog_product p",
    Product.class
).getResultList();
```

For a single table with direct mapping, `p.*` is often a pragmatic way to fetch all existing columns. However:

- Adding a `JOIN` or querying multiple tables can cause duplicate column names with `*`.
- When mappings use `@SecondaryTable` or inheritance, `p.*` may lack required information.
- When the schema adds new columns, the query may fetch unneeded data.
- If the mapping requires aliases or special columns, `SELECT *` does not solve that automatically.
- For queries needing a stable API, an explicit column list gives better control over cost and contract.

**Guideline:** Queries returning entities should prefer **the exact and complete columns needed by the mapping**, then optimize with measurements; do not treat `SELECT *` as a portable guarantee across every model.

## 4. What Does “Sufficient Required Information” Mean?

When `resultClass` is an entity, it is not just the primary key that must be selected. Consider every part of the mapping affecting how the provider constructs the entity and manages state.

| Data Group | Why Attention Is Needed |
|---|---|
| Primary key `@Id` / `@EmbeddedId` | Determines entity identity; distinguishes rows and manages first-level cache |
| Basic persistent attributes | Provider needs corresponding data to hydrate state per mapping |
| `@Version` attribute | Supports optimistic locking/versioning |
| FK columns of associations | Allows provider to resolve references/relationships per mapping |
| Columns of embedded components | Ensures embedded values are constructed properly |
| Discriminator for entity inheritance | May be needed to determine specific subclass |
| Columns mapped in secondary tables | May be needed if mapping/hydration relies on those fields |
| Formulas/converters/provider-specific mappings | Must satisfy the mapping contract actually supported by the provider |
| ResultSet column names/aliases | Must match default mapping or explicit `@FieldResult` mapping |

A practical criterion:

> **If you ask a native query to return a complete entity, select the columns required by the entity mapping to hydrate that entity properly.** Do not run a SELECT of “just a few screen display columns”, pass `Entity.class`, and expect the provider to infer missing fields.

Depending on the provider, omitting required columns can throw an exception, yield non-portably defined state, or cause side effects on later loads. Therefore, **never rely on accidental success in one version of Hibernate/EclipseLink** to treat partial entity loading as standard-compliant.

## 5. Missing Primary Key: The Most Basic Mistake

Wrong mapping intent:

```java
String sql = """
    SELECT
        sku,
        display_name,
        unit_price
    FROM catalog_product
    """;

em.createNativeQuery(sql, Product.class)
    .getResultList();
```

Even though the data suffices to display a product card on the UI, the query **omits `id`**. The provider lacks the information needed to identify a unique Product in the persistence context.

Consequences can include “column id not found” errors, entity hydration failures, or other non-portable behavior. Never expect the provider to deduce ID from SKU, even if SKU has a unique constraint.

### 5.1. Business Keys Do Not Replace @Id

`sku` may be unique in the database, but the JPA mapping chose:

```java
@Id
private Long id;
```

Therefore, the entity's ID remains `id`; this column cannot be dropped simply because `sku` is a business key.

### 5.2. Selecting the Proper Primary Key

```sql
SELECT
    id,
    sku,
    display_name,
    unit_price,
    product_status,
    version,
    created_at
FROM catalog_product;
```

This is the right direction for the Product example: each row supplies the ID and the persistent columns needed by the mapping.

### 5.3. Do Not Hardcode Fake IDs

Never use:

```sql
SELECT
    0 AS id,
    sku,
    display_name,
    ...
FROM catalog_product;
```

to “fill the gap”. If every row has ID 0, JPA may treat multiple rows as the exact same persistent identity. That breaks entity identity and can produce bizarre results even when SQL returns multiple rows.

## 6. Missing Regular Attributes Is Also a Problem

An easily overlooked case:

```java
String sql = """
    SELECT
        id,
        sku,
        display_name
    FROM catalog_product
    """;

em.createNativeQuery(sql, Product.class).getResultList();
```

Even though ID is present, the query still omits:

- `unit_price`.
- `product_status`.
- `version`.
- `created_at`.

If the goal is just a list of ID/SKU/name, you **do not need a full Product entity**; choose a DTO projection or scalar query.

### 6.1. Do Not Use “Default Java Values” to Mask Missing Columns

Suppose an entity has a primitive:

```java
private int quantity;
```

If SELECT does not return the quantity column, never assume JPA will interpret quantity = 0 as real data. It may simply be an unpopulated Java instance default value, not the database value.

Similarly, a null String may mean “missing from ResultSet”, not necessarily that the DB column is actually NULL.

### 6.2. Do Not Use @Transient to Dodge Mapping Responsibility

If a field is strictly for UI display, do not make it a persistent attribute:

```java
@Transient
private String displayBadge;
```

`@Transient` tells JPA not to map the field. However, do not slap `@Transient` onto fields that truly need persistence just to select fewer columns in a native query. Persistent model decisions must follow the domain, not a single reporting query.

## 7. @Version: Why Shouldn't It Be Omitted?

Product has:

```java
@Version
private Long version;
```

When JPA manages an entity, `version` is part of the optimistic locking mechanism. A native query returning Product should include the mapped `version` column:

```sql
SELECT
    id,
    sku,
    display_name,
    unit_price,
    product_status,
    version,
    created_at
FROM catalog_product;
```

If version is omitted, the provider may lack the data needed to manage snapshots/versions properly. Do not expect an entity missing its version to update safely.

### 7.1. Do Not Use a Hardcoded Version Number

```sql
SELECT
    id,
    sku,
    display_name,
    unit_price,
    product_status,
    0 AS version,
    created_at
FROM catalog_product;
```

This is no substitute for the real version. If the version in the database has incremented to 7, an entity hydrated with a fake version 0 does not reflect actual state and can cause synchronization errors later.

### 7.2. Managed Results May Already Reside in the Persistence Context

Even when native SELECT returns the real version, if an entity with the same ID is already managed in the persistence context, JPA may return that existing managed instance with its current state. A native query **is not automatically a refresh command** for already-managed state.

To ensure reading fresh data under appropriate semantics, look at `EntityManager.refresh`, `clear`, or opening a fresh context/transaction, while understanding database isolation and concurrent updates.

## 8. Enums, Converters, and SQL Data Must Match Mapping

`Product.status` is declared as:

```java
@Enumerated(EnumType.STRING)
@Column(name = "product_status")
private ProductStatus status;
```

The database stores `ACTIVE`, `INACTIVE`, or `DISCONTINUED`. The native SELECT must return database values matching that enum mapping.

```sql
SELECT
    id,
    sku,
    display_name,
    unit_price,
    product_status,
    version,
    created_at
FROM catalog_product
WHERE product_status = ?;
```

When binding a parameter in **native SQL**, a String value matching the SQL column is easy to control:

```java
query.setParameter(1, "ACTIVE");
```

Do not assume native SQL parameter binding always has the same type inference as JPQL when passing `ProductStatus.ACTIVE`. How providers convert enums in native parameters can vary by implementation; use the SQL column type or explicit mapping suitable for the environment.

### 8.1. AttributeConverter

If an entity has:

```java
@Convert(converter = MoneyCodeConverter.class)
private MoneyCode moneyCode;
```

then when the entity is hydrated according to its mapping, the provider applies the converter. However, native SQL returning a scalar `money_code` does not necessarily apply entity converters as when returning a managed entity.

Distinguish:

- **Native result mapped to entity**: JPA mapping drives hydration.
- **Native scalar projection**: data type typically depends on JDBC/`@ColumnResult`/provider, not automatically becoming a domain value object.

### 8.2. SQL Expressions Can Break Data Types

```sql
SELECT
    id,
    sku,
    display_name,
    CAST(unit_price AS VARCHAR) AS unit_price,
    product_status,
    version,
    created_at
FROM catalog_product;
```

If `unit_price` is cast to String while the entity mapping expects `BigDecimal`, hydration may fail or depend on JDBC/provider type conversion.

Only change expressions/data types when you know the exact purpose and have compatible result mapping.

## 9. @ManyToOne Association: Do Not Omit the Foreign Key Column

SalesOrder has:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

A native SQL query returning a complete SalesOrder should supply `customer_id`:

```java
String sql = """
    SELECT
        o.id,
        o.order_no,
        o.customer_id,
        o.order_status,
        o.total_amount,
        o.version,
        o.created_at
    FROM sales_order o
    WHERE o.order_status = ?1
    """;

@SuppressWarnings("unchecked")
List<SalesOrder> orders = em
    .createNativeQuery(sql, SalesOrder.class)
    .setParameter(1, "PAID")
    .getResultList();
```

`customer_id` provides the information needed by the provider to resolve the Customer reference. You do not need to load all Customer columns merely to map the association to Customer.

### 9.1. What If There Is No Java Field customerId?

The entity only declares:

```java
private Customer customer;
```

and does not declare:

```java
private Long customerId;
```

That **does not mean the native query can omit customer_id**. The FK column is still mapped via `@JoinColumn`.

### 9.2. LAZY Does Not Mean FK Is Unneeded

`FetchType.LAZY` controls when the association is loaded on access. It does not make relationship-identifying data optional when hydrating the owner entity per mapping.

The provider can build a reference or proxy for Customer using the FK, then load additional data when the association is accessed within a suitable context.

### 9.3. What If SELECT Only Has customer_id Without Order Columns?

```sql
SELECT customer_id FROM sales_order;
```

This is a valid scalar query, **not** a query returning complete managed `SalesOrder` entities. When only customer IDs are needed, read scalar results or a DTO instead of `SalesOrder.class`.

## 10. Multi-Table JOINs and Duplicate Column Name Errors

Dangerous pattern:

```sql
SELECT o.*, c.*
FROM sales_order o
JOIN crm_customer c
  ON c.id = o.customer_id;
```

Both `sales_order` and `crm_customer` have a column named `id`. The ResultSet may contain two columns with the label `id`, making default mapping ambiguous. Other columns like `display_name` or `created_at` may also collide in larger schemas.

Avoid writing:

```java
em.createNativeQuery(
    "SELECT o.*, c.* FROM sales_order o JOIN crm_customer c ON ...",
    SalesOrder.class
);
```

and assuming JPA will pick the right ID column and all FKs without explicit aliases.

### 10.1. If You Only Want SalesOrder, Select SalesOrder Columns

```sql
SELECT
    o.id,
    o.order_no,
    o.customer_id,
    o.order_status,
    o.total_amount,
    o.version,
    o.created_at
FROM sales_order o
JOIN crm_customer c
  ON c.id = o.customer_id
WHERE c.email_address = ?;
```

The query joins Customer solely to **filter** Orders by email. The ResultSet contains only mapped columns of SalesOrder, making mapping to `SalesOrder.class` unambiguous.

### 10.2. JOIN Does Not Automatically Fetch Customer as a Managed Entity in Results

Because SQL has:

```sql
JOIN crm_customer c ON ...
```

does not mean JPA automatically creates both managed `SalesOrder` and `Customer` if `resultClass` is only `SalesOrder.class`. What is returned and hydrated depends on the result mapping.

To obtain two entities from the same SQL row, map multiple entities with non-colliding column aliases, or use a more suitable fetch approach (JPQL `JOIN FETCH`, EntityGraph, separate queries).

### 10.3. Why Is SELECT o.* Usually Safer Than SELECT * Here?

`o.*` selects only the Order table's columns, avoiding name collisions with Customer. Still, evaluate:

- Does `o.*` provide every mapped column of SalesOrder?
- Is there `@SecondaryTable` or inheritance?
- Are there provider-specific fields/formulas/discriminators?
- Do column names and types match the mapping?

`SELECT o.*` is a helpful tool, **not an absolute guarantee**.

## 11. SQL Aliases: When Is Default Mapping Enough and When Is It Not?

Suppose SQL returns aliases:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.display_name AS product_title,
    p.unit_price AS product_price,
    p.product_status AS product_state,
    p.version AS product_version,
    p.created_at AS product_created
FROM catalog_product p;
```

The labels in the ResultSet are now:

```text
product_id
product_sku
product_title
product_price
product_state
product_version
product_created
```

They **no longer match the column names** expected by Product's default mapping, such as `id`, `display_name`, or `unit_price`. Passing only `Product.class` can cause the provider's label matching to fail.

**Solution:** Use `@SqlResultSetMapping` and `@FieldResult` to describe which alias supplies data to which attribute.

### 11.1. Use Clear Aliases to Avoid Collisions

Writing:

```sql
p.id AS product_id
```

avoids confusion with:

```sql
c.id AS customer_id
```

when a query involves multiple entities. However, **merely aliasing in SQL does not automatically map those aliases to Java fields** if they differ from column mappings. A compatible result mapping or query shape is required.

### 11.2. Do Not Mix Three Types of Names

| Name Type | Example | Role |
|---|---|---|
| Java attribute | `name` | Property on Product entity |
| Mapped database column | `display_name` | Column in catalog_product table |
| SQL result alias | `product_title` | Label of returned value in ResultSet |

`@FieldResult(name = "name", column = "product_title")` uses the **attribute name** in `name` and the **SQL result alias** in `column`. This is the easiest place to get confused when writing custom mappings.

## 12. @SqlResultSetMapping and @EntityResult: Mapping Aliases to Entities

JPA provides annotations:

- `@SqlResultSetMapping` — names a ResultSet mapping configuration.
- `@EntityResult` — specifies an entity class constructed from a row.
- `@FieldResult` — maps a persistent property to a ResultSet column/alias.
- `@ColumnResult` — maps a scalar value.
- `@ConstructorResult` — constructs a DTO via constructor.

For SQL using aliases `product_id`, `product_title`..., add the mapping **on an appropriate entity**:

```java
@SqlResultSetMapping(
    name = "ProductAliasMapping",
    entities = @EntityResult(
        entityClass = Product.class,
        fields = {
            @FieldResult(name = "id", column = "product_id"),
            @FieldResult(name = "sku", column = "product_sku"),
            @FieldResult(name = "name", column = "product_title"),
            @FieldResult(name = "price", column = "product_price"),
            @FieldResult(name = "status", column = "product_state"),
            @FieldResult(name = "version", column = "product_version"),
            @FieldResult(name = "createdAt", column = "product_created")
        }
    )
)
@Entity
@Table(name = "catalog_product")
public class Product {
    // Keep the @Id/@Column/@Version fields from earlier sections.
}
```

Note in this example mapping:

- `@FieldResult(name="name", ...)` refers to the **Java field name** `name`.
- `column="product_title"` refers to the **result-set alias**, not `@Column(name="display_name")`.
- ID, version, and all basic persistent attributes of Product are included.
- When aliases change in SQL, `@FieldResult(column=...)` must stay synchronized.
- This snippet illustrates annotations placed on the entity; in real source files, never create a duplicate Product class—attach the annotations to the existing Product class.

Execution:

```java
String sql = """
    SELECT
        p.id AS product_id,
        p.sku AS product_sku,
        p.display_name AS product_title,
        p.unit_price AS product_price,
        p.product_status AS product_state,
        p.version AS product_version,
        p.created_at AS product_created
    FROM catalog_product p
    WHERE p.sku = ?1
    """;

@SuppressWarnings("unchecked")
List<Product> results = em
    .createNativeQuery(sql, "ProductAliasMapping")
    .setParameter(1, "BOOK-001")
    .getResultList();
```

The second argument is now the **SQL result set mapping name**, not `Product.class`.

### 12.1. When Is @FieldResult Unnecessary?

If SELECT column labels already match the mapped column names expected by the provider with no ambiguity, you may simply use:

```java
em.createNativeQuery(sql, Product.class)
```

or a simple default entity mapping without declaring each field alias.

Do not write dozens of `@FieldResult` entries when a single-table SELECT satisfies the default mapping clearly. Explicit mapping exists to resolve **alias differences/complex results**, not as a mandatory ceremony for every native query.

### 12.2. What FieldResult Does Not Do

`@FieldResult` does not:

- Automatically alter the database schema.
- Create new Java properties.
- Turn a scalar lacking an ID into a valid entity.
- Guarantee semantically correct SQL joins/fetches.
- Automatically fix enum or numeric type mismatches.
- Automatically enforce business validation/authorization.

It only describes **which ResultSet column hydrates which persistent attribute**.

## 13. Multiple @EntityResult Entities: Avoiding Alias Collisions

A native query can return both Order and Customer:

```sql
SELECT
    o.id AS o_id,
    o.order_no AS o_number,
    o.customer_id AS o_customer_fk,
    o.order_status AS o_status,
    o.total_amount AS o_total,
    o.version AS o_version,
    o.created_at AS o_created,
    c.id AS c_id,
    c.email_address AS c_email,
    c.display_name AS c_name
FROM sales_order o
JOIN crm_customer c
  ON c.id = o.customer_id;
```

To hydrate **two entities** from one row, the mapping can use two `@EntityResult` entries. In this example, the SalesOrder entity has a Customer association using a single FK column; depending on provider/complex mappings, relationship field mapping may require specialized configuration.

Conceptual example with a single-column foreign key association:

```java
@SqlResultSetMapping(
    name = "OrderAndCustomer",
    entities = {
        @EntityResult(
            entityClass = SalesOrder.class,
            fields = {
                @FieldResult(name = "id", column = "o_id"),
                @FieldResult(name = "orderNumber", column = "o_number"),
                @FieldResult(name = "customer", column = "o_customer_fk"),
                @FieldResult(name = "status", column = "o_status"),
                @FieldResult(name = "totalAmount", column = "o_total"),
                @FieldResult(name = "version", column = "o_version"),
                @FieldResult(name = "createdAt", column = "o_created")
            }
        ),
        @EntityResult(
            entityClass = Customer.class,
            fields = {
                @FieldResult(name = "id", column = "c_id"),
                @FieldResult(name = "email", column = "c_email"),
                @FieldResult(name = "name", column = "c_name")
            }
        )
    }
)
```

**Note on relationships:** `@FieldResult` for a single-column FK relationship field must be compatible with the owning-side mapping and how the provider resolves relationships; composite FKs, inheritance, or special aliases require checking the provider contract and verifying with integration tests. If hydrating both entities is not strictly required, **selecting Order columns alone with `SalesOrder.class` is usually simpler and more portable**.

Multi-entity results typically consist of multiple elements per row:

```java
List<?> rows = em.createNativeQuery(
    sql,
    "OrderAndCustomer"
).getResultList();

for (Object row : rows) {
    Object[] tuple = (Object[]) row;
    SalesOrder order = (SalesOrder) tuple[0];
    Customer customer = (Customer) tuple[1];
}
```

This illustrates the result shape when a mapping includes two entities. The entities are managed in the corresponding persistence context, rather than being plain DTOs.

### 13.1. Note on Row Count and Duplicates

A Customer may appear across multiple SQL rows because multiple Orders reference that Customer. The provider must respect entity identity in the persistence context, **yet the query result list may still contain multiple rows referencing the same Customer object**.

Do not confuse:

- Having **one managed Java instance** per identity in the context.
- Having **one occurrence in the ResultSet/query result**.

Those are two separate concerns.

## 14. Entity + Scalar in the Same Native Query

A dashboard needs to display Products along with the count of times each product appears in `order_line`.

SQL:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.display_name AS product_title,
    p.unit_price AS product_price,
    p.product_status AS product_state,
    p.version AS product_version,
    p.created_at AS product_created,
    (
        SELECT COUNT(*)
        FROM order_line l
        WHERE l.product_id = p.id
    ) AS usage_count
FROM catalog_product p
ORDER BY p.id;
```

You can declare a mapping with **entity + scalar**:

```java
@SqlResultSetMapping(
    name = "ProductAndUsageCount",
    entities = @EntityResult(
        entityClass = Product.class,
        fields = {
            @FieldResult(name = "id", column = "product_id"),
            @FieldResult(name = "sku", column = "product_sku"),
            @FieldResult(name = "name", column = "product_title"),
            @FieldResult(name = "price", column = "product_price"),
            @FieldResult(name = "status", column = "product_state"),
            @FieldResult(name = "version", column = "product_version"),
            @FieldResult(name = "createdAt", column = "product_created")
        }
    ),
    columns = @ColumnResult(
        name = "usage_count",
        type = Long.class
    )
)
```

Execution:

```java
List<?> rows = em.createNativeQuery(
    sql,
    "ProductAndUsageCount"
).getResultList();

for (Object item : rows) {
    Object[] row = (Object[]) item;

    Product product = (Product) row[0];
    Long usageCount = (Long) row[1];

    System.out.println(
        product.getSku() + ": " + usageCount
    );
}
```

Here:

- The first element is the Product entity with hydrated ID and state.
- The second element is the scalar `usageCount`.
- `usageCount` **does not automatically become a persistent attribute on Product**.
- `@ColumnResult(type=Long.class)` requests type conversion per supported mapping; plain SQL count return types still require verification per DB/driver/provider.
- If the query returns multiple scalars or entities, read element positions in `Object[]` according to the result mapping contract.

### 14.1. Do Not Arbitrarily Attach Aggregates to Entity Fields

Avoid adding:

```java
@Column(name = "usage_count")
private Long usageCount;
```

just to receive a computed query value when the Product table has no real `usage_count` column. That corrupts the entity's schema mapping.

If the metric is read-only response data, use a **scalar projection or DTO**.

## 15. If Only a Few Columns Are Needed, Use a DTO Instead of an Entity

Suppose an API needs:

- Product ID.
- SKU.
- Listed price.

Query:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.unit_price AS product_price
FROM catalog_product p
WHERE p.product_status = ?1;
```

**Do not** map this query using `Product.class`, because it omits `name`, `status`, `version`, `createdAt`.

Create a DTO:

```java
package com.example.shop.readmodel;

import java.math.BigDecimal;

public record ProductBrief(
    Long id,
    String sku,
    BigDecimal price
) { }
```

And a result mapping using `@ConstructorResult`:

```java
@SqlResultSetMapping(
    name = "ProductBriefMapping",
    classes = @ConstructorResult(
        targetClass = ProductBrief.class,
        columns = {
            @ColumnResult(name = "product_id", type = Long.class),
            @ColumnResult(name = "product_sku", type = String.class),
            @ColumnResult(
                name = "product_price",
                type = BigDecimal.class
            )
        }
    )
)
```

Execution:

```java
List<?> rows = em.createNativeQuery(
    """
    SELECT
        p.id AS product_id,
        p.sku AS product_sku,
        p.unit_price AS product_price
    FROM catalog_product p
    WHERE p.product_status = ?1
    """,
    "ProductBriefMapping"
)
.setParameter(1, "ACTIVE")
.getResultList();

for (Object row : rows) {
    ProductBrief dto = (ProductBrief) row;
    System.out.println(dto.sku());
}
```

### 15.1. @ColumnResult Order Matters Greatly

`@ConstructorResult` maps columns according to constructor parameter order. For record `ProductBrief(Long, String, BigDecimal)`, the columns list must contain:

1. ID of type Long.
2. SKU of type String.
3. Price of type BigDecimal.

Reordering without updating the constructor can cause instantiation failures or assign data into the wrong slots if types match.

### 15.2. DTOs Are Not Managed Entities

`ProductBrief` does not have `@Entity`. Even with an `id`, it is not recognized by `EntityManager.contains(...)` as a managed entity. Modifying fields on a DTO does not trigger dirty checking or UPDATEs.

This is advantageous for many reporting queries: **just enough results, without bloating the persistence context or accidentally dragging in entity lifecycle**.

### 15.3. Using an Entity Class as a DTO Is Poor Design

Never use an under-populated entity as a “temporary DTO” just to reuse a Java class. A partial entity causes confusion regarding identity, managed state, lazy loading, and dirty checking. Separating a DTO makes the API's intent clear.

## 16. Native Scalar Queries: No Entity Mapping Needed

Wanting only the count of Products:

```java
Object result = em
    .createNativeQuery(
        "SELECT COUNT(*) FROM catalog_product"
    )
    .getSingleResult();
```

The result is a scalar from JDBC/provider, not a Product entity.

A practical way to handle this if the provider returns a numeric value:

```java
Number countValue = (Number) result;
long count = countValue.longValue();
```

Never claim every native SQL `COUNT(*)` returns `Long`. Depending on database, JDBC driver, and JPA provider, the concrete type can be `Long`, `BigInteger`, or another numeric type. If a fixed contract is required, use `@ColumnResult(type=...)` or handle `Number` appropriately.

### 16.1. Multiple Scalar Columns

```sql
SELECT id, sku, unit_price
FROM catalog_product
ORDER BY id;
```

With a native query passing no `resultClass` or result-set mapping:

```java
List<?> rows = em.createNativeQuery(sql).getResultList();

for (Object item : rows) {
    Object[] columns = (Object[]) item;
    // Decode according to SELECT order and returned JDBC types.
}
```

The scalar `Object[]` pattern works for small queries, though for more complex results `@ConstructorResult` or strongly typed mapping tools reduce brittle casts.

### 16.2. A Single Column Does Not Produce Object[]

In a native query selecting a single scalar column, each list element is usually the scalar value itself rather than a single-element `Object[]`. Switching from one column to multiple columns changes the result shape. Never copy `Object[]` handling without verifying query shape.

## 17. @NamedNativeQuery: Naming Queries and Choosing Mappings

Instead of scattering SQL across services, you can declare a named native query on an entity:

```java
@NamedNativeQuery(
    name = "Product.findActiveNative",
    query = """
        SELECT
            p.id,
            p.sku,
            p.display_name,
            p.unit_price,
            p.product_status,
            p.version,
            p.created_at
        FROM catalog_product p
        WHERE p.product_status = ?1
        ORDER BY p.id
        """,
    resultClass = Product.class
)
@Entity
@Table(name = "catalog_product")
public class Product {
    // Product entity mapping.
}
```

Usage:

```java
List<?> results = em
    .createNamedQuery("Product.findActiveNative")
    .setParameter(1, "ACTIVE")
    .getResultList();

for (Object result : results) {
    Product product = (Product) result;
}
```

A named native query can also specify `resultSetMapping`:

```java
@NamedNativeQuery(
    name = "Product.findAliased",
    query = """
        SELECT
            p.id AS product_id,
            p.sku AS product_sku,
            p.display_name AS product_title,
            p.unit_price AS product_price,
            p.product_status AS product_state,
            p.version AS product_version,
            p.created_at AS product_created
        FROM catalog_product p
        """,
    resultSetMapping = "ProductAliasMapping"
)
```

The annotation examples across sections represent **alternative or complementary configurations placed on the entity**. In practice, combine valid annotations inside the same entity file or use appropriate repeatable/container annotations; do not declare multiple Product classes with the same name.

### 17.1. Benefits of Named Native Queries

- Associates a query name with a clear use case.
- Reusable across multiple services.
- Separates SQL strings from business logic.
- Specifies mapping right beside the query.
- Easy to locate when modifying schemas or renaming aliases.

However, declaring SQL in an annotation **does not prove it is valid across all databases**. It still depends on schema, dialect, mapping, and tests.

## 18. Composite Primary Keys: All Identifier Components Required

An entity with a composite key:

```java
@Embeddable
public class OrderLineId implements java.io.Serializable {

    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {
    }

    // equals/hashCode based on key values.
}
```

```java
@Entity
@Table(name = "sales_order_line")
public class SalesOrderLine {

    @EmbeddedId
    private OrderLineId id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("orderId")
    @JoinColumn(name = "order_id")
    private SalesOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected SalesOrderLine() {
    }
}
```

Assuming `OrderLineId.orderId` and `OrderLineId.lineNumber` are mapped to columns `order_id` and `line_number` via proper metadata/`@AttributeOverride`.

A native query returning this entity must provide **both parts** of the key:

```sql
SELECT
    l.order_id,
    l.line_number,
    l.sku,
    l.quantity
FROM sales_order_line l;
```

You cannot return only:

```sql
SELECT l.order_id, l.sku, l.quantity
FROM sales_order_line l;
```

and expect JPA to infer `lineNumber`.

### 18.1. Aliased Composite Keys with FieldResult

With custom aliases:

```sql
SELECT
    l.order_id AS key_order,
    l.line_number AS key_line,
    l.sku AS line_sku,
    l.quantity AS line_quantity
FROM sales_order_line l;
```

`@FieldResult` for nested fields can use **dotted property paths**, such as `id.orderId` and `id.lineNumber`, per the nested field mapping mechanism supported by JPA/provider:

```java
@SqlResultSetMapping(
    name = "SalesOrderLineAliases",
    entities = @EntityResult(
        entityClass = SalesOrderLine.class,
        fields = {
            @FieldResult(name = "id.orderId", column = "key_order"),
            @FieldResult(name = "id.lineNumber", column = "key_line"),
            @FieldResult(name = "sku", column = "line_sku"),
            @FieldResult(name = "quantity", column = "line_quantity")
        }
    )
)
```

The `@MapsId` relationship also has corresponding FK requirements. With multiple FK columns, nested embedded IDs, or specific providers, map fully according to the JPA/provider contract and verify hydration results. The example illustrates that **composite keys cannot be truncated**.

### 18.2. @IdClass Has the Same Requirement

If using multiple `@Id` fields with `@IdClass`, all ID columns must appear in the ResultSet. Whether the key is modeled with `@EmbeddedId` or `@IdClass` does not alter the rule: **entity identity must be complete and exact**.

## 19. Inheritance: Discriminator and Subclass Fields

JPA supports inheritance strategies such as:

- `SINGLE_TABLE`.
- `JOINED`.
- `TABLE_PER_CLASS`.

With `SINGLE_TABLE`:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_kind")
public abstract class Payment {

    @Id
    private Long id;

    private BigDecimal amount;
}
```

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    private String cardLastFour;
}
```

A native query returning `Payment.class` may require the **discriminator `payment_kind`** so the provider knows whether each row should be hydrated as `CardPayment` or another subtype. Subtype columns must also be handled completely according to the mapping.

Illustrative SQL:

```sql
SELECT
    id,
    amount,
    payment_kind,
    card_last_four
    -- and other persistent columns of the hierarchy
FROM payment;
```

### 19.1. EntityResult Has discriminatorColumn

When using custom aliases:

```java
@EntityResult(
    entityClass = Payment.class,
    discriminatorColumn = "payment_type_alias",
    fields = {
        @FieldResult(name = "id", column = "payment_id_alias"),
        @FieldResult(name = "amount", column = "amount_alias")
        // Map subtype fields if needed.
    }
)
```

`discriminatorColumn` in `@EntityResult` is the alias/column used to determine the discriminator in the ResultSet under that configuration.

Do not hardcode a single identical discriminator value across all rows if the table contains multiple subtypes. If SELECT omits the discriminator or required subtype columns, the provider may be unable to instantiate the right type.

### 19.2. With JOINED Inheritance

A JOINED hierarchy can store base and subtype attributes across **multiple tables**. `SELECT base_table.*` may be insufficient to construct full subtypes. Explicit SQL JOINs/extra columns or a clearly designed provider/mapping mechanism are needed.

### 19.3. Do Not Generalize Single-Table Product Examples to All Hierarchies

When entity mappings are complex, ResultSet completeness must be determined against **the entire inheritance mapping**, not just fields visible in one class.

## 20. @Embedded, @SecondaryTable, and Complex Attributes

### 20.1. @Embedded

If an entity has:

```java
@Embedded
private ShippingAddress shippingAddress;
```

and `ShippingAddress` contains `city` and `postalCode` mapped to columns of the entity, a native query returning the full entity must supply these columns per the mapping.

With custom aliases, field results for embeddables may require dotted attribute paths like `shippingAddress.city` depending on mapping structure. Check specification/provider behavior for multi-level embeddables or `@AttributeOverride`.

### 20.2. @SecondaryTable

Suppose:

```java
@Entity
@Table(name = "customer")
@SecondaryTable(name = "customer_profile")
public class CustomerProfile {

    @Id
    private Long id;

    private String name;

    @Column(
        table = "customer_profile",
        name = "biography"
    )
    private String biography;
}
```

A statement:

```sql
SELECT id, name FROM customer;
```

does not contain `biography` from the secondary table. To hydrate the complete entity via native SQL, joining `customer_profile` and selecting appropriate aliases may be necessary, or relying on a provider-specific mechanism proven to work.

Do not assume the provider automatically queries the secondary table to fill missing data in every native `resultClass` scenario.

### 20.3. @Basic(fetch=LAZY) Does Not Automatically Allow Omitting Columns

Some basic attributes like LOBs can be declared with `@Basic(fetch = FetchType.LAZY)`. However, deferring loading of basic fields may require bytecode enhancement or provider-specific support.

Do not treat a LAZY field annotation as a default excuse to omit columns from native entity SELECTs. To avoid loading large LOBs, a DTO projection or a use-case-specific entity is usually safer.

### 20.4. Provider-Specific Formula/Computed Columns

Specialized mappings like calculated/formula fields may require corresponding aliases/expressions to hydrate native results. This is not a portable part of every JPA provider; consult the chosen implementation's contract when writing SQL returning entities.

## 21. Are Entities Returned by Native Queries Managed?

When mapping a native query to an entity within an active persistence context, the returned entity is managed by JPA just like other entities in that context.

Example:

```java
EntityManager em = emf.createEntityManager();

try {
    List<?> rows = em.createNativeQuery(
        """
        SELECT
            id, sku, display_name, unit_price,
            product_status, version, created_at
        FROM catalog_product
        WHERE id = ?1
        """,
        Product.class
    )
    .setParameter(1, 100L)
    .getResultList();

    if (!rows.isEmpty()) {
        Product product = (Product) rows.get(0);

        boolean managed = em.contains(product);
        System.out.println(managed); // Usually true in this context.
    }
} finally {
    em.close();
}
```

Because the entity has managed identity:

- `EntityManager.contains(product)` can return true while the context still manages it.
- `em.find(Product.class, product.getId())` in the same context usually returns the same Java instance via the identity map.
- Modifying persistent state of a managed entity inside an appropriate transaction can be dirty-checked.
- Once the context closes, the instance is no longer managed by that context.

### 21.1. Native resultClass Does Not Automatically Produce a Detached Snapshot

If you want a read-only result for an API, consider a DTO. A managed entity can carry:

- LAZY associations.
- Dirty checking.
- First-level cache.
- Transaction/persistence context lifecycle.
- Risk of unintended state mutations in write transactions.

Native SQL does not disable those aspects.

### 21.2. One Persistent Identity Corresponds to One Managed Instance in the Context

Suppose Product#100 was already loaded via `em.find`:

```java
Product first = em.find(Product.class, 100L);

// Native query also returns Product#100.
Product second = (Product) em.createNativeQuery(
    """
    SELECT
        id, sku, display_name, unit_price,
        product_status, version, created_at
    FROM catalog_product
    WHERE id = ?1
    """,
    Product.class
)
.setParameter(1, 100L)
.getSingleResult();

System.out.println(first == second); // Same identity in the context.
```

JPA maintains an **identity map**. Never treat a native query as a guaranteed way to force the provider to create a separate Java entity instance on every SELECT.

### 21.3. Do Not Use Native Queries Unconditionally as Refresh

If Product is already managed and another transaction updates the Product#100 row, a new native query does not necessarily overwrite the existing managed instance's state. Transaction isolation and first-level cache affect observed data.

To intentionally refresh an object, consider:

```java
em.refresh(product);
```

though `refresh` can overwrite unflushed local changes. Understand the use case before calling it.

## 22. Synchronization Before Native SELECT and Transaction Context

In a write transaction, pending changes may exist in the persistence context:

```java
tx.begin();

Product product = em.find(Product.class, 100L);
// Assume domain method changes price to 250.00.
product.changePrice(new BigDecimal("250.00"));

List<?> rows = em.createNativeQuery(
    """
    SELECT
        id, sku, display_name, unit_price,
        product_status, version, created_at
    FROM catalog_product
    WHERE id = ?1
    """,
    Product.class
)
.setParameter(1, 100L)
.getResultList();

tx.commit();
```

The provider may decide whether to flush before the query based on flush mode, transaction, and native query kind. Do not assume native SQL always sees pending Java changes without flushing, nor assume the query will never trigger an auto-flush.

When SQL/JDBC **must** execute against the entity's new state within the same transaction, you can place:

```java
em.flush();
```

before the native query, inside an appropriate transaction. However:

- Flushing pending state **is not committing**.
- FK/UNIQUE/optimistic lock errors can surface at flush time.
- If the entity is already managed, reading native results may still reuse the existing instance.
- A flush does not automatically make uncommitted data visible to other transactions.

### 22.1. Do Not Trigger External Side Effects Just Because Native SELECT Saw Data

A row read inside an uncommitted transaction can still roll back. If emitting events/payments/emails after entity creation, use after-commit/outbox mechanisms as required, rather than treating a native SELECT or explicit flush as proof of commit.

## 23. SQL JOIN and N+1: Mapping All Columns Does Not Solve the Fetch Plan

SalesOrder has a LAZY Customer. Query:

```sql
SELECT
    o.id,
    o.order_no,
    o.customer_id,
    o.order_status,
    o.total_amount,
    o.version,
    o.created_at
FROM sales_order o;
```

can hydrate managed SalesOrders without loading full Customers. Subsequently:

```java
for (SalesOrder o : orders) {
    System.out.println(o.getCustomer().getEmail());
}
```

may trigger additional SELECTs. That is an **N+1** risk.

### 23.1. SQL JOIN Used for Filtering Does Not Solve Fetching

```sql
SELECT o.id, o.order_no, o.customer_id, ...
FROM sales_order o
JOIN crm_customer c ON c.id = o.customer_id
WHERE c.email_address = ?;
```

Still only Order columns are in the ResultSet. The join serves only as a predicate and does not alter the fetch plan of `SalesOrder.customer`.

### 23.2. If a DTO Is Needed, Select Desired Columns Directly

```sql
SELECT
    o.id AS order_id,
    o.order_no AS order_number,
    c.display_name AS customer_name,
    o.total_amount AS total_amount
FROM sales_order o
JOIN crm_customer c
  ON c.id = o.customer_id;
```

This is a good query for a DTO containing Order ID, Order Number, Customer Name, and Total Amount. Do not map it to a managed SalesOrder because other columns are missing and aliases are incompatible.

### 23.3. When to Use JPQL JOIN FETCH or EntityGraph?

If the primary goal is loading a standard entity graph along JPA associations, JPQL `JOIN FETCH` or an entity graph usually expresses fetch semantics more cleanly. Native SQL fits when query logic genuinely needs SQL-specific syntax or explicit SQL and result-mapping control.

**Never choose native SQL thinking an SQL JOIN automatically turns into a loaded JPA association.**

## 24. Row Multiplication and Duplicate Entities When Joining Collections

Suppose Product#100 appears in three OrderLines. Query:

```sql
SELECT
    p.id,
    p.sku,
    p.display_name,
    p.unit_price,
    p.product_status,
    p.version,
    p.created_at
FROM catalog_product p
JOIN order_line l
  ON l.product_id = p.id
WHERE p.id = ?;
```

SQL can return **three rows** corresponding to the same Product#100.

The provider must still respect Product's identity in the persistence context, yet the result list can contain three occurrences of the same managed Product. Never deduce:

> There is one Product entity in the persistence context, so the query list definitely has only one element.

### 24.1. DISTINCT in SQL

If only unique Products are needed:

```sql
SELECT DISTINCT
    p.id,
    p.sku,
    p.display_name,
    p.unit_price,
    p.product_status,
    p.version,
    p.created_at
FROM catalog_product p
JOIN order_line l
  ON l.product_id = p.id;
```

can eliminate duplicate rows when all selected Product columns match. However, DISTINCT can be expensive, especially when selecting many large columns.

### 24.2. EXISTS Avoids Multiplication When Only Existence Is Needed

```sql
SELECT
    p.id,
    p.sku,
    p.display_name,
    p.unit_price,
    p.product_status,
    p.version,
    p.created_at
FROM catalog_product p
WHERE EXISTS (
    SELECT 1
    FROM order_line l
    WHERE l.product_id = p.id
);
```

Each Product appears in the outer source at most once. This is usually clearer when asking “does the product have at least one order line?”.

### 24.3. Do Not Sum Incorrectly After a JOIN

If summing `unit_price` across distinct Products, joining `order_line` duplicates Products; `SUM(p.unit_price)` adds once **per joined row**, not per Product. Valid entity result mapping does not fix broken aggregation logic.

When aggregating, determine the grain and use EXISTS/subqueries or design the query at the proper data level.

## 25. Pagination with Native Entity Queries

JPA `Query` supports:

```java
List<?> page = em.createNativeQuery(
    """
    SELECT
        p.id,
        p.sku,
        p.display_name,
        p.unit_price,
        p.product_status,
        p.version,
        p.created_at
    FROM catalog_product p
    ORDER BY p.created_at DESC, p.id DESC
    """,
    Product.class
)
.setFirstResult(20)
.setMaxResults(10)
.getResultList();
```

`setFirstResult(20)` skips the first 20 result rows; `setMaxResults(10)` takes at most 10 rows in the specified order.

### 25.1. Stable ORDER BY Required

Without `ORDER BY`, the database guarantees no row order. For stable pagination, add a tie-breaker such as `id` when multiple Products share `created_at`.

### 25.2. Collection JOINs Can Paginate by Row Instead of Entity

If SQL returns multiple joined rows for the same Product, `setMaxResults(10)` may take 10 SQL/result rows rather than 10 distinct Product identities. Paginated results may miss or duplicate parents relative to business intent.

One approach:

1. Query a page of unique **Product IDs** in sort order.
2. Run a second query fetching full Product columns for those IDs.
3. Restore the desired order in the application if SQL `IN` does not preserve input order.

### 25.3. Do Not Arbitrarily Append LIMIT/OFFSET When Using JPA Pagination

Databases use different syntax like `LIMIT/OFFSET`, `FETCH FIRST`, `ROWNUM`, `TOP`. For queries using the JPA Query API, `setFirstResult`/`setMaxResults` lets the provider apply the matching dialect syntax.

When intentionally writing native SQL with specialized pagination, check how it interacts with limits set on the JPA Query to avoid unintended double pagination.

## 26. Parameter Binding and SQL Injection

Native SQL has powerful capabilities, making string construction safety even more important.

### 26.1. Bind Values with Parameters

```java
String sql = """
    SELECT
        id, sku, display_name, unit_price,
        product_status, version, created_at
    FROM catalog_product
    WHERE sku = ?1
    """;

List<?> rows = em.createNativeQuery(sql, Product.class)
    .setParameter(1, skuFromRequest)
    .getResultList();
```

Use `?1` / `setParameter(1, ...)` according to the binding style supported by the JPA environment.

Providers may support named parameters in native SQL such as `:sku`, yet never assume every provider-specific syntax/binding style is portable across all JPA implementations. Collection parameter expansion for `IN (...)` in native SQL also varies; verify it.

### 26.2. Do Not Concatenate Input into SQL

Avoid:

```java
String sql = "SELECT * FROM catalog_product WHERE sku = '" +
    userInput +
    "'";
```

User input can alter SQL syntax, causing SQL injection or broken quoting. Always bind filter values where supported by the API.

### 26.3. Do Not Bind Table or Column Names

An SQL query like:

```sql
SELECT * FROM ?1 WHERE sku = ?2
```

does not allow `?1` to act as a dynamic table name via standard parameter binding. Identifiers belong to **SQL structure**, not data values.

If choosing a sort field dynamically is needed:

```java
String orderBy = switch (sortKey) {
    case "sku" -> "p.sku";
    case "created" -> "p.created_at";
    case "price" -> "p.unit_price";
    default -> throw new IllegalArgumentException(
        "Disallowed sort field"
    );
};

String sql = """
    SELECT
        p.id, p.sku, p.display_name, p.unit_price,
        p.product_status, p.version, p.created_at
    FROM catalog_product p
    ORDER BY
    """ + orderBy;
```

Only concatenate **trusted literals from a whitelist**, never arbitrary client-supplied content directly.

### 26.4. Multi-Tenant and Soft-Delete Security

Native queries may not automatically inherit provider-level filters or query logic designed specifically for JPQL/repositories. If a table has `tenant_id` or `deleted_at`, ensure native queries enforce accurate conditions unless DB-level protections like row-level security are configured and verified.

**Native `resultClass` does not automatically generate authorization predicates** merely because entities carry service-layer annotations or logic.

Multi-tenant data example:

```sql
SELECT
    p.id, p.sku, p.display_name, p.unit_price,
    p.product_status, p.version, p.created_at
FROM catalog_product p
WHERE p.tenant_id = ?1;
```

This example assumes the table already has `tenant_id` and compatible entity/mapping; obtain the tenant ID from a trusted security context, not from an unverified request.

## 27. Common Mistakes When Mapping Native SQL to Entities

### 27.1. Using JPQL in createNativeQuery

```java
em.createNativeQuery("select p from Product p", Product.class);
```

Here `Product` is an entity name and `p` is a JPQL alias. The SQL engine does not understand `select p from Product p` in the JPA sense unless a matching table/identifier exists.

Use `createQuery` for JPQL or write real SQL for `createNativeQuery`.

### 27.2. Using SQL Table Names in createQuery

```java
em.createQuery("select p from catalog_product p");
```

`createQuery` expects JPQL, so `catalog_product` is not an entity name unless intentionally declared as one. Never mix the two languages.

### 27.3. SELECT Missing ID

`SELECT sku, display_name FROM catalog_product` is insufficient to construct a managed Product keyed by `@Id Long id`.

### 27.4. SELECT Missing Version

An entity has `@Version`, yet SQL fails to return the real version; optimistic locking state can become wrong.

### 27.5. SELECT Missing FK Column

SalesOrder has `@ManyToOne customer`, yet SQL omits `customer_id`, leaving the provider without relationship information.

### 27.6. SELECT * When Joining Multiple Tables

`SELECT o.*, c.*` produces multiple `id` columns and colliding names; select exact columns or use aliases + explicit result mapping.

### 27.7. Alias Differs from Mapped Column Without FieldResult

SQL returns `product_title`, yet the entity `@Column` is `display_name`. If default mapping expects `display_name`, the query can fail because the expected label is missing.

### 27.8. FieldResult.name Uses DB Column Name

```java
@FieldResult(
    name = "display_name",
    column = "product_title"
)
```

Wrong if Product's persistent attribute is `name`, not `display_name`.

Right:

```java
@FieldResult(
    name = "name",
    column = "product_title"
)
```

### 27.9. FieldResult.column Points to Unselected Column

If the mapping states `column = "product_title"` while SQL only returns alias `title`, the ResultSet does not supply the expected mapping label.

### 27.10. DTO Query Using Entity.class

SQL only selects `id`, `sku`, `unit_price`, yet `resultClass` = Product.class. Use `@ConstructorResult` or a scalar projection.

### 27.11. Entity Hydration Succeeds, Leading to Assuming All Fields Are Right

Providers may allow certain extensions, partial loading, or deferred loading; that behavior does not become a portable contract. Design queries accurately against mappings and verify in a real environment.

### 27.12. Returning Multiple Entities While Mapping Only One

`SELECT o.*, c.*` does not tell JPA to construct both SalesOrder and Customer. Use two `@EntityResult` entries or a DTO depending on your goal.

### 27.13. Casting Native COUNT Hard to Long

`(Long) query.getSingleResult()` can fail if the driver/provider returns BigInteger or another Number type. Consider `Number` or a typed `ColumnResult`.

### 27.14. Assuming Native Queries Return Detached POJOs

Native entity results are managed within the persistence context when a query hydrates valid entities. Modifying entities inside a transaction can trigger UPDATEs.

### 27.15. Assuming Native Queries Always Refresh Managed Entities

First-level cache/identity map still applies. Intentional refreshes require understanding `refresh`, `clear`, and isolation.

### 27.16. Confusing JOIN with JPQL JOIN FETCH

An SQL JOIN serving as a predicate does not automatically guarantee hydrated LAZY associations.

### 27.17. Failing to Control Duplicate Rows on Collection JOINs

ResultList can contain multiple occurrences of the same entity identity due to row multiplication; use DISTINCT/EXISTS or two-step queries when needed.

### 27.18. Using Duplicate Aliases Across Two Entities

`p.id AS id` and `c.id AS id` create ambiguity when hydrating two entities. Use `product_id`/`customer_id` and explicit result mappings.

### 27.19. Composite ID Missing a Component

`@EmbeddedId` has two columns, yet SELECT returns only one. Entity identity is incomplete.

### 27.20. Inheritance Missing Discriminator

A SINGLE_TABLE polymorphic query missing the required discriminator can prevent the provider from determining the subclass.

### 27.21. @SecondaryTable Omitted from SQL

An entity has fields in a secondary table, yet SELECT queries only the main table, leaving the ResultSet missing required mapping data.

### 27.22. Hardcoding Fake IDs or Versions

Replacing missing columns with SQL literals does not reflect actual data, causing identity/optimistic state errors.

### 27.23. Not Checking Provider and Database Dialect

Syntax for `WITH`, `RETURNING`, window functions, JSON operators, quoted aliases, and numeric types varies by database/provider. Native SQL is not automatically fully portable.

### 27.24. Thinking @SqlResultSetMapping Makes SQL Valid

Mappings only describe results; they do not fix SQL syntax errors, DB permissions, or missing tables/columns.

### 27.25. Omitting Tenant and Soft-Delete Predicates

Native queries can accidentally return other tenants' data or soft-deleted records if mandatory predicates are missing.

## 28. Troubleshooting Workflow When Native Entity Mapping Fails

When encountering errors like “column not found”, “could not extract ResultSet”, “could not resolve column position/name”, “invalid identifier”, or entities hydrated with wrong state, isolate the issue layer by layer.

### 28.1. Verify SQL Runs Independently

Execute the equivalent SQL in a dev environment with the real database/dialect and identical schema. Check:

- Table and column names are right.
- WHERE conditions and parameters are valid.
- Alias casing and quoting match.
- JOINs do not multiply rows unexpectedly.
- SQL returns the expected column count and values.

This is a development diagnostic step, not a mandate to log sensitive production data.

### 28.2. Cross-Check ResultSet Against Entity Mapping

Build a table:

| Entity field | Mapping column | SQL result label | Present in SELECT? |
|---|---|---|---|
| `id` | `id` | `product_id` | Yes |
| `sku` | `sku` | `product_sku` | Yes |
| `name` | `display_name` | `product_title` | Yes |
| `price` | `unit_price` | `product_price` | Yes |
| `status` | `product_status` | `product_state` | Yes |
| `version` | `version` | `product_version` | Yes |
| `createdAt` | `created_at` | `product_created` | Yes |

If labels differ from mapped column names, an explicit result set mapping like `ProductAliasMapping` is required.

### 28.3. Check Identity and Relationships

- Are all `@Id`/`@EmbeddedId` components present?
- Are version/discriminator columns accurate?
- Are FKs for mapped associations included in the query?
- Are columns from embedded/secondary tables included?
- Do JOINs produce multiple rows per identity?

### 28.4. Check Mappings and Java Types

- Does `@Enumerated` match column values?
- Is `@Convert` applied properly during entity hydration?
- Do BigDecimal, Date/Time, UUID, and Boolean mappings match the dialect?
- Does field access/property access align with metadata?
- Is the entity scanned into the persistence unit?
- Is the result mapping name correct and placed in a JPA-recognized scope?

### 28.5. Check the Persistence Context

If SQL returns new values yet the resulting entity still holds old fields:

- Was an instance with the same ID already managed before the query?
- Are there unflushed dirty changes?
- Does transaction isolation hide changes from another transaction?
- Were `refresh`/fresh context used when needed?

### 28.6. Inspect Logs at Appropriate Levels

Log SQL, query name, mapping name, and execution duration. When enabling bind parameter logging, be careful with emails, payment tokens, personal data, API keys, and sensitive info. Never leave full parameter logging enabled by default in production.

## 29. Testing Mappings with Integration Tests

A unit test mocking `EntityManager` does not prove the provider hydrates an entity from a JDBC ResultSet properly. To verify this, integration tests against a real database/schema or compatible environment are required.

### 29.1. Set Up Data with Stable IDs

Create a Product with:

```text
id            = 100
sku           = BOOK-001
display_name  = Java Persistence Guide
unit_price    = 125000.00
product_status= ACTIVE
version       = 3
created_at    = ...
```

Use a committed setup transaction, then open a fresh `EntityManager` for the read test.

### 29.2. Test Direct Native Mapping

```java
EntityManager em = emf.createEntityManager();

try {
    Product product = (Product) em.createNativeQuery(
        """
        SELECT
            id, sku, display_name, unit_price,
            product_status, version, created_at
        FROM catalog_product
        WHERE id = ?1
        """,
        Product.class
    )
    .setParameter(1, 100L)
    .getSingleResult();

    assertEquals(100L, product.getId());
    assertEquals("BOOK-001", product.getSku());
    assertEquals(ProductStatus.ACTIVE, product.getStatus());
    assertEquals(
        0,
        product.getPrice().compareTo(
            new BigDecimal("125000.00")
        )
    );
    assertTrue(em.contains(product));
} finally {
    em.close();
}
```

This snippet is written in JUnit style; test-framework imports like `assertEquals`/`assertTrue` and transaction/fixture setup must be added when applied.

### 29.3. Test Custom Alias Mapping

Use SQL returning `product_id`, `product_title`... and mapping `ProductAliasMapping`; assert ID, basic fields, enum, and version after hydration.

### 29.4. Test FK Associations

Create Customer#10 and SalesOrder#20 pointing to Customer#10. Run a native SELECT on Order with `customer_id`; inside a valid persistence context, assert the Customer reference carries the expected ID, then verify Customer data per provider fetch/lazy behavior.

Do not assert only `orders.size()` while skipping relationship mapping verification.

### 29.5. Test Multi-Row JOINs

Create a Product with three OrderLines, execute the query joining `order_line`; check whether the result list contains duplicate rows and verify that corresponding `DISTINCT`/`EXISTS` queries satisfy the goal.

### 29.6. Test Composite IDs/Inheritance

If the project has `@EmbeddedId` or an inheritance hierarchy, add fixtures with two entities sharing one key part while differing on the rest, and multiple subclasses/discriminator values. Missing columns frequently hide bugs here.

### 29.7. Test Report Queries Using DTOs

With `ProductBrief`, assert the DTO only has ID/SKU/price and cannot be treated as a managed Product. Do not call `em.contains(dto)` to test a DTO as an entity; a DTO is not a JPA entity.

### 29.8. Test on the Target Provider/Database

A test passing on H2 may miss differences in alias casing, numeric JDBC types, pagination, and SQL dialects on PostgreSQL/Oracle/MySQL. For critical native SQL, maintain integration tests on a production-compatible database, e.g., via Testcontainers or an established test environment.

## 30. Choosing Result Mapping by Goal

| Goal | Usually Suitable Mapping | Notes |
|---|---|---|
| Return full Product from one table | `createNativeQuery(sql, Product.class)` | SELECT must cover mapped columns |
| Query with custom aliases | `@SqlResultSetMapping` + `@EntityResult`/`@FieldResult` | Keep aliases and field names aligned |
| Return both Order and Customer | Multiple `@EntityResult` entries | Distinguish aliases; relationships/FKs can be tricky |
| Return Product + count | `@EntityResult` + `@ColumnResult` | Multi-element result; scalar does not become entity field |
| Return only ID/SKU/price | `@ConstructorResult`/DTO | Avoid partial entities |
| Only COUNT or SUM | Scalar `createNativeQuery(sql)` | Numeric type depends on JDBC/provider |
| Short multi-column scalars | `Object[]` or DTO mapping | Order and types must be clear |
| Native query reused across places | `@NamedNativeQuery` | Does not automatically make SQL portable |
| Entity with composite ID | Entity mapping with full key parts | Never omit any ID component |
| Entity inheritance | Discriminator/subclass-aware mapping | Depends on strategy/provider |
| Entity with @SecondaryTable | SQL/mapping covering required data | SELECT main_table.* may be insufficient |

**Quick decision flow:**

```text
                  Need native SQL?
                         |
                         v
              What result do you want?
               /          |           \
          Full entity  Entity+scalar  Only a few columns
               |          |             |
               v          v             v
          SELECT all  @EntityResult   DTO /
          mapped      + @ColumnResult @ConstructorResult
          columns         |
               |          |
               v          v
          Do aliases differ or risk collisions?
               /                 \
             No                  Yes
              |                   |
              v                   v
         resultClass        @SqlResultSetMapping
              |                   |
              +---------+---------+
                        |
                        v
             Verify ID, version,
             FK, embedded/inheritance
                        |
                        v
             Verify ResultSet,
             persistence context
                        |
                        v
               Integration tests
```

## 31. Practice Exercises with Hints

### Exercise 1: SELECT Missing ID

```sql
SELECT sku, display_name, unit_price
FROM catalog_product;
```

**Question:** Is this query suitable for `createNativeQuery(sql, Product.class)`?

**Hint:** No. Missing `id` and other mapped columns. Use a DTO if only a few columns are needed, or SELECT all Product columns.

### Exercise 2: Attribute Name vs. Column Name

Product has `@Column(name="display_name") private String name`.

**Task:** Which column does native SQL select? What goes into `@FieldResult(name=...)`?

**Hint:** SQL selects `display_name`; `FieldResult.name` takes `name`.

### Exercise 3: Direct Entity Mapping

**Task:** Write a query fetching ACTIVE Products with complete data.

**Hint:**

```sql
SELECT id, sku, display_name, unit_price,
       product_status, version, created_at
FROM catalog_product
WHERE product_status = ?;
```

Use `createNativeQuery(sql, Product.class)` and bind a value matching the DB type.

### Exercise 4: SQL Aliases

```sql
SELECT id AS pid, sku AS psku, ...
FROM catalog_product;
```

**Question:** Why might `Product.class` be insufficient for automatic mapping?

**Hint:** ResultSet label `pid` differs from mapped column `id`. Match aliases to the mapping or use `@SqlResultSetMapping` with `@FieldResult`.

### Exercise 5: Version

**Task:** Entity has `@Version Long version`, yet SELECT does not return `version`.

**Hint:** Unsafe/non-portable for a full managed entity. Include the real version value from the DB.

### Exercise 6: ManyToOne

SalesOrder has `Customer customer` via `customer_id`.

**Question:** Without a `customerId` field, can the `customer_id` column be omitted from the native SELECT?

**Hint:** No. The association FK remains part of the data required by the SalesOrder mapping.

### Exercise 7: Two-Table JOIN

```sql
SELECT o.*, c.*
FROM sales_order o
JOIN crm_customer c ON c.id = o.customer_id;
```

**Question:** What is the risk when mapping `SalesOrder.class`?

**Hint:** Duplicate `id` labels and other overlapping columns. If only Order is needed, SELECT Order columns. If both entities are needed, use distinct aliases and result mapping.

### Exercise 8: Scalar COUNT

**Task:** Retrieve `SELECT COUNT(*) FROM catalog_product`.

**Hint:** Do not use Product.class; read a `Number` scalar or a mapping with a defined type.

### Exercise 9: Three-Column DTO

**Task:** An API only needs Product id, sku, and price.

**Hint:** `@ConstructorResult(targetClass=ProductBrief.class, columns=...)` or manual DTO; do not hydrate a partial managed Product.

### Exercise 10: @FieldResult.name

```java
@FieldResult(name = "unit_price", column = "price_alias")
```

**Question:** What is wrong if Product's field is `price`?

**Hint:** `name` must be the persistent Java attribute `price`, not the SQL column `unit_price`.

### Exercise 11: Composite ID

OrderLineId has `orderId` and `lineNumber`.

**Question:** Is a query returning only `order_id` without `line_number` considered sufficient?

**Hint:** No; part of the primary key is missing, so entity identity cannot be determined.

### Exercise 12: Inheritance Discriminator

A SINGLE_TABLE table holds Payment, CardPayment, and BankTransferPayment.

**Question:** What extra data might a native query returning base Payment require?

**Hint:** The discriminator column and necessary subtype columns per the mapping.

### Exercise 13: Entity and Scalar

SQL returns full Product + `usage_count`.

**Task:** Which mapping should be used?

**Hint:** `@SqlResultSetMapping` with `@EntityResult` for Product and `@ColumnResult` for count. When read, each row is usually `Object[]`.

### Exercise 14: Entity Identity

Product#100 is already managed. A native query returns Product#100 again.

**Question:** Is it guaranteed to produce a second Java object?

**Hint:** No. The persistence context manages identity and may return the existing managed instance.

### Exercise 15: Refresh

Native SQL in a context returns a row newly updated by another transaction, yet the managed Product retains old fields.

**Hint:** Re-reading via a native query does not necessarily refresh existing state. Check isolation, `refresh`, or a fresh context.

### Exercise 16: N+1

A native SELECT on SalesOrder includes the FK, then loops `order.getCustomer().getEmail()`.

**Question:** Why can N+1 still happen?

**Hint:** Having the FK suffices to map the association, not to fetch the Customer entity.

### Exercise 17: Duplicate Rows

A Product has 5 OrderLines. An SQL query joining lines returns Product columns.

**Question:** How many SQL rows might the result have?

**Hint:** 5 rows for the same Product. Use DISTINCT/EXISTS or query at the appropriate grain.

### Exercise 18: Pagination

**Task:** Fetch 20 Products ordered by newest `created_at`, using ID as tie-breaker.

**Hint:** `ORDER BY p.created_at DESC, p.id DESC` and `setMaxResults(20)`. Avoid paginating on joined collection rows when wanting 20 unique Products.

### Exercise 19: Multi-Tenant

Table `catalog_product` has `tenant_id`, and a native query has no tenant predicate.

**Question:** Why is that dangerous?

**Hint:** Native mapping to Product does not automatically enforce tenant/authorization filters. Apply proper conditions and security policies.

### Exercise 20: Secondary Table

An entity has `biography` in `customer_profile`, yet SQL only selects from `customer`.

**Hint:** Mapped data may be missing. Consider an SQL JOIN/aliases or a DTO depending on requirements.

### Exercise 21: Enum Type

Database stores ProductStatus as VARCHAR, and the application binds `ProductStatus.ACTIVE` directly to native `?1`.

**Question:** Is this portable?

**Hint:** Do not assume every provider applies native enum binding identically to JPQL. Use the SQL column type or a provider-supported mapping and test against the real DB.

### Exercise 22: @NamedNativeQuery

**Task:** Define a reusable native query with aliases differing from the mapping.

**Hint:** `@NamedNativeQuery(resultSetMapping="ProductAliasMapping")` and configure `@SqlResultSetMapping` for the corresponding aliases.

### Exercise 23: Do Not Confuse DTOs with Entities

`ProductBrief` returned from `@ConstructorResult` has `Long id`.

**Question:** Does `ProductBrief` automatically become managed by JPA just because it contains an id?

**Hint:** No. It is a plain DTO, not a managed entity.

### Exercise 24: Testing resultClass Against a Real DB

**Task:** Write an integration test verifying native Product mapping.

**Hint:** Seed a fixture with full id/status/version/createdAt, commit setup, open a fresh EntityManager, execute SQL, assert fields and identity. Also test alias mappings and FK relationships.

## 32. End-of-Lesson Reference Table

| Question | Key Answer |
|---|---|
| Is Native SQL written in terms of entities or tables? | **SQL tables/columns** |
| Is JPQL written in terms of entities or tables? | **Java entities/properties** |
| Which API returns entities from native SQL? | `EntityManager.createNativeQuery(sql, Entity.class)` |
| Does ResultClass auto-fill missing columns? | **No portable guarantee** |
| What is the most important column? | **Complete primary key** |
| Is ID alone enough? | No; mapped fields, version, FK, and related metadata are also needed |
| Does @Version need attention? | Yes, for optimistic locking |
| Does LAZY @ManyToOne need the FK column? | Yes, per the association mapping |
| Can you SELECT * when joining multiple tables? | Risks name collisions; select explicit columns/aliases |
| How to handle aliases differing from mapped columns? | `@SqlResultSetMapping` + `@FieldResult` |
| What is FieldResult.name? | **Java persistent attribute name** |
| What is FieldResult.column? | **ResultSet label/alias** |
| Need multiple entities in one row? | Multiple `@EntityResult` entries with clear mapping |
| Need entity + scalar? | `@EntityResult` + `@ColumnResult` |
| Only need a few columns? | DTO/`@ConstructorResult` or scalars |
| Does @ConstructorResult create managed entities? | No if target is a plain DTO |
| Can a composite ID omit one key part? | No |
| Can inheritance require a discriminator? | Yes |
| Are native entity results managed? | Yes within an active persistence context |
| Does a native query always refresh managed instances? | No |
| Does SQL JOIN preload associations automatically? | Not by default |
| Does native COUNT definitely return Long? | No; depends on driver/provider or mapping type |
| Can pagination skew on collection JOINs? | Yes, due to multiple rows per entity |
| Does native SQL automatically enforce tenant/soft-delete? | Do not assume so |
| At what layer should tests run? | Integration tests with appropriate provider/schema/database |

**Conclusion:** When mapping **native queries to entities**, what matters most is not merely that the SQL executes, but that the ResultSet contains **complete and accurate data for JPA to construct an entity per its mapping**. Select full IDs, persistent columns, version, FKs, and embedded/inheritance metadata when needed; manage aliases carefully; use `@SqlResultSetMapping`/`@EntityResult`/`@FieldResult` when ResultSets are complex; and switch to DTOs when only a compact set of columns is needed. That way you harness native SQL's power while keeping clear boundaries between **SQL rows**, **managed entities**, and **projections** in JPA.
