# Declaring Unique Constraints and Indexes in the Mapping Model

In Java applications using **Jakarta Persistence (JPA)**, an entity may carry data rules that apply not merely to individual fields, yet to the **entire table**. For instance:

- A product's SKU must be **unique**.
- An order code only needs to be unique **within a single tenant**, not necessarily system-wide.
- A user may only be assigned **once** to the same permission group.
- Order listings are frequently filtered by `tenant_id`, `status`, and ordered by `created_at`.
- Lookups by email need low latency, while emails may follow dedicated case-normalization rules.

Two related schema tools are the **unique constraint** and the **index**:

1. A **Unique constraint** is a data integrity rule: the database rejects duplicate values on the declared key, with `NULL` handling determined by the DBMS and configuration.
2. An **Index** is a data access structure that the optimizer can leverage to reduce scan/sort work. An index can also be declared `unique`, in which case it simultaneously enforces uniqueness.

In JPA, you commonly encounter:

```java
@Column(unique = true)
```

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uq_product_sku",
        columnNames = {"sku"}
    )
)
```

and:

```java
@Table(
    indexes = @Index(
        name = "idx_product_category_price",
        columnList = "category_id, price"
    )
)
```

Though superficially similar, their **purpose, declaration level, uniqueness semantics, column ordering, and verification methods** are quite different. Adding an annotation also does not guarantee an existing database automatically gains the constraint or index: JPA metadata mainly drives **schema generation** when enabled; production schemas are typically managed through migrations.

This lesson, **"Declaring Unique Constraints and Indexes in the Mapping Model,"** belongs to the **"Metadata and Schemas"** chapter of the **Data Persistence Relational Access ORM JPA** module. It connects JPA mappings, relational schemas, SQL queries, concurrency, multi-tenancy, migrations, and testing so you understand not just **how to declare them** but also **when to choose each structure**.

## 1. Distinguishing Unique Constraints from Indexes

A `products` table:

```sql
CREATE TABLE products (
    id          BIGINT PRIMARY KEY,
    sku         VARCHAR(80) NOT NULL,
    category_id BIGINT NOT NULL,
    price       DECIMAL(15, 2) NOT NULL
);
```

We can add:

```sql
ALTER TABLE products
    ADD CONSTRAINT uq_products_sku UNIQUE (sku);

CREATE INDEX idx_products_category_price
    ON products (category_id, price);
```

These two statements solve two different problems.

### 1.1. Unique constraint: rejecting invalid data

If the table already holds:

```text
id=101, sku="BOOK-001"
```

then inserting:

```text
id=102, sku="BOOK-001"
```

must be rejected by the database if `sku` carries a unique constraint, even when writes arrive via JDBC, an SQL console, or a batch job bypassing JPA.

**A unique constraint is a business/data integrity rule enforced by the database**; it is not merely a hint to speed up reads.

### 1.2. Non-unique index: supporting access paths

An index on `(category_id, price)` can benefit:

```sql
SELECT *
FROM products
WHERE category_id = 8
  AND price >= 100
ORDER BY price;
```

It **does not forbid** two products sharing the same category and price. The optimizer decides whether to use the index based on statistics, selectivity, data volume, covering suitability, and execution cost.

### 1.3. Unique index: where both goals intersect

Some DBMSs support:

```sql
CREATE UNIQUE INDEX ux_products_sku
    ON products (sku);
```

A unique index both speeds up lookups and forbids duplicate keys. In many databases, a unique constraint is implemented using a backing unique index underneath. **However, unique constraint and unique index are not completely interchangeable terms across every DB**, especially regarding deferrability, partial/expression indexes, catalog metadata, and SQL standards.

### 1.4. Comparison table

| Criterion | Unique Constraint | Regular Index | Unique Index |
|---|---|---|---|
| Primary purpose | Data uniqueness | Query performance | Uniqueness and fast access |
| Prevents duplicate keys | Yes, per NULL semantics | No | Yes, per DB/index semantics |
| Supports single/multi columns | Yes | Yes | Yes |
| Can have its own name | Possible | Possible | Possible |
| Relies on SQL optimizer for read benefit | Not primary purpose | Yes | Yes |
| Adds INSERT/UPDATE/DELETE overhead | Yes | Yes | Yes |
| Can be expression/partial | Usually requires DB-specific solution | DB-dependent | DB-dependent |
| Typical JPA metadata | `@UniqueConstraint`, `@Column(unique=true)` | `@Index(unique=false)` | `@Index(unique=true)` |

**First rule:** if the requirement is **"no duplicate records allowed,"** model it as a reliable database data constraint. If the requirement is **"this query is slow,"** start from query plans, indexes, and measurement. Never substitute one for the other simply because both contain the word "unique."

## 2. Which Annotations Does JPA Provide?

In `jakarta.persistence`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Index;
```

Common declaration locations:

| Declaration Location | Main Scope |
|---|---|
| `@Column(unique = true)` | Uniqueness on a single mapped basic column |
| `@Table(uniqueConstraints = ...)` | One or more unique constraints on the entity's primary table |
| `@Table(indexes = ...)` | Index definitions for the primary table |
| `@SecondaryTable(uniqueConstraints=..., indexes=...)` | Constraints/indexes for a secondary table of the entity |
| `@JoinTable(uniqueConstraints=..., indexes=...)` | Constraints/indexes for a relationship join table |
| `@CollectionTable(uniqueConstraints=..., indexes=...)` | Constraints/indexes for an element collection table |
| `@Index(unique = true)` | Unique index metadata on the respective table |

These annotations are metadata for the JPA provider to **consult during schema generation**, not an online database index management API or guarantee that `ALTER TABLE` executes automatically against an existing schema.

### 2.1. Example `@Column(unique = true)`

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(
        name = "sku",
        nullable = false,
        length = 80,
        unique = true
    )
    private String sku;
}
```

`unique = true` is a concise way to declare a **unique key on column `sku`** during schema generation from metadata. It cannot turn a multi-column business key into a composite unique constraint.

### 2.2. Example `@Table(uniqueConstraints = ...)`

```java
@Entity
@Table(
    name = "products",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_products_sku",
            columnNames = {"sku"}
        )
    }
)
public class Product {
    @Id
    private Long id;

    @Column(name = "sku", nullable = false)
    private String sku;
}
```

This makes the constraint name explicit and scales to multiple columns.

### 2.3. Example `@Table(indexes = ...)`

```java
@Entity
@Table(
    name = "products",
    indexes = {
        @Index(
            name = "idx_products_category_price",
            columnList = "category_id, price"
        )
    }
)
public class Product {
    @Id
    private Long id;

    @Column(name = "category_id", nullable = false)
    private Long categoryId;

    @Column(name = "price", nullable = false)
    private BigDecimal price;
}
```

`@Index` describes **columns/index order** and optional uniqueness. It does not automatically choose the optimal index for every `WHERE`, `ORDER BY`, or `JOIN`.

## 3. A Complete Entity Combining Constraints and Indexes

Example of orders in a multi-tenant system:

```java
package example.orders;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "sales_orders",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_sales_orders_tenant_code",
            columnNames = {"tenant_id", "order_code"}
        )
    },
    indexes = {
        @Index(
            name = "idx_orders_tenant_status_created",
            columnList = "tenant_id, status, created_at DESC"
        ),
        @Index(
            name = "idx_orders_customer_created",
            columnList = "customer_id, created_at DESC"
        )
    }
)
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            length = 64, updatable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false,
            length = 50)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false
    )
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false,
            length = 24)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 16, scale = 2)
    private BigDecimal totalAmount;

    @Version
    private Long version;

    protected SalesOrder() {}

    public SalesOrder(
            String tenantId,
            String orderCode,
            Customer customer,
            Instant createdAt,
            BigDecimal totalAmount) {
        this.tenantId = tenantId;
        this.orderCode = orderCode;
        this.customer = customer;
        this.createdAt = createdAt;
        this.totalAmount = totalAmount;
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
}
```

Assume `Customer` is an entity with `@Id` and `OrderStatus` is its enum:

```java
public enum OrderStatus {
    DRAFT, PAID, SHIPPED, CANCELLED
}
```

### 3.1. Three independent requirements in one mapping

1. **`uq_sales_orders_tenant_code`**: tenant A and tenant B may both use `SO-001`, yet within the same tenant no two orders may share a code.
2. **`idx_orders_tenant_status_created`**: supports an access pattern filtering by tenant/status and browsing newest `created_at` first.
3. **`idx_orders_customer_created`**: supports a customer's order history.

### 3.2. Conceptual corresponding SQL schema

```sql
CREATE TABLE sales_orders (
    id           BIGINT PRIMARY KEY,
    tenant_id    VARCHAR(64) NOT NULL,
    order_code   VARCHAR(50) NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(24) NOT NULL,
    created_at   TIMESTAMP NOT NULL,
    total_amount DECIMAL(16, 2) NOT NULL,
    version      BIGINT NOT NULL,
    CONSTRAINT uq_sales_orders_tenant_code
        UNIQUE (tenant_id, order_code),
    CONSTRAINT fk_sales_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE INDEX idx_orders_tenant_status_created
    ON sales_orders (tenant_id, status, created_at DESC);

CREATE INDEX idx_orders_customer_created
    ON sales_orders (customer_id, created_at DESC);
```

This is **illustrative** SQL, not guaranteed verbatim output across every JPA provider or dialect. Generation strategy, FK names, `DESC` handling, quoting, schemas, and column types depend on the target database.

### 3.3. Metadata expresses intent; migrations execute reality

If production already has table `sales_orders` under DBA/DevOps-managed migrations, adding `@Index` does not automatically create the index upon deployment in every configuration. Pair it with an actual migration and verify the DB catalog and query plan.

## 4. `@UniqueConstraint`: Components and Scope

`@UniqueConstraint` has primary attributes:

```java
@UniqueConstraint(
    name = "uq_example",
    columnNames = {"column_a", "column_b"}
)
```

### 4.1. `columnNames` uses **database column names**

Suppose:

```java
@Column(name = "order_code")
private String orderCode;
```

then the constraint uses:

```java
columnNames = {"order_code"}
```

not:

```java
columnNames = {"orderCode"}
```

unless the physical column name is genuinely `orderCode`. This is an easy mistake when mixing `camelCase` Java properties with `snake_case` SQL columns.

### 4.2. Constraint names

`name` helps:

- Distinguish constraints in the schema.
- Write clear migrations.
- Diagnose database violations.
- Map constraint names to application error codes.
- Avoid provider-generated names that are hard to read or shift across builds.

Names must fit the DB's identifier length, quoting, and case-folding rules. No single maximum identifier length applies across all RDBMSs.

### 4.3. Declaring multiple unique constraints

```java
@Table(
    name = "products",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_products_sku",
            columnNames = {"sku"}
        ),
        @UniqueConstraint(
            name = "uq_products_tenant_external",
            columnNames = {"tenant_id", "external_id"}
        )
    }
)
```

These two constraints **differ** from a single four-column unique constraint. Each enforces an independent rule.

### 4.4. Columns can be foreign keys

Example:

```java
@ManyToOne
@JoinColumn(name = "warehouse_id")
private Warehouse warehouse;
```

Composite uniqueness:

```java
@UniqueConstraint(
    name = "uq_bin_warehouse_code",
    columnNames = {"warehouse_id", "bin_code"}
)
```

ensures a unique `bin_code` per warehouse. `warehouse_id` is the DB join column name, not the Java property `warehouse`.

### 4.5. No WHERE condition inside `@UniqueConstraint`

`@UniqueConstraint` **lacks** any attribute such as:

```java
where = "deleted_at is null"
```

Thus partial unique constraints for soft deletes cannot be expressed using standard JPA annotations alone. This will be analyzed separately.

## 5. `@Column(unique = true)`: When to Use It?

`@Column(unique = true)` is shorthand for uniqueness on **a single mapped column** during JPA schema generation.

Example:

```java
@Column(
    name = "email",
    nullable = false,
    unique = true,
    length = 254
)
private String email;
```

### 5.1. Limitations

- Applies only to an individual column, never a multi-column combination.
- Does not let you name the unique constraint directly inside `@Column`.
- In multi-tenancy, email often needs uniqueness per `(tenant_id, email)` rather than table-wide.
- Cannot express uniqueness on `lower(email)` or filter `deleted_at IS NULL`.
- Only drives schema DDL per the provider; never retroactively validates existing duplicate rows.

### 5.2. When `@Table(uniqueConstraints)` is clearer

When you want a stable constraint name:

```java
@Table(
    name = "users",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_users_email",
        columnNames = "email"
    )
)
```

is usually easier to coordinate with migrations and exception mapping.

### 5.3. Avoid declaring uniqueness twice unintentionally

Avoid:

```java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uq_users_email",
        columnNames = "email"
    )
)
public class UserAccount {
    @Column(unique = true)
    private String email;
}
```

Declaring both for the same goal can cause schema generation to create or attempt duplicate constraints/indexes depending on provider and dialect, complicating schema management. **Pick one style consistently**.

### 5.4. `nullable = false` differs from `unique = true`

`nullable = false` expresses non-nullability during schema generation. `unique = true` protects key uniqueness. Both may be needed, yet neither replaces the other.

## 6. Composite Unique Constraints: Multi-Column Business Keys

A classic example is **a product SKU unique only within a store**:

```java
@Entity
@Table(
    name = "store_products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_store_products_store_sku",
        columnNames = {"store_id", "sku"}
    )
)
public class StoreProduct {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "store_id", nullable = false)
    private Store store;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;
}
```

Dataset:

| store_id | sku | Outcome |
|---:|---|---|
| 10 | `A-100` | Valid |
| 10 | `A-200` | Valid |
| 20 | `A-100` | Valid |
| 10 | `A-100` | **Rejected** |

### 6.1. Two single-column uniques do not replace a composite unique

Wrong when only the pair should be unique:

```java
@Column(name = "store_id", unique = true)
private Long storeId;

@Column(name = "sku", unique = true)
private String sku;
```

Two separate single-column unique constraints **forbid** a store from carrying multiple SKUs and forbid reusing an SKU across stores—completely defeating the requirement.

### 6.2. A unique constraint does not have to be the primary key

`@Id` may be a surrogate `Long id` while `(store_id, sku)` serves as the unique business key. Choosing a surrogate key vs composite primary key is a separate mapping decision from adding a unique constraint.

`@EmbeddedId`, `@IdClass`, or `@NaturalId` (Hibernate-specific) do not eliminate the need to synchronize database uniqueness in migrations.

### 6.3. Composite uniqueness needs a clear NULL policy

If either column is nullable, databases may permit multiple rows containing `NULL` per their unique semantics. If both columns are mandatory for the business key, declare `nullable = false` in mappings **and** `NOT NULL` in DB migrations.

## 7. Multi-Tenant Uniqueness: Avoiding Unintended Global Uniqueness

A system serving multiple organizations:

```text
Tenant A: email "staff@example.com"
Tenant B: email "staff@example.com"
```

If email only needs to be unique **within each tenant**, writing:

```java
@Column(name = "email", unique = true)
private String email;
```

creates an overly restrictive constraint: it prevents tenant B from using an address already present in tenant A.

Proper design:

```java
@Entity
@Table(
    name = "tenant_users",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_tenant_users_tenant_email",
        columnNames = {"tenant_id", "email"}
    )
)
public class TenantUser {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "email", nullable = false)
    private String email;
}
```

### 7.1. Data constraints are not authorization

`UNIQUE(tenant_id, email)` does not prevent a tenant A user from viewing or editing tenant B's rows. Repositories, queries, and services must explicitly scope by the authenticated tenant:

```java
Optional<TenantUser> findByTenantIdAndId(
    String tenantId, Long id);
```

### 7.2. With schema-per-tenant or database-per-tenant

When each tenant has its own schema/table, a single-column unique email per table corresponds to "unique per tenant." In a shared table, the tenant discriminator must sit inside the composite unique key. Base the design on the **actual physical data layout**.

### 7.3. Indexes must also reflect tenant access patterns

Most queries in shared-table multi-tenancy include:

```sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
```

An index on `(tenant_id, status, created_at DESC)` is usually a better candidate than indexing `status` alone, though it must be measured against real data and the DB optimizer.

## 8. `@Index`: Components and Purpose

Annotation:

```java
@Index(
    name = "idx_orders_status_created",
    columnList = "status, created_at DESC",
    unique = false
)
```

Attributes:

| Attribute | Role |
|---|---|
| `name` | Desired index name in schema |
| `columnList` | Ordered list of **database column names**, optionally with `ASC`/`DESC` |
| `unique` | If true, declares a unique index; defaults to false |

### 8.1. `columnList` is not Java property names

If the entity defines:

```java
@Column(name = "created_at")
private Instant createdAt;
```

then use:

```java
columnList = "created_at DESC"
```

not `createdAt DESC`, unless the physical column is actually named `createdAt`.

### 8.2. Column list order matters

```java
@Index(columnList = "tenant_id, status, created_at DESC")
```

is not inherently equivalent to:

```java
@Index(columnList = "created_at DESC, status, tenant_id")
```

A composite B-tree index typically relies on leading column ordering to support specific predicates and sort orders. Databases have variations like skip scans or bitmap index merges, so never treat "leftmost prefix only" as a rigid universal law across every engine.

### 8.3. ASC/DESC ordering

JPA lets you specify ascending/descending direction in `columnList` using annotation syntax. Actual DDL output and performance impact depend on the dialect, index type, and database; some engines scan indexes backward cleanly or handle mixed `ASC`/`DESC` differently.

### 8.4. `unique = true`

```java
@Index(
    name = "ux_users_login_name",
    columnList = "login_name",
    unique = true
)
```

defines a **unique index** when schema generation supports it. When the primary goal is business data integrity, declare an appropriate unique constraint and add supplemental indexes only when query plans actually need them. Never add both `@UniqueConstraint` and an identical `@Index(unique = true)` creating redundant structures.

### 8.5. Indexes do not force the optimizer

Having an index does not force every matching query to use it. The optimizer may pick a full scan on small tables, unselective predicates, or when index scans incur excessive random I/O.

## 9. Choosing Column Order in Composite Indexes

Suppose an API runs:

```sql
SELECT id, order_code, created_at
FROM sales_orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

A candidate:

```sql
CREATE INDEX idx_orders_tenant_status_created
    ON sales_orders (tenant_id, status, created_at DESC);
```

This column order makes sense because:

1. `tenant_id` is an equality predicate narrowing to one tenant.
2. `status` is an equality predicate for the listing.
3. `created_at` supports range/ordering once leading columns are fixed.

### 9.1. Different queries may need different indexes

```sql
SELECT *
FROM sales_orders
WHERE tenant_id = ?
ORDER BY created_at DESC
LIMIT 50;
```

Index `(tenant_id, status, created_at DESC)` may be **suboptimal** for a query that omits `status`, because rows remain grouped by `status`. Another candidate:

```sql
CREATE INDEX idx_orders_tenant_created
    ON sales_orders (tenant_id, created_at DESC);
```

### 9.2. Do not add an index for every query

Every index consumes disk/RAM and adds `INSERT`/`UPDATE`/`DELETE`, WAL/redo, and maintenance overhead. Select an index set guided by real workload metrics rather than adding an index for every column seen in a `WHERE` clause.

### 9.3. Equality, range, and sorting

A common B-tree guideline places equality columns first, then range/order columns. Yet **selectivity, cardinality, clustering, covering, and optimizer behavior** also matter. Treat this as a heuristic rather than an identical rule across PostgreSQL, MySQL, Oracle, and SQL Server.

### 9.4. `@Index` does not fix deep offset pagination

Even with a great index, `OFFSET 100000` still forces scanning and discarding rows. Keyset pagination over `(created_at, id)` with deterministic ordering suits large datasets better; candidate indexes must align with the seek condition. That belongs to query design, not annotations alone.

## 10. Indexes for Foreign Keys and JOIN Queries

A relationship:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

typically creates foreign key column `customer_id`. However:

> **Declaring `@ManyToOne` or `@JoinColumn` is not a portable guarantee that the database has created an index on the foreign key column.**

Each RDBMS has its own rules regarding automatic indexes for PK, UNIQUE, and FK columns. Some engines require or maintain FK indexes, whereas others do not automatically create an index on child FK columns.

### 10.1. Declare the index on the FK-owning table

```java
@Entity
@Table(
    name = "sales_orders",
    indexes = @Index(
        name = "idx_orders_customer",
        columnList = "customer_id"
    )
)
public class SalesOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;
}
```

Declare the index on **table `sales_orders` holding `customer_id`**, not on `Customer` just because Java navigates from one to the other.

### 10.2. When is an FK index useful?

For example:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = ?;
```

or:

```sql
SELECT o.*
FROM customers c
JOIN sales_orders o
    ON o.customer_id = c.id
WHERE c.id = ?;
```

On large datasets, an index on the child FK avoids scanning child rows. It also assists DB referential checks when deleting or updating parent rows, depending on engine implementation.

### 10.3. Do not reflexively add a single-column FK index if a composite index already covers it

If you already have:

```sql
CREATE INDEX idx_orders_customer_created
    ON sales_orders (customer_id, created_at DESC);
```

adding a separate `(customer_id)` index significantly duplicates functionality for leading-column lookups. Check query plans, index stats, and write overhead before keeping both.

### 10.4. FK constraint vs FK index

A foreign key:

```sql
FOREIGN KEY (customer_id)
    REFERENCES customers(id)
```

protects referential integrity. An index:

```sql
CREATE INDEX idx_orders_customer
    ON sales_orders(customer_id);
```

accelerates access. An index does not enforce referential integrity; a foreign key does not guarantee an optimal access path in every DBMS.

## 11. `@JoinColumn(unique = true)` and One-to-One Relationships

`@Column` is not alone in having `unique`: `@JoinColumn` has it too:

```java
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "profile_id",
    unique = true
)
private UserProfile profile;
```

Setting `unique` on a join column ensures **no two rows in the owning table reference the same target row** when schema generation runs.

### 11.1. Example

```java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(
        name = "profile_id",
        unique = true
    )
    private UserProfile profile;
}
```

Conceptual DDL:

```sql
ALTER TABLE accounts
    ADD CONSTRAINT uq_accounts_profile
    UNIQUE (profile_id);
```

Using `@OneToOne` in Java does not guarantee every existing production schema enforces a unique constraint. Inspect database metadata.

### 11.2. Putting unique on `@ManyToOne`

```java
@ManyToOne
@JoinColumn(name = "department_id", unique = true)
private Department department;
```

A unique FK prevents **multiple employees from referencing the same `department_id`**. That contradicts many-to-one intent and is a frequent mapping bug.

### 11.3. Naming an FK unique constraint explicitly

If an explicit constraint name is desired, declare it on the owning table:

```java
@Table(
    name = "accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_accounts_profile_id",
        columnNames = {"profile_id"}
    )
)
```

and avoid simultaneously setting `@JoinColumn(unique = true)` without reason. Stick to one metadata source.

### 11.4. Shared primary key one-to-one

With `@MapsId`, the association shares the dependent entity's primary key, so uniqueness is already enforced by the PK. Do not add a redundant unique constraint/index on that PK unnecessarily; verify mappings and migrations.

## 12. Unique Constraints and Indexes on `@JoinTable`

Many-to-many relationships normally use a join table:

```text
users (id)
   |
   v
user_roles (user_id, role_id)
   ^
   |
roles (id)
```

A typical requirement: **a user cannot hold duplicate links to the same role**.

### 12.1. Mapping

```java
@Entity
@Table(name = "users")
public class UserAccount {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "user_roles",
        joinColumns = @JoinColumn(
            name = "user_id",
            referencedColumnName = "id"
        ),
        inverseJoinColumns = @JoinColumn(
            name = "role_id",
            referencedColumnName = "id"
        ),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_user_roles_pair",
            columnNames = {"user_id", "role_id"}
        ),
        indexes = {
            @Index(
                name = "idx_user_roles_role_user",
                columnList = "role_id, user_id"
            )
        }
    )
    private Set<Role> roles = new HashSet<>();
}
```

`Role` is a separate entity with its own primary key. Table `user_roles` holds both FKs; the unique constraint belongs on **the join table itself**, not `@Table(name="users")`.

### 12.2. Conceptual DDL

```sql
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    CONSTRAINT fk_user_roles_user
        FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_user_roles_role
        FOREIGN KEY (role_id) REFERENCES roles(id),
    CONSTRAINT uq_user_roles_pair
        UNIQUE (user_id, role_id)
);

CREATE INDEX idx_user_roles_role_user
    ON user_roles (role_id, user_id);
```

If `PRIMARY KEY(user_id, role_id)` is chosen in the migration, the pair is already unique without needing a separate identical unique constraint. Align JPA mappings and schema design.

### 12.3. Why add a reverse-direction index?

A unique index on `(user_id, role_id)` supports looking up a user's roles. Yet querying "which users have role X?" filters on `role_id=?`; an index on `(role_id, user_id)` accelerates the reverse direction. Weigh against workload.

### 12.4. Java `Set` does not replace database uniqueness

`Set<Role>` prevents duplicates via Java `equals`/`hashCode` inside a single in-memory collection, yet fails to replace a DB unique constraint:

- Two concurrent transactions can insert the same link.
- Native SQL/JDBC writers bypass Java `Set`.
- JPA entity identity and domain equality may not match the business key.

If "each link exists at most once" is a data invariant, enforce it in the database.

### 12.5. When the join table becomes its own entity

If the link needs attributes like `assignedAt`, `grantedBy`, or `expiresAt`, model `UserRoleGrant` as a dedicated entity with `@ManyToOne` to `User` and `Role`, plus `@Table(uniqueConstraints = ...)`. That enables richer multi-column constraints like `tenant_id`, `source`, `role_id` matching business semantics.

## 13. Unique Constraints and Indexes on `@CollectionTable`

With `@ElementCollection`, values live in a separate **collection table**.

Example of a product with tags:

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "product_tags",
        joinColumns = @JoinColumn(name = "product_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_product_tags_product_tag",
            columnNames = {"product_id", "tag"}
        ),
        indexes = @Index(
            name = "idx_product_tags_tag_product",
            columnList = "tag, product_id"
        )
    )
    @Column(name = "tag", nullable = false, length = 80)
    private Set<String> tags = new HashSet<>();
}
```

### 13.1. Conceptual DDL

```sql
CREATE TABLE product_tags (
    product_id BIGINT NOT NULL,
    tag VARCHAR(80) NOT NULL,
    CONSTRAINT fk_product_tags_product
        FOREIGN KEY (product_id) REFERENCES products(id),
    CONSTRAINT uq_product_tags_product_tag
        UNIQUE (product_id, tag)
);

CREATE INDEX idx_product_tags_tag_product
    ON product_tags (tag, product_id);
```

### 13.2. Two distinct queries

Fetch tags of a product:

```sql
SELECT tag FROM product_tags
WHERE product_id = ?;
```

Find products carrying a tag:

```sql
SELECT product_id FROM product_tags
WHERE tag = ?;
```

Unique `(product_id, tag)` supports the first query; index `(tag, product_id)` supports the second.

### 13.3. Collection uniqueness and duplicate data

Just like an entity association `Set`, a Java `Set` cannot protect the database from duplicate rows introduced by concurrent transactions or direct SQL. Unique constraints create an independent integrity boundary.

### 13.4. `List` and `@OrderColumn`

When using `List` with `@OrderColumn(name="position")`, a `UNIQUE(owner_id, position)` constraint might seem natural. Yet reordering often emits multiple intermediate `UPDATE`s that temporarily collide under strict unique checks if the provider does not reorder SQL statements safely. Never add a unique position constraint without testing real insert/remove/reorder/flush sequences on your target provider and DB.

## 14. Unique Constraints and Indexes on `@SecondaryTable`

One entity can span **multiple tables**:

```java
@Entity
@Table(name = "customer_accounts")
@SecondaryTable(
    name = "customer_profiles",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "customer_id",
        referencedColumnName = "id"
    ),
    uniqueConstraints = @UniqueConstraint(
        name = "uq_customer_profiles_external_ref",
        columnNames = {"external_ref"}
    ),
    indexes = @Index(
        name = "idx_customer_profiles_country",
        columnList = "country_code"
    )
)
public class CustomerAccount {

    @Id
    private Long id;

    @Column(
        name = "external_ref",
        table = "customer_profiles"
    )
    private String externalRef;

    @Column(
        name = "country_code",
        table = "customer_profiles"
    )
    private String countryCode;
}
```

Here:

- `@Table` describes primary table `customer_accounts`.
- `@SecondaryTable` describes auxiliary table `customer_profiles`.
- Each unique constraint/index is declared on **the table actually holding those columns**.
- `@Column(table = "customer_profiles")` maps fields onto the secondary table.

### 14.1. Placing metadata on the wrong table

Writing:

```java
@Table(indexes = @Index(columnList = "country_code"))
```

when `country_code` lives only in `customer_profiles` causes schema generation errors or invalid DDL. Metadata must match **the exact physical table**.

### 14.2. Uniqueness on secondary-table columns

A unique constraint on `external_ref` in the secondary table enforces uniqueness **across all of `customer_profiles`**. If tenant-scoped uniqueness is needed, the secondary table must carry its own `tenant_id` discriminator or use another data/index design; a single-table constraint cannot reference `tenant_id` in the primary table.

### 14.3. Primary key join already enforces uniqueness

`customer_profiles.customer_id` may simultaneously serve as the secondary table's PK under shared-PK mapping. Do not add a duplicate unique constraint over that PK if the schema already enforces PK uniqueness.

## 15. `@MappedSuperclass` and Inheritance Strategies: Where Do Indexes Live?

`@MappedSuperclass` shares field mappings across subclasses yet **has no table of its own**.

```java
@MappedSuperclass
public abstract class TenantOwnedEntity {
    @Column(name = "tenant_id", nullable = false)
    protected String tenantId;
}

@Entity
@Table(
    name = "sales_orders",
    indexes = @Index(
        name = "idx_sales_orders_tenant",
        columnList = "tenant_id"
    )
)
public class SalesOrder extends TenantOwnedEntity {
    @Id
    private Long id;
}
```

The index attaches to **concrete table `sales_orders`**, because there is no `tenant_owned_entity` table to index.

### 15.1. `SINGLE_TABLE`

With:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment { /* ... */ }
```

subclasses share one table. A unique constraint on a field present in only one subtype affects **the entire shared table**, including rows of sibling subtypes. When subtype-specific columns are nullable, unique/`NULL` semantics demand extra care.

A rule such as "card token unique only for `CardPayment`" often requires subtype discriminator columns, partial unique indexes, or a different design—portable table-level annotations may fall short.

### 15.2. `JOINED`

In `JOINED` inheritance, columns are split between the root table and subclass tables. A single `@UniqueConstraint` on `@Table` cannot span columns across two separate tables. Place constraints on **the table holding the business key columns**, or redesign invariants/migrations.

### 15.3. `TABLE_PER_CLASS`

Each concrete entity class gets its own table; a unique constraint on each table **does not prevent duplicates across sibling tables** if a business key must be globally unique across the hierarchy.

### 15.4. Never assume inheritance changes preserve DDL locations

Changing strategies shifts index and constraint DDL dramatically even if the Java hierarchy looks similar. Audit physical tables, nullability, and index coverage before altering strategies.

## 16. Embedded Fields, Attribute Overrides, and Column Names

An `@Embeddable` reused across entities with overridden column names:

```java
@Embeddable
public class Address {
    private String countryCode;
    private String postalCode;
}

@Entity
@Table(
    name = "customers",
    indexes = @Index(
        name = "idx_customers_country_postal",
        columnList = "billing_country, billing_postal"
    )
)
public class Customer {

    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "billing_country")
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal")
        )
    })
    private Address billingAddress;
}
```

### 16.1. Constraints/indexes use post-override column names

Use `columnList = "billing_country, billing_postal"`, not Java path `billingAddress.countryCode`. Schema generation and the database see the effective column names resulting from `@AttributeOverride`.

### 16.2. Avoid relying on unstable implicit names

When mappings depend on Hibernate implicit/physical naming strategies, effective column names may be transformed. For critical constraints and indexes, declare `@Column(name=...)` and `@JoinColumn(name=...)` explicitly aligned with migrations to avoid drift.

### 16.3. Quoted identifiers

Quoted uppercase column names, spaces, or reserved words require dialect-specific quoting. Do not mix Java field `order` with DB column `"Order"` without inspecting generated DDL. Prefer unquoted `snake_case` and avoid reserved words for stronger portability.

## 17. `NULL` in Unique Constraints: A Common Source of Bugs

Suppose a table has:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    recovery_email VARCHAR(254),
    CONSTRAINT uq_users_recovery_email
        UNIQUE (recovery_email)
);
```

Values:

```text
user #1 recovery_email = NULL
user #2 recovery_email = NULL
```

In many RDBMSs, unique constraints **allow multiple NULLs** because `NULL` is treated differently from ordinary values. However, **not every database or unique index option handles `NULL` identically**.

### 17.1. No single portable NULL policy via `@UniqueConstraint` alone

`@UniqueConstraint(columnNames={"recovery_email"})` cannot specify:

- `NULLS NOT DISTINCT`.
- DB-specific NULLs-equal rules.
- Expressions normalizing `NULL`.
- Partial predicates restricting checks to non-null rows.

If the domain demands "at most one NULL" or "`NULL` treated as a distinct unique value," use DB-specific DDL/design and test on the target engine.

### 17.2. Composite uniqueness with nullable columns

`UNIQUE(tenant_id, external_ref)` can allow multiple rows per tenant having `external_ref=NULL` in engines permitting multiple NULLs. If `external_ref` must be mandatory, add `NOT NULL`. If optional, verify that allowance matches business intent.

### 17.3. Empty strings differ from NULL

Some RDBMSs treat empty strings differently from `NULL`, while certain engines treat empty strings as `NULL` in specific types. Uniqueness therefore depends on the DB and normalization policy. Bean Validation `@NotBlank` blocks empty input on JPA/API paths, yet DB `CHECK`/`NOT NULL` remain essential when invariants matter.

### 17.4. Case sensitivity and collation semantics

For `email`:

```text
Alice@Example.com
alice@example.com
```

whether both collide depends on collation, column data type, expression indexes, and normalization. `@UniqueConstraint` alone does not enforce uniform case folding across databases.

## 18. Case-Insensitive Unique Emails

A very common business requirement:

> `User@Example.com` and `user@example.com` represent the same email identifier in the system.

If the database uses a case-sensitive collation on `email`, a plain unique constraint permits both strings. Either a normalization policy or a DB-specific unique structure is needed.

### 18.1. Approach A: persist a normalized business key

Entity:

```java
@Entity
@Table(
    name = "users",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_users_email_normalized",
        columnNames = "email_normalized"
    )
)
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "email_display", nullable = false)
    private String emailDisplay;

    @Column(name = "email_normalized", nullable = false)
    private String emailNormalized;
}
```

The application applies a **business-defined normalization function** and stores `email_normalized`, letting a standard unique constraint enforce uniqueness on an ordinary column.

**Note:** real-world email normalization involves more than calling `toLowerCase()`; define Unicode/canonicalization policies, domain rules, local-part semantics, and product requirements before normalizing account identifiers.

### 18.2. Approach B: expression unique index in the DB

PostgreSQL example:

```sql
CREATE UNIQUE INDEX ux_users_email_lower
    ON users (lower(email));
```

This index cannot be portably expressed as:

```java
@Index(columnList = "lower(email)", unique = true)
```

because standard JPA `@Index.columnList` targets **column names** and sort orders, not arbitrary SQL expressions. Do not assume providers emit valid expression DDL across dialects.

### 18.3. Approach C: DB-specific types or collations

Some databases provide case-insensitive collations or specialized types. These can pair with JPA mappings via DB-specific migrations, provided you test migration and collation behavior carefully.

### 18.4. Tenant-scoped email uniqueness

When email is unique per tenant, use:

```sql
CREATE UNIQUE INDEX ux_users_tenant_email_lower
    ON users (tenant_id, lower(email));
```

instead of table-wide uniqueness. Authorization and identity resolution remain application responsibilities.

## 19. Soft Delete: "Unique Only While Active"

Suppose products have:

```text
id
tenant_id
sku
deleted_at
```

Requirements:

- A tenant cannot have two **active** products with the same SKU.
- Once the old product is soft deleted, the tenant may create a new product reusing that SKU.
- Soft-deleted rows remain stored for auditing.

### 19.1. A standard unique constraint fails the requirement

```sql
UNIQUE (tenant_id, sku)
```

blocks reusing the SKU **even after soft deletion**, because the deleted row still sits in the table.

### 19.2. Adding `deleted_at` to the unique key can still fail

```sql
UNIQUE (tenant_id, sku, deleted_at)
```

looks plausible, yet on databases allowing multiple `NULL`s in unique keys, two active rows both having `deleted_at=NULL` **can still coexist**. Appending a nullable column to a unique key does not enforce "active only."

### 19.3. Partial unique index

In PostgreSQL:

```sql
CREATE UNIQUE INDEX ux_products_active_tenant_sku
    ON products (tenant_id, sku)
    WHERE deleted_at IS NULL;
```

Meaning: only active rows (`deleted_at IS NULL`) participate in uniqueness enforcement. Soft-deleted rows stay preserved without blocking new SKUs.

### 19.4. JPA has no standard annotation for partial indexes

Neither `@Index` nor `@UniqueConstraint` supports a `where` predicate. Put this DDL into **Flyway/Liquibase/SQL migrations** and verify the physical schema.

### 19.5. Concurrency control still matters

Two transactions concurrently soft-deleting and recreating the same SKU can race; the partial unique index acts as the final DB integrity guard. Services must still map constraint violations, roll back rejected transactions, and enforce status/tenant authorization.

### 19.6. RDBMSs lacking identical partial index syntax

Mechanisms vary across engines: generated/computed columns, functional indexes, filtered indexes, separate active tables, or different domain models. Never copy PostgreSQL SQL verbatim to MySQL, Oracle, or SQL Server expecting identical execution.

## 20. Expression, Partial, Covering, and Full-Text Indexes

Not every modern index feature has a JPA annotation equivalent.

### 20.1. Function/expression indexes

```sql
CREATE INDEX idx_users_lower_name
    ON users (lower(display_name));
```

Useful for queries matching `lower(display_name)`, provided the optimizer recognizes the exact expression.

### 20.2. Partial/filtered indexes

```sql
CREATE INDEX idx_orders_paid_recent
    ON sales_orders (tenant_id, created_at DESC)
    WHERE status = 'PAID';
```

Indexes only matching rows, shrinking index size when `PAID` is a small fraction of data. Query predicates and planner statistics must align for the index to be chosen.

### 20.3. Covering / `INCLUDE` indexes

PostgreSQL example:

```sql
CREATE INDEX idx_orders_tenant_created_include
    ON sales_orders (tenant_id, created_at DESC)
    INCLUDE (order_code, status);
```

`INCLUDE` stores payload columns so eligible queries can satisfy reads directly from the index, though index-only scans still depend on visibility maps, planner costs, and DB structure. Standard JPA `@Index` has no portable `includeColumns` option.

### 20.4. Full-text, spatial, and JSON indexes

Full-text search, spatial coordinates, JSONB, and specialized access methods (GIN, GiST, trigram, full-text catalogs) depend on engine-specific operators and index types beyond JPA `@Index(columnList=...)`.

### 20.5. When SQL migrations are required

For partial, expression, or covering indexes:

1. Define the business or query requirement.
2. Author a DB-specific migration.
3. Document the index on the entity/repository if helpful for readers.
4. Verify the live schema catalog and `EXPLAIN` plan.
5. Add integration tests or environment schema assertions.

**Do not invent nonexistent JPA attributes or stuff arbitrary SQL expressions into `columnList` claiming it is portable.**

## 21. Unique Constraints Protect Concurrency; Pre-Checks Are Not Enough

A service may check:

```java
if (productRepository.existsByTenantIdAndSku(
        tenantId, request.sku())) {
    throw new DuplicateSkuException();
}
```

Followed by:

```java
Product product = ...;
productRepository.save(product);
```

Yet two concurrent transactions can both observe "does not exist."

### 21.1. Race timeline

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database

    A->>DB: SELECT exists tenant=T,sku=S
    DB-->>A: false
    B->>DB: SELECT exists tenant=T,sku=S
    DB-->>B: false
    A->>DB: INSERT tenant=T,sku=S
    DB-->>A: accepted
    A->>DB: COMMIT
    DB-->>A: committed
    B->>DB: INSERT tenant=T,sku=S
    DB-->>B: duplicate constraint error
    B->>DB: ROLLBACK
```

Depending on locking and constraint deferrability, B may block until A commits or fail at statement/commit time. The required integrity guarantee remains: **never commit two active rows with the same unique key**.

### 21.2. Why both layers remain valuable

**Application pre-check:** improves UX and catches already-known duplicates early.

**Database unique constraint:** stops races and protects against all writers, including those outside the service.

Never treat an application pre-check as a substitute for a DB unique constraint.

### 21.3. After a unique violation

When the DB/provider throws a persistence or constraint error inside a transaction, **roll back the unit of work**. Never swallow the exception and attempt to continue committing inside the damaged `EntityManager` or persistence context.

### 21.4. Uniqueness does not automatically implement "upsert"

If the operation intends "create if absent, reuse if present," design an idempotent API or explicit upsert flow. A unique constraint only **blocks duplicate commits**—it cannot decide whether to update the existing row or return an error.

### 21.5. Risks with `ON CONFLICT DO NOTHING`

In PostgreSQL:

```sql
INSERT INTO products (tenant_id, sku, name)
VALUES (?, ?, ?)
ON CONFLICT (tenant_id, sku) DO NOTHING;
```

is dialect-specific native SQL. When insertion is skipped, the application must define exact semantics: skip silently, fetch existing row, report idempotent success, or fail? It does not replace authorization, version checks, or lost-update protection.

## 22. Two Different `ConstraintViolationException` Classes

When a database unique constraint fails, a Hibernate application may throw:

```java
org.hibernate.exception.ConstraintViolationException
```

Whereas Bean Validation failures throw:

```java
jakarta.validation.ConstraintViolationException
```

| Exception | Source | Characteristic Details |
|---|---|---|
| Jakarta Validation | `@NotBlank`, `@Positive`, `@Size`, custom validators | `getConstraintViolations()` |
| Hibernate JDBC/database | Unique/FK/CHECK/NOT NULL SQL constraint | Constraint name / `SQLException` |

### 22.1. When using Spring

Spring ORM/Data JPA commonly translates DB failures into:

```java
org.springframework.dao.DataIntegrityViolationException
```

Yet the exact outer exception depends on where flush occurs (repository call, `flush`, `commit`) and the provider/transaction manager. Never assume a single catch block catches every duplicate error without checking translation behavior.

### 22.2. Building safe error mapping

Applications can map a **reliably identified constraint name**:

```text
uq_sales_orders_tenant_code
    -> ORDER_CODE_ALREADY_EXISTS
```

Returning HTTP 409 where appropriate:

```json
{
  "code": "ORDER_CODE_ALREADY_EXISTS",
  "message": "Order code is already used within this organization"
}
```

Never expose raw database error messages, SQL statements, internal identifiers, or stack traces to clients.

### 22.3. Do not map every data integrity failure to duplicate key

`DataIntegrityViolationException` can stem from:

- Unique violation.
- Foreign key violation.
- Check constraint violation.
- Not-null violation.
- Data truncation or conversion failure (driver-dependent).

If the specific constraint or SQLState cannot be positively identified, return an appropriate generic error and log safely server-side. Never mislead users with "SKU already exists" when the real error is an invalid customer ID.

### 22.4. Stable names simplify support and debugging

Using consistent names like `uq_sales_orders_tenant_code` in both mappings and migrations gives DB catalogs and error handlers a dependable identifier. Always check **actual physical names** in the catalog since databases impose length limits, case folding, and quoting rules.

## 23. When Are Unique Constraints and Indexes Created?

JPA metadata does not execute DDL on every persist call. Constraint and index creation belongs to **schema generation** configured for the persistence unit or framework.

Conceptual dev configuration:

```properties
jakarta.persistence.schema-generation.database.action=create
```

Exact property names and actions depend on the JPA version, provider, and bootstrap setup. In Spring Boot:

```properties
spring.jpa.properties.jakarta.persistence.schema-generation.database.action=create
```

merely forwards the property to the provider—it is not a recommendation to enable DDL generation in production.

### 23.1. Hibernate `hbm2ddl.auto`

Familiar settings:

```properties
hibernate.hbm2ddl.auto=validate
```

or:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

`validate` verifies selected schema mapping aspects, **yet should never be mistaken for a complete verifier confirming all unique constraints and indexes exist and match annotations**. Maintain dedicated schema/catalog checks.

### 23.2. Why not enable `update` indiscriminately?

Provider-specific auto schema updates are unsafe as production migration tooling for:

- Backfilling or deduplicating legacy data.
- Zero-downtime constraint/index renames.
- Distinguishing renames from drop-and-create.
- Partial or expression indexes.
- Online/concurrent index builds.
- Controlling lock timeouts.
- Rolling back releases across multi-node clusters.

### 23.3. Production should rely on migrations

With Flyway/Liquibase/SQL migrations:

1. Review business keys and query plans.
2. Inspect and clean up existing rows violating constraints.
3. Deploy versioned DDL migrations.
4. Verify catalog state and query performance.
5. Deploy matching JPA mapping code.

Annotations remain helpful documentation for mappings, yet **migrations are the source of truth for the physical schema**.

### 23.4. Only successful DDL provides an integrity guarantee

If a migration adding `UNIQUE` fails due to pre-existing duplicates, the database **does not enforce that rule yet**. Having `@UniqueConstraint` in source code will not magically block duplicate inserts. Resolve the migration failure rather than assuming invariants are active.

## 24. Migrations Adding Unique Constraints to Existing Data

Suppose `sales_orders` currently lacks uniqueness on `(tenant_id, order_code)` and contains legacy rows.

### 24.1. Detect duplicate keys first

```sql
SELECT tenant_id, order_code, COUNT(*) AS cnt
FROM sales_orders
GROUP BY tenant_id, order_code
HAVING COUNT(*) > 1;
```

This query **identifies** duplicates without deciding which row to keep. Business reconciliation must determine which record survives, how references merge, and how audit history is preserved.

### 24.2. Audit NULL and blank values

```sql
SELECT *
FROM sales_orders
WHERE tenant_id IS NULL
   OR order_code IS NULL
   OR TRIM(order_code) = '';
```

If business keys must be non-null and non-blank, backfill or resolve malformed rows before adding constraints. `TRIM` behavior, whitespace rules, and casing vary by DB.

### 24.3. Adding the constraint in a migration

```sql
ALTER TABLE sales_orders
ADD CONSTRAINT uq_sales_orders_tenant_code
UNIQUE (tenant_id, order_code);
```

On large tables, this scans all rows, builds an index, and can hold heavy locks. Pick online/concurrent indexing options suited to your DB version and deployment strategy.

### 24.4. Handling concurrent writers during migration

Between detecting duplicates and adding the unique constraint, active writers may introduce fresh duplicates. Migrations must handle cutover concurrency—via brief write pauses, online-safe methods, retry backfills, or phased rollouts per availability goals.

### 24.5. Changing existing uniqueness rules is even harder

Transitioning from:

```sql
UNIQUE (email)
```

to:

```sql
UNIQUE (tenant_id, email)
```

requires auditing data intersections, deployment order, application assumptions of global uniqueness, foreign-key logic, and legacy rows. Never just edit the annotation assuming tenant-scoped emails are ready.

## 25. Building Indexes on Large Production Tables

Index creation can heavily tax CPU, I/O, disk, memory, and table locks.

### 25.1. PostgreSQL concurrent indexes

Example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created
    ON sales_orders (tenant_id, created_at DESC);
```

Purpose: avoid blocking concurrent writes for the full build duration in applicable workloads. However:

- This is PostgreSQL-specific SQL, not portable JPA.
- `CREATE INDEX CONCURRENTLY` cannot execute inside a normal transaction block.
- Migration runners must disable transactional wrapping for that migration script.
- Builds still consume substantial time/resources and can leave invalid indexes on failure requiring cleanup.

### 25.2. Online unique constraint rollout

Some DBs allow building a unique index concurrently first and attaching it as a constraint. Restrictions and lock behavior vary widely per DB—especially for partial/expression indexes or deferrable constraints. Never rely on one generic recipe across engines.

### 25.3. When an index exists yet goes unused

The optimizer may need refreshed statistics (`ANALYZE` or equivalent) and compatible query predicates. Index presence alone isn't enough; inspect plans and metrics.

### 25.4. Dropping or renaming indexes is also a migration

Dropping unused indexes saves disk and write amplification, provided no constraints or queries depend on them. In particular, unique constraints rely on DB-managed backing indexes; never drop backing indexes directly while the constraint remains required.

## 26. Naming Conventions for Constraints and Indexes

Meaningful names keep schemas readable, migrations reviewable, and violations easy to classify.

Suggested convention:

| Type | Prefix | Example |
|---|---|---|
| Primary key | `pk_` | `pk_sales_orders` |
| Unique constraint | `uq_` | `uq_sales_orders_tenant_code` |
| Unique index | `ux_` | `ux_products_active_tenant_sku` |
| Non-unique index | `idx_` | `idx_orders_tenant_created` |
| Foreign key | `fk_` | `fk_orders_customer` |
| Check constraint | `ck_` | `ck_order_items_quantity` |

This convention is **not required by JPA**. Teams may prefer `uk_` or shorter names matching database identifier limits.

### 26.1. Why not let the provider auto-generate every name?

Depending on the provider, auto-generated names shift when:

- Entity, class, or package names are refactored.
- Attribute ordering or metadata changes.
- Naming strategies change.
- Hibernate or JPA provider versions upgrade.
- Schema generation implementations change.

When migrations or error classifiers rely on provider-generated names, upgrades create subtle drift. Explicit names on business constraints and critical indexes prevent this.

### 26.2. Identifier length

Some databases truncate names or throw errors above character/byte limits. When assembling long names combining table, tenant, and column names, adopt a convention staying comfortably beneath the tightest limit among supported DBs.

### 26.3. Index names are not Java field names

`idx_orders_tenant_created` is a physical index identifier. It does not alter JPQL property names and never appears directly in entity fields or query parameters.

### 26.4. Do not encode all business logic into identifiers

Long names cannot replace proper documentation. A clear migration comment like "only one active SKU per tenant" is often worth far more than a 100-character identifier.

## 27. Metadata, Naming Strategies, and Schema Drift

In a Spring Boot/Hibernate stack, multiple naming layers operate:

```text
Java property: createdAt
       |
       v
JPA explicit name or implicit name
       |
       v
Hibernate physical naming strategy
       |
       v
Database identifier: created_at
```

### 27.1. Which names belong in `@Index.columnList`?

`@Index.columnList` expects **mapped database column names**, not JPQL expressions like `o.createdAt` or paths like `customer.id`.

Using explicit names:

```java
@Column(name = "created_at")
private Instant createdAt;

@Index(columnList = "created_at DESC")
```

makes metadata clear and easy to compare against migrations. Still, if a provider physical naming strategy transforms explicit names or applies quoting rules, check the actual generated DDL and DB catalog.

### 27.2. Schema and catalog

An entity may specify:

```java
@Table(
    name = "sales_orders",
    schema = "sales",
    indexes = @Index(
        name = "idx_orders_created",
        columnList = "created_at"
    )
)
```

Metadata schemas must match deployment topology. Under schema-per-tenant multi-tenancy, object naming, collisions, and physical placement must align with tenant routing and migrations.

### 27.3. Index and constraint name collisions

Some DBs enforce index name uniqueness across an entire schema rather than per table; others use different scoping rules. Never create `idx_created` on dozens of tables expecting every dialect to accept it. Prefix index names with the table name to reduce collisions.

### 27.4. Quoted identifiers

`"Order"`, `ORDER`, and `order` may resolve differently depending on quoting and case-folding rules. When mappings use reserved words or uppercase identifiers, index column lists must match exact spelling/quoting. Avoiding ambiguous names boosts portability.

### 27.5. Drift between annotations and migrations

If mappings declare:

```java
@UniqueConstraint(
    name = "uq_orders_tenant_code",
    columnNames = {"tenant_id", "order_code"}
)
```

while the actual DB enforces:

```sql
UNIQUE (order_code)
```

runtime behavior breaks: tenant B cannot reuse tenant A's order codes. This is **business-level data drift**, even though the application builds cleanly.

### 27.6. Schema validation does not replace catalog assertions

Many schema validators only check tables, columns, and types, leaving constraints and indexes unverified. Run independent physical catalog checks for critical invariants.

## 28. Inspecting the Real Physical Schema

After running migrations, verify:

1. Unique constraints and indexes **actually exist**.
2. They sit on **the right table and schema**.
3. Column lists, ordering, expressions, and predicates match.
4. Uniqueness vs non-uniqueness matches intent.
5. Expected `NULL` and collation semantics hold.
6. No redundant duplicate indexes exist.
7. Partial/functional index predicates/expressions match query expectations.

### 28.1. Querying the PostgreSQL catalog

Example:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'sales_orders'
ORDER BY indexname;
```

And constraints:

```sql
SELECT
    c.conname,
    c.contype,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname = 'sales_orders';
```

These queries are **PostgreSQL-specific**. On MySQL, Oracle, or SQL Server, use the vendor's catalog tables or `information_schema` views.

### 28.2. Database metadata via JDBC

JDBC `DatabaseMetaData` exposes:

```java
DatabaseMetaData meta = connection.getMetaData();

try (ResultSet rs = meta.getIndexInfo(
        null, "public", "sales_orders", false, false)) {
    while (rs.next()) {
        String name = rs.getString("INDEX_NAME");
        String column = rs.getString("COLUMN_NAME");
        boolean nonUnique = rs.getBoolean("NON_UNIQUE");
        // Use results to report or assert metadata.
    }
}
```

JDBC metadata varies across vendors; `getIndexInfo` may omit partial predicates, expression details, or `INCLUDE` columns. Use vendor catalog checks for those features.

### 28.3. "Index exists" does not prove "index helps queries"

Catalog queries confirm DDL exists. Performance must be confirmed through **execution plans and runtime metrics**, not schema inspection alone.

## 29. Using `EXPLAIN` and `EXPLAIN ANALYZE`

PostgreSQL example:

```sql
EXPLAIN
SELECT id, order_code, created_at
FROM sales_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Measuring real execution:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_code, created_at
FROM sales_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

### 29.1. What to inspect

Look at:

- `Seq Scan`, `Index Scan`, `Index Only Scan`, or other operators.
- Estimated rows vs actual rows.
- Total, planning, and execution time.
- Buffers read/hit.
- Whether an explicit sort step runs or index ordering satisfies `ORDER BY`.
- Rows removed by filter.
- Selectivity across differing tenant/status parameters.

### 29.2. `EXPLAIN ANALYZE` actually executes the statement

For `SELECT`, this can still impose heavy load. For `UPDATE`/`DELETE`, `EXPLAIN ANALYZE` **modifies data** unless wrapped safely inside a rolled-back test transaction. Never run it casually against critical production data.

### 29.3. Test with representative data

A 100-row table favors sequential scans faster than index lookups. Plans on tiny test DBs do not mirror 100-million-row tables. Test with realistic volume, data skew, up-to-date statistics, and production-like parameters.

### 29.4. Query shapes matter more than index count

An API filtering:

```sql
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT 50
```

behaves differently from:

```sql
WHERE lower(order_code) LIKE '%abc%'
```

A B-tree index on `(tenant_id, status, created_at)` helps the first query yet does little for the second. Match index structure to actual predicates and algorithms.

### 29.5. Remember queries on join tables

If workloads heavily query `user_roles` by `role_id`, an index on `(role_id, user_id)` can matter more than indexes on `users`. Inspect the real SQL emitted by the ORM.

## 30. Costs of Creating Too Many Indexes

Indexes are never free:

| Cost | Impact |
|---|---|
| Disk storage | B-tree/index pages consume space |
| Buffer/cache footprint | Index pages compete with table pages in RAM |
| INSERT overhead | Every affected index must be updated |
| UPDATE overhead | Modifying indexed columns triggers index maintenance |
| DELETE overhead | Index entries must be cleaned up |
| Transaction log / WAL | Extra write/redo I/O |
| Vacuum/rebuild/stats | Ongoing maintenance overhead |
| Migration/deployment | Index builds consume I/O and locks |
| Backup/restore | Larger backup size and longer recovery |

### 30.1. Example of duplicate indexes

Suppose a table has:

```sql
UNIQUE (tenant_id, order_code)
```

alongside:

```sql
CREATE INDEX idx_orders_tenant_code
    ON sales_orders (tenant_id, order_code);
```

In engines backing unique constraints with a unique index, the second index is nearly completely redundant, adding write overhead for negligible gain. Inspect the catalog and planner before keeping both.

### 30.2. Wide indexes are not always better

`(tenant_id, status, created_at, customer_id, total_amount)` may cover a handful of queries while inflating index size, increasing write overhead, and sometimes getting skipped by the optimizer. Weigh DB-specific `INCLUDE` columns or focused single-purpose designs.

### 30.3. Weigh the read/write trade-off

A read-heavy catalog service tolerates far more indexes than an inventory counter table updated thousands of times per second. Choose indexes from read/write ratios, latency targets, and empirical metrics.

## 31. Indexes and Commonly Overlooked Predicate Patterns

### 31.1. Prefix LIKE vs contains LIKE

```sql
WHERE sku LIKE 'BOOK-%'
```

vs:

```sql
WHERE sku LIKE '%BOOK%'
```

behave very differently with B-tree indexes depending on database and collation. Substring `%...%` searches generally require full-text, trigram, or specialized indexes.

### 31.2. Functions on indexed columns

```sql
WHERE lower(email) = 'a@example.com'
```

A raw B-tree index on `email` generally cannot accelerate an unnormalized expression predicate. Use either a pre-normalized column or an expression index.

### 31.3. Implicit type conversions

If a bind parameter type disagrees with the column type, the DB may insert implicit casts that disable index usage depending on dialect/plan. Match Java field types, SQL column types, and parameter types cleanly.

### 31.4. Low-selectivity columns

A boolean column `is_active` where 99% of rows are `true` gains little from a standalone index on `is_active`. A partial index over the 1% `false` rows or a composite index led by tenant/timestamp can perform far better depending on workload.

### 31.5. Partitioned tables

When tables are partitioned by tenant or time, unique constraints and indexes face restrictions around partition keys and local vs global scope. `@Table(uniqueConstraints)` cannot express partitioning rules. Use DB-specific migrations and verify scoped uniqueness.

## 32. Referencing Alternate Unique Keys

JPA associations default to targeting the **primary key** of the referenced entity. Some mappings specify:

```java
@JoinColumn(
    name = "customer_code",
    referencedColumnName = "code"
)
private Customer customer;
```

If `Customer.code` is an alternate unique key, the database must ensure the referenced column qualifies as a valid FK candidate key per DB rules.

### 32.1. A unique constraint alone does not redirect associations

`@UniqueConstraint(columnNames={"code"})` on `Customer` only declares uniqueness. It does **not** instruct JPA to target `code` instead of `id` everywhere. Associations still need `@JoinColumn(referencedColumnName=...)` and an explicit key strategy.

### 32.2. Mutating alternate keys is costly

If `code` can change over time, FKs pointing to `code` and their supporting indexes/constraints face ripple updates. Surrogate immutable PKs are commonly used for FKs while unique business keys serve lookups—an architectural trade-off rather than a strict JPA mandate.

### 32.3. Verify associations targeting unique keys

Alternate unique keys can carry differing `NULL`, collation, or DB restrictions. Never assume `@Column(unique=true)` in Java guarantees an FK can target that column in the live DB; test generated or migrated DDL.

## 33. Indexes Do Not Change JPQL Semantics

`@Index` affects schema generation only; it never alters the meaning of:

```java
List<SalesOrder> orders = em.createQuery(
        "select o from SalesOrder o " +
        "where o.tenantId = :tenant " +
        "and o.status = :status " +
        "order by o.createdAt desc",
        SalesOrder.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(50)
    .getResultList();
```

JPQL uses **Java property paths**:

```text
o.tenantId
o.createdAt
```

Whereas `@Index.columnList` uses:

```text
tenant_id
created_at DESC
```

The provider translates JPQL to SQL via mappings, and the database optimizer decides whether to use indexes.

### 33.1. Indexes do not fix N+1 queries

A JPQL query returning 100 `SalesOrder` rows followed by lazy accesses to `o.customer` still emits N+1 queries. FK indexes make each lookup faster yet do not eliminate extra round trips. Use fetch plans, DTO projections, or batch fetching.

### 33.2. Indexes do not guarantee result ordering

An index on `(created_at DESC)` does not make a query omitting `ORDER BY` return rows newest-first. SQL result order only has a guarantee when the query specifies `ORDER BY`.

### 33.3. Adding indexes does not warm caches

Indexes live inside the database, completely separate from JPA first-level or second-level entity caches. They solve different layers of performance.

### 33.4. Join fetch and pagination

Fetch-joining to-many collections alongside pagination can cause row multiplication or degraded paging regardless of FK indexes. Match queries to use cases instead of treating indexes as a replacement for ORM fetch plans.

## 34. Workflow from Requirement to Mapping and Migration

Instead of guessing indexes by intuition:

```mermaid
flowchart TD
    A["Business / query requirement"]
    B{"Prevent duplicate data?"}
    C["Define business key\nscope + NULL + case + active state"]
    D["DB-appropriate unique\nconstraint or index"]
    E{"Optimize read queries?"}
    F["Identify SQL WHERE/JOIN\nORDER BY and cardinality"]
    G["Design index candidate\ncolumn order, direction, type"]
    H["Align JPA metadata\nand migration DDL"]
    I["Clean legacy data\nroll out DDL"]
    J["Verify DB catalog\nand integrity tests"]
    K["Benchmark query plan\nand read/write overhead"]

    A --> B
    B -->|"Yes"| C --> D --> H
    B -->|"No"| E
    D --> E
    E -->|"Yes"| F --> G --> H
    E -->|"No"| H
    H --> I --> J --> K
```

### 34.1. Step 1: state the invariant in plain business language

Compare:

> Within each tenant, order codes must be unique across all orders, including canceled ones.

vs:

> Within each tenant, order codes must be unique only among active orders.

The first uses a standard `UNIQUE(tenant_id,order_code)`. The second calls for a partial unique index or soft-delete model. Without a clear requirement first, any annotation risks being wrong.

### 34.2. Step 2: verify exact physical columns

List:

```text
table=sales_orders
tenant_id NOT NULL
order_code NOT NULL
deleted_at NULLABLE
```

Check mapping names, column overrides, join columns, schema, and collation.

### 34.3. Step 3: choose portable vs DB-specific

For plain:

```sql
UNIQUE (tenant_id, order_code)
```

`@UniqueConstraint` expresses it cleanly. For:

```sql
UNIQUE (tenant_id, lower(order_code))
WHERE deleted_at IS NULL
```

a DB-specific migration is required.

### 34.4. Step 4: deploy safely onto existing data

Query duplicates, reconcile data, assess write locks/downtime, and sequence rollout. Never apply a unique constraint onto a dirty table expecting JPA to "skip duplicates."

### 34.5. Step 5: measure and maintain

Once DDL is deployed:

- Run schema/catalog checks.
- Verify duplicate inserts are rejected.
- Test critical `NULL`, casing, tenant, and soft-delete edge cases.
- Measure query plans on common access patterns.
- Monitor index usage and write latency over time.

## 35. Integration Testing: Verifying Unique Constraints Actually Work

A unit test instantiating two Java objects does not verify database uniqueness. Run an **integration test** against the JPA provider and a physical schema enforcing the constraint.

### 35.1. Fixtures should use independent transactions

Suppose a repository/service creates `SalesOrder` against a DB/migration enforcing unique `(tenant_id,order_code)`:

```java
@Test
void rejectsDuplicateOrderCodeInSameTenant() {
    String tenantId = "TEST_TENANT";
    String code = "SO-UNIQUE-001";

    persistAndCommit(tenantId, code);

    assertThrows(
        RuntimeException.class,
        () -> persistAndCommit(tenantId, code));

    assertEquals(
        1L,
        countByTenantAndCode(tenantId, code));
}
```

`persistAndCommit` and `countByTenantAndCode` are **test helpers you implement** using independent transactions and `EntityManager`s. This skeleton captures the contract: **only one row is committed**.

### 35.2. Illustrative resource-local transaction helper

```java
void persistAndCommit(String tenantId, String code) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();

        SalesOrder order = new SalesOrder(
            tenantId,
            code,
            loadCustomerForTenant(em, tenantId),
            Instant.now(),
            BigDecimal.ZERO);

        em.persist(order);
        tx.commit();

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Here `loadCustomerForTenant` is a fixture helper; wire types and dependencies to match your project. Some providers surface `UNIQUE` failures on `flush()`, others on `commit()`, so assert **the whole unit of work** fails rather than testing only `em.persist`.

### 35.3. Roll back after constraint errors

When the database/provider rejects an `INSERT`, never mutate `orderCode` and try committing again inside the same broken transaction or persistence context. Roll back and start a fresh transaction/context.

### 35.4. Test same code across different tenants

```text
Persist TENANT_A / SO-001 -> success
Persist TENANT_B / SO-001 -> success
Persist TENANT_A / SO-001 -> duplicate failure
```

This case specifically catches misconfigurations that accidentally make `order_code` globally unique.

### 35.5. Test nullable business keys

If keys allow `NULL`, verify `NULL` semantics on the target DB; if disallowed, verify DB `NOT NULL`. Do not rely only on Java `@NotNull`.

### 35.6. Test collation and case normalization

If emails/SKUs enforce case-insensitive uniqueness, test:

```text
User@Example.com
user@example.com
```

directly on the live DB schema rather than comparing Java strings in memory. ICU/collation differences can affect production.

## 36. Integration Testing: Unique Conflicts Under Concurrent Transactions

A pre-check:

```java
existsByTenantIdAndSku(...)
```

can pass concurrently in two threads. To prove DB integrity under concurrency, race two independent transactions:

```text
T1: SELECT exists(T,S) -> false
T2: SELECT exists(T,S) -> false
T1: INSERT(T,S)
T2: INSERT(T,S)
T1: COMMIT
T2: COMMIT or reject
```

Expected outcome: the database never commits two rows sharing the unique key. T2 may block waiting for T1's commit/rollback; exact exceptions and timing vary by isolation level and dialect.

### 36.1. Never share a single EntityManager across concurrent threads

Two operations inside one persistence context/transaction do not reproduce a real race. Use distinct connections, transaction templates, or concurrent service calls coordinated with synchronization barriers.

### 36.2. Avoid deadlocked test setups

Concurrency tests need timeouts, deterministic barriers, and cleanup so suites never hang indefinitely. When you only need to prove the constraint exists, sequential duplicate tests suffice.

### 36.3. Assert business outcomes, not just a single vendor exception

Databases throw vendor SQLStates, Hibernate exceptions, or Spring wrappers depending on the stack. Services should translate into stable application error codes; integration tests assert both that code and final row counts.

### 36.4. Never "catch duplicate and return existing record" without checking ownership

In multi-tenant APIs, loading an existing record after a unique conflict must strictly filter by authenticated tenant and authorization—never leak another tenant's row. Unique keys are not authorization tokens.

## 37. Testing Index Schemas: Presence and Column Order

Indexes cannot be verified simply by asking "does the repository query return right rows?"—because queries return exact rows **even with zero indexes**.

### 37.1. Catalog inspection checks

On databases exposing index definitions:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'sales_orders';
```

Tests can assert:

- `idx_orders_tenant_status_created` exists.
- Definition includes `tenant_id`, `status`, `created_at` in the intended order.
- It is non-unique when only performance indexing is intended.

### 37.2. JDBC DatabaseMetaData

`getIndexInfo` enables relatively portable checks, yet expression/partial predicates and included columns usually require vendor catalog queries.

### 37.3. Do not test with JPA auto-create while production uses migrations

If tests build schemas purely from JPA annotations, tests pass even when production Flyway migrations **omit the unique constraint or index**. To test deployment parity, run actual migrations against the test DB.

### 37.4. Index performance needs separate benchmarks

Catalog checks confirm DDL structure; SQL `EXPLAIN` and p95 latency benchmarks confirm runtime value. Avoid brittle assertions demanding a query "always uses index X" across all DB versions, since optimizers adapt plans over time.

## 38. Decision Matrix for Mapping Options

| Requirement | Primary JPA / DB Solution | What Must Be Verified |
|---|---|---|
| Single-column unique | `@Column(unique=true)` or `@Table(uniqueConstraints=...)` | Physical `UNIQUE` + `NOT NULL`/`NULL` policy |
| Tenant + code pair unique | `@UniqueConstraint(columnNames={"tenant_id","code"})` | Blocked within tenant; allowed across tenants |
| Stable constraint name | `@Table(uniqueConstraints = @UniqueConstraint(name=...))` | Name/length/casing in DB catalog |
| Speed up tenant/status/date filtering | `@Index(columnList="tenant_id,status,created_at DESC")` | Query plan and write overhead |
| Unique join-table pair | `@JoinTable(uniqueConstraints=...)` | No duplicate link rows |
| Reverse lookup on join table | `@JoinTable(indexes=...)` | Column order and query usage |
| Unique ElementCollection tags per owner | `@CollectionTable(uniqueConstraints=...)` | `owner_id`/`tag` uniqueness |
| Secondary-table column index | `@SecondaryTable(indexes=...)` | Declared on the table owning the column |
| Unique one-to-one FK | `@JoinColumn(unique=true)` or table constraint | FK column actually enforces unique |
| Case-insensitive unique | Normalized column + `UNIQUE` or DB expression index | Unicode/collation business semantics |
| Active-only uniqueness | Partial/filtered unique index in migration | DB dialect and soft-delete races |
| Covering / `INCLUDE` index | DB-specific migration | Index-only scans and storage cost |
| Functional / JSON / full-text index | DB-specific index | Query predicates and specialized index type |
| Uniqueness across tables/subtypes | Domain/schema redesign or DB-specific mechanism | Real constraint scope |
| Migration on huge tables | Online/concurrent rollout per DB | Locks, availability, pre-cleanup |
| Catch duplicate requests | DB `UNIQUE` + exception mapping | Transaction rollback, HTTP conflict |
| Index exists yet query stays slow | `EXPLAIN` + stats + SQL redesign | Never just "add more indexes" |

### 38.1. A decision heuristic

When you need **correctness**, start from constraints and transaction semantics.

When you need **performance**, start from workloads, real SQL, and query plans.

When you want **portable metadata**, stay within standard `@Table`/`@UniqueConstraint`/`@Index`.

When you need **DB-specific features**, write explicit migrations and document them on the entity/repository.

## 39. Common Anti-Patterns

### 39.1. Confusing composite business-key uniqueness with single-column uniqueness

`(tenant_id, sku)` must be unique, yet `@Column(unique=true)` is placed on `sku`. Result: different tenants cannot share SKUs.

**Fix:** identify exact scope and use composite `@UniqueConstraint`.

### 39.2. Two single-column uniques instead of one composite unique

`UNIQUE(tenant_id)` plus `UNIQUE(code)` forbids multiple rows per tenant—completely different from `UNIQUE(tenant_id, code)`.

### 39.3. Putting Java field names inside `columnNames` / `columnList`

`orderCode` is not `order_code`. JPA metadata describing DB objects needs physical column names, not JPQL property paths.

### 39.4. Declaring `@Index` on the wrong table

Field sits in `@SecondaryTable` or a join table while `@Index` sits on the main `@Table`. DDL fails or indexes the wrong table.

### 39.5. Expecting `@Index` to create production indexes automatically

Production normally disables schema generation; annotations do not run migrations. Verify physical schemas and keep versioned DDL.

### 39.6. Letting schema auto-update manage production migrations

Adding unique constraints over existing duplicates, renaming massive indexes, or running concurrent online builds cannot safely rely on automatic schema updates.

### 39.7. Declaring duplicate unique constraints and unique indexes

Adding both a unique constraint on `(tenant_id, code)` and an identical unique index unnecessarily increases write overhead, disk footprint, and maintenance.

### 39.8. Using a plain index in place of a unique constraint

`@Index(columnList="sku")` defaults to `unique=false` and **does not reject duplicate SKUs**.

### 39.9. Relying on a unique constraint to "speed up all queries"

Unique constraints exist for integrity; a query filtering by `status` will not leverage a unique constraint on `(tenant_id, code)`. Design access-path indexes specifically.

### 39.10. Adding a nullable column to a unique key for soft deletes

`UNIQUE(tenant_id, sku, deleted_at)` fails to block duplicate active rows when `deleted_at=NULL` on engines permitting multiple NULLs. Test `NULL` semantics and use partial unique indexes or alternative models.

### 39.11. Assuming every database handles NULL identically

`NULL` uniqueness, empty strings, case sensitivity/collations, and deferred constraints vary across engines. Always test on your target RDBMS.

### 39.12. Querying `lower(email)` in JPQL while indexing raw `email`

Expression predicates often bypass raw B-tree indexes. Use normalized columns, collations, or DB-specific expression indexes.

### 39.13. Writing `columnList="lower(email)"` expecting portable expression indexes

Standard `@Index` has no contract supporting arbitrary functions in `columnList`. Use migrations.

### 39.14. Mechanically indexing every single foreign key

Many FKs benefit from indexes for joins/deletes, yet existing composite indexes may already cover them. Check usage and catalogs to avoid duplicate indexes.

### 39.15. Putting `@JoinColumn(unique=true)` on `@ManyToOne` by mistake

Blocks multiple child rows from pointing to the same parent, contradicting many-to-one cardinality.

### 39.16. Relying on Java `Set` to guarantee unique associations

Java `Set` cannot stop JDBC writers or concurrent transactions from inserting duplicate rows. Enforce uniqueness with a composite PK/unique key on the join table.

### 39.17. Relying solely on `existsBy...` pre-checks to prevent duplicates

Two concurrent transactions can both pass pre-checks. Only DB constraints block races across writers.

### 39.18. Catching a SQL unique error and continuing to commit

After a constraint failure, the transaction may be marked rollback-only or aborted by the DB. Roll back and open a fresh transaction/context instead of fixing entities inside a broken unit of work.

### 39.19. Returning raw SQL/constraint messages to end users

Can leak schema names, tenant IDs, and internal data. Translate known constraints into safe application error codes and log responsibly.

### 39.20. Measuring only SELECT latency while ignoring write cost

Every index increases write amplification and storage. Measure read-write workloads together rather than optimizing reads at all costs.

### 39.21. Assuming an index guarantees default result ordering

Without `ORDER BY` in JPQL/SQL, row ordering is never guaranteed even if an index `created_at DESC` exists.

### 39.22. Thinking indexes fix N+1 query bugs

N+1 is a round-trip/fetch-plan problem. Indexes make each individual query cheaper yet never eliminate hundreds of redundant queries.

### 39.23. Running tests on JPA auto-created schemas when production uses migrations

Tests may pass from annotations while production migrations lack constraints/indexes. Run real migrations in integration test setups.

### 39.24. Forgetting soft-delete restoration conflicts

Restoring a soft-deleted row can collide with a newer active row holding the same key. Partial unique indexes protect the DB, yet services must define restore/rename/merge policies.

### 39.25. Ignoring uniqueness scope across inheritance

In `TABLE_PER_CLASS`, per-table unique keys do not enforce uniqueness across subtypes. In `SINGLE_TABLE`, nullable subtype columns and discriminators change behavior. Design constraints around actual physical layout.

## 40. End-to-End Example: From Business Spec to SQL and JPA

Problem statement:

> Each tenant manages multiple products. Within the same tenant, no two **active** products may share an SKU (case-insensitively). Soft-deleted products stay preserved for history. List views filter by tenant and status, sorted by last update timestamp.

### 40.1. Decompose the three requirements

| Requirement | Problem Category |
|---|---|
| Active SKU unique per tenant, case-insensitive | Data integrity, conditional/expression uniqueness |
| Retain deleted records | Soft-delete data lifecycle |
| Fast list/filter/sort | Query performance / indexing |

### 40.2. Entity mapping

```java
@Entity
@Table(
    name = "tenant_products",
    indexes = @Index(
        name = "idx_products_tenant_status_updated",
        columnList = "tenant_id, status, updated_at DESC"
    )
)
public class TenantProduct {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;
}
```

**`@UniqueConstraint(tenant_id,sku)` is intentionally omitted** because it would block SKU reuse after soft deletion and lacks case-insensitive semantics.

### 40.3. DB migration (PostgreSQL example)

```sql
CREATE TABLE tenant_products (
    id          BIGINT PRIMARY KEY,
    tenant_id   VARCHAR(64) NOT NULL,
    sku         VARCHAR(100) NOT NULL,
    status      VARCHAR(24) NOT NULL,
    updated_at  TIMESTAMP NOT NULL,
    deleted_at  TIMESTAMP NULL
);

CREATE UNIQUE INDEX ux_products_active_tenant_sku
    ON tenant_products (tenant_id, lower(sku))
    WHERE deleted_at IS NULL;

CREATE INDEX idx_products_tenant_status_updated
    ON tenant_products (tenant_id, status, updated_at DESC);
```

This DDL illustrates the structures matching the requirements. Production systems must also define sequences/ID generation, tenant ownership FKs, status checks, locking, and related table migrations.

### 40.4. Data scenarios

```text
TENANT_A / SKU-001 / active      -> success
TENANT_A / sku-001 / active      -> duplicate error
TENANT_B / sku-001 / active      -> success
TENANT_A / SKU-001 / soft delete -> history retained
TENANT_A / sku-001 / active      -> success after old row soft deleted
Restore old row back to active   -> duplicate error while newer row stays active
```

### 40.5. Query performance

```sql
SELECT id, sku, updated_at
FROM tenant_products
WHERE tenant_id = ?
  AND status = 'ACTIVE'
  AND deleted_at IS NULL
ORDER BY updated_at DESC
LIMIT 50;
```

`(tenant_id,status,updated_at DESC)` is one candidate, though if most rows are soft-deleted and queries consistently filter active records, adding `WHERE deleted_at IS NULL` to a partial index is worth evaluating. Benchmark against real data rather than adding redundant indexes simply because annotations are convenient.

### 40.6. Application flow

Product creation flow:

```text
1. Validate DTO and authenticated tenant.
2. Normalize/validate SKU per business rules.
3. Begin transaction.
4. Persist entity.
5. DB partial unique index validates active SKU.
6. Commit succeeds -> return success.
7. On duplicate -> roll back, return safe 409 conflict.
```

An optional application pre-check improves UX, while the database remains final authority on uniqueness.

### 40.7. What if multi-DB portability is required?

Consider storing `sku_normalized` and modeling active keys as explicit data/constraints supported across all target DBs, or maintaining dialect-specific migrations. **Never claim a single JPA annotation expresses all of these rules across every RDBMS**.

## 41. Practice Exercises

### Exercise 1 — Single-column unique

Create entity `Book` with a non-null, unique `isbn`. Write both metadata styles: `@Column(unique=true)` and `@Table(uniqueConstraints=...)`. Explain the difference in constraint naming control.

### Exercise 2 — Tenant-scoped composite unique

Given table:

```text
tenant_users(id, tenant_id, username, email)
```

Requirement: `username` is unique per tenant. Annotate the entity with `UNIQUE(tenant_id,username)` and explain why `@Column(unique=true)` on `username` applies the wrong scope.

### Exercise 3 — Fixing broken mapping

An entity defines:

```java
@Column(name = "tenant_id", unique = true)
private String tenantId;

@Column(name = "order_code", unique = true)
private String orderCode;
```

Fix it so only the **pair** `(tenant_id,order_code)` is unique. Write SQL tests confirming two tenants can share a code while one tenant cannot duplicate it.

### Exercise 4 — Access-pattern indexing

Application executes:

```sql
SELECT id, order_code
FROM sales_orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 100;
```

Propose a composite index; explain each column's role and what metrics to check with `EXPLAIN` before finalizing.

### Exercise 5 — Query omitting status

Given index `(tenant_id,status,created_at DESC)`, users want to list **all** statuses for a tenant ordered by `created_at`. Propose adding/adjusting candidate indexes, analyzing trade-offs and duplicate-index risks.

### Exercise 6 — ManyToMany join table

Map `UserAccount` ↔ `Role` through `user_roles(user_id,role_id)`. Declare `@JoinTable` with a unique pair and reverse index `(role_id,user_id)`. Explain why Java `Set<Role>` cannot enforce database uniqueness.

### Exercise 7 — Element collection tags

A product holds `Set<String> tags` stored in `product_tags`. Declare `@CollectionTable`, unique `(product_id,tag)`, and an index supporting "find products by tag."

### Exercise 8 — Secondary table

`CustomerAccount` stores `externalRef` in `customer_profiles` via `@SecondaryTable`. Declare unique `external_ref` on the secondary table; explain why placing the index on `@Table(name="customer_accounts")` is wrong.

### Exercise 9 — One-to-one vs many-to-one

Analyze the effect of:

```java
@ManyToOne
@JoinColumn(name = "department_id", unique = true)
private Department department;
```

If 100 employees can belong to one department, what must change? In `@OneToOne` profile mappings, what does a unique FK protect?

### Exercise 10 — NULL semantics

A table enforces `UNIQUE(email)` with nullable `email`. Design test cases with 2 `NULL`s and 2 identical non-null emails. Explain why expected behavior must be verified on the target RDBMS.

### Exercise 11 — Case-insensitive email

Requirement: `User@Example.com` and `user@example.com` refer to the same business identity. Compare a normalized column + unique constraint against a PostgreSQL expression unique index. Identify what JPA expresses portably vs what needs migrations.

### Exercise 12 — Soft-delete uniqueness

A tenant may reuse an SKU once the prior row is soft-deleted. Prove with concrete rows why `UNIQUE(tenant_id,sku)` is too strict and `UNIQUE(tenant_id,sku,deleted_at)` can be too loose. Write a PostgreSQL partial unique index.

### Exercise 13 — Query plans

Run `EXPLAIN` on a query filtering by tenant/status and sorting by `created_at`. Compare plans before and after creating the candidate index on a test DB. Capture estimated/actual rows, execution time, and buffer reads.

### Exercise 14 — Index write amplification

An event table carries 20 indexes and ingests 100,000 rows per minute. Draft a plan to identify unused/redundant indexes, measure `INSERT` latency, and prune indexes without harming unique/FK integrity.

### Exercise 15 — External writer

A JDBC batch inserts duplicate SKUs despite the Java service checking `existsBySku`. Design a DB unique constraint and transaction error mapping blocking all writers.

### Exercise 16 — Adding unique constraint onto legacy data

`sales_orders` contains 2,000 duplicate `(tenant_id,order_code)` rows. Write SQL finding duplicates, outline business reconciliation steps, design the rollout migration, and explain how to stop fresh duplicates during cutover.

### Exercise 17 — Online indexing

On a large live PostgreSQL table in production, why might `CREATE INDEX CONCURRENTLY` fit? What transaction/migration-runner caveats apply?

### Exercise 18 — Schema drift

Annotations specify `UNIQUE(tenant_id,order_code)`, yet the DB only enforces unique `order_code`. Explain resulting business failures, how to inspect `pg_constraint`, and the migration fix.

### Exercise 19 — Integration testing

Start two independent JPA transactions concurrently inserting `(TENANT_A,SO-101)`; assert only one commits and exactly one row exists. Explain why merely testing `em.persist` return succeeds is insufficient.

### Exercise 20 — Inheritance

Compare unique constraint placement when a `Payment` hierarchy uses `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`. For a system-wide unique reference code, which strategies can enforce it via a single-table constraint and which require schema redesign?

### Exercise 21 — Attribute overrides

`Address.countryCode` is overridden via `@AttributeOverride` to `billing_country`. Write `@Index` using exact physical column names, and explain why `billingAddress.countryCode` is invalid inside `columnList`.

### Exercise 22 — Cross-tenant authorization

A user knows another organization's SKU and tenant ID. Why doesn't `UNIQUE(tenant_id,sku)` stop that user from reading or modifying the other tenant's product? Design repository lookups enforcing authenticated tenant scoping.

### Exercise 23 — Duplicate indexes

The DB contains:

```sql
UNIQUE (tenant_id, order_code)
CREATE INDEX idx_tenant_code
    ON sales_orders(tenant_id, order_code);
```

Explain why the second index is likely redundant and what catalog/query-plan signals to inspect before dropping it.

### Exercise 24 — Choosing portable vs DB-specific

Classify these requirements: single-column unique, composite unique, `ASC`/`DESC` composite index, partial index, expression index, covering `INCLUDE` index, full-text search index. Which have standard JPA metadata and which require custom migrations?

### Exercise 25 — Holistic design

Design entity + migration for `tenant_products` with case-insensitive active SKU uniqueness, soft deletes, and tenant/status/`updated_at` listing. Prepare four verification layers: mapping review, schema catalog, integrity integration tests, and performance benchmarks. Explain which bugs only surface at the database layer.

## 42. Self-Check Questions

**1. What is the primary purpose of a unique constraint?**

Enforce duplicate-free data across a column combination according to the database's `NULL` semantics.

**2. What is the primary purpose of a regular index?**

Provide an access path the SQL optimizer may use to lower query cost.

**3. How many columns does `@Column(unique=true)` describe?**

A single mapped column.

**4. Where should uniqueness on `(tenant_id, sku)` be declared?**

`@Table(uniqueConstraints=@UniqueConstraint(columnNames={"tenant_id","sku"}))` on the table holding both columns, backed by a matching migration.

**5. Are two `@Column(unique=true)` annotations equivalent to a composite unique?**

No; they enforce two separate single-column unique rules.

**6. Does `@UniqueConstraint.columnNames` take Java property names or SQL column names?**

Mapped database column names.

**7. Does `@Index.columnList` accept property paths like `o.createdAt`?**

No; it expects physical column names such as `created_at DESC`.

**8. Is `@Index` unique by default?**

No; `unique` defaults to `false`.

**9. What is `@Index(unique=true)` used for?**

Declaring unique index metadata when the provider generates schemas.

**10. Should you add both an identical unique index and unique constraint on the same columns?**

Not without clear reason; most DBs already maintain a backing index for unique constraints.

**11. Does `nullable=false` replace a unique constraint?**

No. It forbids `NULL`s without blocking duplicate non-null values.

**12. Does `UNIQUE(tenant_id,sku)` allow another tenant to reuse the same SKU?**

Yes, when `tenant_id` differs, per composite unique semantics.

**13. Should you enforce global SKU uniqueness when the business key is only unique per tenant?**

No, because it unnecessarily blocks cross-tenant reuse.

**14. Can `@UniqueConstraint` specify `WHERE deleted_at IS NULL`?**

Not in standard JPA.

**15. Does `@Index` provide portable partial-index support?**

No.

**16. Can an index on `lower(email)` be portably declared with `@Index(columnList)`?**

No; use a normalized column or a DB-specific expression index.

**17. Why can `UNIQUE(tenant_id,sku,deleted_at)` fail to protect active SKUs?**

In engines permitting multiple `NULL`s in unique keys, active rows with `deleted_at=NULL` can still duplicate.

**18. Do all databases treat `NULL` identically inside `UNIQUE`?**

No; test against your vendor and settings.

**19. How does collation affect email uniqueness?**

It determines whether strings differing only in casing compare as equal.

**20. Which table holds the unique constraint on an association FK?**

The table actually storing the FK/unique columns.

**21. What bug can `@JoinColumn(unique=true)` on `@ManyToOne` cause?**

It prevents multiple rows from referencing the same parent, contradicting many-to-one relationships.

**22. How do you enforce uniqueness on a `ManyToMany` join-table pair?**

`@JoinTable(uniqueConstraints=...)` or a matching composite PK/unique DDL on the join table.

**23. Does Java `Set` replace a database `UNIQUE` pair?**

No; it cannot protect against other writers or concurrent transactions.

**24. Can `@CollectionTable` declare unique constraints and indexes?**

Yes, targeting the collection table.

**25. Can `@SecondaryTable` declare its own indexes and unique constraints?**

Yes, covering columns belonging to that secondary table.

**26. Does `@MappedSuperclass` have its own table for indexes?**

No; indexes sit on concrete mapped subclass tables.

**27. Does per-table uniqueness under `TABLE_PER_CLASS` guarantee uniqueness across all subtypes?**

Not by default.

**28. Does `@Index` force the optimizer to pick that index?**

No.

**29. Are indexes `(tenant_id,status,created_at)` and `(created_at,status,tenant_id)` equivalent?**

No; leading column order dictates which access patterns benefit.

**30. Why is an index on an FK column often worth considering?**

To speed up child lookups/joins and sometimes assist referential integrity checks, depending on the DB.

**31. Do all RDBMSs automatically index every foreign key?**

No; automatic FK indexing depends on the database engine.

**32. Can databases enforce unique constraints via indexes?**

Yes, in many RDBMSs; avoid adding redundant duplicate indexes.

**33. Does adding `@Index` to an entity guarantee production databases automatically create it?**

Not guaranteed; requires schema-generation config or a migration.

**34. Does `hibernate.hbm2ddl.auto=validate` verify every index completely?**

Never assume so; run dedicated catalog/schema verification.

**35. Why can migrations adding unique constraints fail?**

Pre-existing duplicate data, `NULL`/schema issues, locks, or concurrent writers.

**36. Why is an `existsBySku` pre-check insufficient?**

Two transactions can both pass pre-checks before inserting; only a DB unique constraint stops races.

**37. Does Hibernate's SQL unique exception share the same class as Jakarta Bean Validation?**

No; package and cause differ.

**38. After a SQL unique violation, should you keep committing in the same transaction?**

No; roll back the failed unit of work and use a fresh transaction/context if needed.

**39. Does a passing query prove an index exists?**

No; the query may execute a full table scan. Verify in the catalog.

**40. Does an existing index prove queries are fast?**

No; inspect `EXPLAIN`/`ANALYZE`, statistics, and end-to-end latency.

**41. Do indexes add write overhead?**

Yes, because `INSERT`, `UPDATE`, and `DELETE` must maintain index structures.

**42. Does an index `(created_at DESC)` make queries without `ORDER BY` return chronologically?**

No; queries require `ORDER BY` to guarantee result order.

**43. Should unique constraints be used to enforce tenant authorization?**

No. Uniqueness never replaces tenant/ownership access controls.

**44. Can covering/`INCLUDE` indexes be fully expressed with JPA `@Index`?**

No; use DB-specific DDL.

**45. What is the best test proving a unique constraint works?**

Integration tests persisting/committing duplicate keys across independent transactions and verifying only valid rows persist.

## 43. Unique Constraint and Index Design Checklist

1. **Define the business key:** does uniqueness span global, tenant, user, group, or active records only?
2. **NULL policy:** must key columns be non-null; how does the target database treat `NULL` uniqueness?
3. **Case and normalization:** are SKUs/emails case-sensitive or Unicode-normalized?
4. **Mapping model:** single or composite columns; do mappings match exact physical column names?
5. **Table placement:** primary `@Table`, `@JoinTable`, `@CollectionTable`, `@SecondaryTable`, or subtype table?
6. **Relationships:** does uniqueness on an FK align with `@OneToOne` vs `@ManyToOne` cardinality?
7. **Tenant scope:** shared table vs schema-per-tenant; are constraints properly scoped?
8. **Soft deletes:** do you need partial/conditional uniqueness, and how are restores handled?
9. **Index workload:** which columns appear in real `WHERE`, `JOIN`, and `ORDER BY` clauses, and what is the data skew?
10. **Index column order:** have equality/range/sort columns, cardinality, and query plans been evaluated?
11. **Duplicate structures:** do PK/`UNIQUE` backing indexes or composite prefixes already cover the lookup?
12. **Provider portability:** do requirements demand expression, partial, covering, or full-text DB-specific migrations?
13. **Metadata naming:** are index/constraint names consistent with migrations and DB length limits?
14. **Schema ownership:** does production rely on Flyway/Liquibase rather than provider schema generation?
15. **Legacy data:** have duplicate, `NULL`, and collation issues been resolved before migration?
16. **Deployment safety:** do large index/constraint migrations need online/concurrent builds or lock windows?
17. **Catalog verification:** were physical constraints and indexes verified in schema, columns, and column order?
18. **Integrity tests:** were duplicate inserts, tenant scope, `NULL`/case, soft deletes, and concurrency tested?
19. **Performance tests:** were `EXPLAIN`, p95 latency, I/O, and write amplification measured?
20. **Error handling:** are DB duplicate errors mapped to safe application errors with clean transaction rollbacks?
21. **Authorization:** caches, indexes, and unique checks never replace tenant/role validation.
22. **Long-term maintainability:** are unused indexes and schema drift audited during refactoring?

## 44. Summary

**Unique constraints** and **indexes** are essential parts of relational modeling, yet they serve two distinct goals. Unique constraints protect the rule against duplicate data; indexes build access paths helping queries perform efficiently. JPA annotations **declare schema intent**, while the database executes enforcement and query optimization.

Key points to remember:

1. **`@Column(unique = true)`** fits single-column uniqueness yet cannot express composite business keys.
2. **`@Table(uniqueConstraints = @UniqueConstraint(...))`** defines uniqueness over one or more **database columns** with explicit constraint names.
3. **`@Table(indexes = @Index(...))`** declares unique or non-unique index metadata; `columnList` specifies ordered physical columns and optional `ASC`/`DESC`.
4. **Composite uniqueness differs sharply from multiple single-column uniques**. `UNIQUE(tenant_id,sku)` is not equivalent to `UNIQUE(tenant_id)` plus `UNIQUE(sku)`.
5. **The table storing the data dictates declaration placement**: use `@JoinTable`, `@CollectionTable`, and `@SecondaryTable` for their respective physical tables; `@MappedSuperclass` has no table of its own.
6. **Indexes/uniqueness on FKs must match cardinality**. Putting `unique` on `@ManyToOne` mistakenly blocks valid many-to-one relationships.
7. **NULLs, collations, case folding, soft deletes, and inheritance** alter uniqueness outcomes. Partial, expression, and covering indexes normally call for DB-specific migrations.
8. **Application pre-checks never replace DB `UNIQUE`** because concurrent transactions can pass checks simultaneously.
9. **JPA annotations do not automatically update production schemas**. Versioned migrations, catalog checks, and data cleanup are independent responsibilities.
10. **Indexes do not force the optimizer**; evaluate SQL and query plans on representative datasets while watching write amplification and duplicate indexes.
11. **Database constraint errors may surface at flush or commit**. Roll back failed transactions, classify exceptions accurately, and emit safe application errors.
12. **Testing against a real RDBMS** validates invariants and performance metrics that unit tests or source annotations alone can never prove.

A concise rule of practice:

> **Use unique constraints to guard data truth, choose indexes for real query paths; place both on the exact table and columns, roll them out through reliable migrations, and verify them directly inside the database.**

Following this principle gives your JPA model not just clean annotations, yet genuine **database integrity**, **efficient access paths**, and safe schema evolution as the system grows.
