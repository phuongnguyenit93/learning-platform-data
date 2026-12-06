# Mapping Non-Primary-Key Associations with Explicit Uniqueness Constraints in Hibernate

In a relational model, a row is typically referenced via its **primary key** (`PRIMARY KEY`). However, business data sometimes already has another column or group of columns that is **unique and stably meaningful**, such as `customer_code`, `external_ref`, or the pair `(tenant_id, warehouse_code)`. Hibernate can map a single-valued association to this **alternate unique key** instead of the target entity's primary key column.

This lesson focuses on three questions:

1. How to use `@JoinColumn(referencedColumnName = ...)` and `@JoinColumns` to specify the referenced columns?
2. How to ensure those columns **truly identify a unique row**, rather than merely "usually having distinct values"?
3. What trade-offs arise when a business key changes, when multiple application versions run concurrently, or when migrating schemas across DBMSs?

**Overarching principle:** a many-to-one or one-to-one association must point to a **uniquely identified target**. A column name in an annotation does not create uniqueness on its own. You need an appropriate **`UNIQUE`/`PRIMARY KEY` constraint in the database** and a policy for keeping key values stable in the application.

## 1. Distinguishing Primary Key, Natural Key, and Alternate Unique Key

Suppose the `customer` table has:

```sql
CREATE TABLE customer (
    id            BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    display_name  VARCHAR(150) NOT NULL
);
```

The columns play different roles:

- `id` is the **primary key**; Hibernate uses it as the regular entity identifier when the Java field is annotated with `@Id`.
- `customer_code` is a **unique business key**, yet **not `@Id`**. It can be used to look up customers and serve as the target of another foreign key if the DBMS supports that constraint.
- `display_name` is not guaranteed unique and may change on demand. It is unsuitable as a target identifying a customer.

Example data:

| `id` | `customer_code` | `display_name` |
|---:|---|---|
| 501 | `CUS-HN-001` | An Company |
| 502 | `CUS-HCM-001` | Binh Company |
| 503 | `CUS-HCM-002` | Cuong Company |

A purchase order can store the customer code:

```sql
CREATE TABLE purchase_order (
    id            BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL,
    order_total   NUMERIC(15, 2) NOT NULL,
    CONSTRAINT fk_order_customer_code
        FOREIGN KEY (customer_code)
        REFERENCES customer(customer_code)
);
```

This is a foreign key referencing `customer.customer_code`, not `customer.id`.

```mermaid
flowchart LR
    O["purchase_order<br/>customer_code = CUS-HN-001"] --> FK["Foreign key<br/>customer_code"]
    FK --> U["customer.customer_code<br/>UNIQUE NOT NULL"]
    U --> C["Customer entity<br/>@Id: id = 501"]
```

Importantly, **Hibernate still identifies the `Customer` entity by `id`**, while the association to that entity uses `customer_code` to locate the related record. The concepts "entity identifier" and "column referenced by a foreign key" do not have to be identical.

### 1.1. Are "Natural Key" and "Alternate Key" Identical?

In practical usage:

- **Natural key / business key** is a value with business meaning, such as a customer code issued by a system.
- **Alternate key** is a unique set of columns different from the primary key that can identify a row.
- **Unique constraint** is the database-level enforcement protecting uniqueness.

A natural key is not automatically a valid alternate key if data contains duplicates, is nullable, or lacks a constraint. Conversely, an alternate key can be a stable technical code without necessarily being human-readable.

## 2. By Default, Entity Associations Point to the Primary Key

In JPA/Hibernate, the most common mapping is:

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;
}
```

Assuming `Customer` has `@Id Long id`, Hibernate infers the relationship:

```text
purchase_order.customer_id  ->  customer.id
```

When referencing the customer code, you must specify the target column explicitly:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "customer_code",
    referencedColumnName = "customer_code"
)
private Customer customer;
```

`name` and `referencedColumnName` belong to **opposite sides**:

| Annotation Attribute | Role | Example Value |
|---|---|---|
| `name` | Foreign key column on the table holding the association | `purchase_order.customer_code` |
| `referencedColumnName` | Referenced column on the target entity's table | `customer.customer_code` |

If `referencedColumnName` is omitted, Hibernate generally assumes the association references the primary key. Changing only `name = "customer_code"` **is not enough** to express that the target column is also `customer_code`.

## 3. Complete Example: `@ManyToOne` Pointing to a Non-`@Id` Unique Column

### 3.1. Target Entity with Separate Primary Key and Business Key

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.NaturalId;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @NaturalId
    @Column(
        name = "customer_code",
        length = 40,
        nullable = false,
        unique = true,
        updatable = false
    )
    private String customerCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {
    }

    public Customer(Long id, String customerCode, String displayName) {
        this.id = id;
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Here:

- `@Id` remains on `id`.
- `@NaturalId` is a Hibernate-specific annotation indicating `customerCode` is part of the natural identifier.
- `@Column(unique = true)` describes the single-column constraint for schema generation; **migrations/database must actually have `UNIQUE`**.
- `updatable = false` and omitting a public setter help keep the code stable after entity creation.
- `nullable = false` avoids an "unknown" natural key that is hard to use as an association target.

**`@NaturalId` does not replace `@Id`**, nor does it replace foreign key or unique constraints in the database. It provides extra metadata and Hibernate's natural-identifier lookup API.

### 3.2. Source Entity Using `referencedColumnName`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.ForeignKey;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_code",
        referencedColumnName = "customer_code",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_order_customer_code")
    )
    private Customer customer;

    @Column(name = "order_total", nullable = false)
    private BigDecimal orderTotal;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            Long id,
            Customer customer,
            BigDecimal orderTotal) {
        this.id = id;
        this.customer = customer;
        this.orderTotal = orderTotal;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getOrderTotal() {
        return orderTotal;
    }
}
```

When persisting a `PurchaseOrder` pointing to a `Customer` with `customerCode = "CUS-HN-001"`, the value stored in the orders table is the customer code:

```sql
INSERT INTO purchase_order (id, customer_code, order_total)
VALUES (9001, 'CUS-HN-001', 125000.00);
```

There is no `customer_id` column in `purchase_order` in this example. Thus, you should not assume every Hibernate entity association must use the `@Id` key as its physical foreign key.

### 3.3. Querying Through the Association

JPQL/HQL operates on Java properties:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.customer.customerCode = :code",
    PurchaseOrder.class
)
.setParameter("code", "CUS-HN-001")
.getResultList();
```

In SQL, the join may be equivalent to:

```sql
SELECT o.id, o.order_total
FROM purchase_order o
JOIN customer c ON o.customer_code = c.customer_code
WHERE c.customer_code = 'CUS-HN-001';
```

Some queries may be optimized into a direct filter on the foreign key, or Hibernate may emit different SQL. What remains semantically fixed is that the link is based on `customer_code`, not `customer.id`.

### 3.4. Finding by Natural ID Differs from Defining the Association

Hibernate provides an API to look up entities by natural identifier:

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

Customer customer = session.byNaturalId(Customer.class)
    .using("customerCode", "CUS-HN-001")
    .load();
```

This is a way to **find `Customer` by natural ID**, not the declaration defining the join for `PurchaseOrder.customer`.

- `@NaturalId` supplies metadata for natural-identifier lookup and management.
- `@JoinColumn(referencedColumnName = "customer_code")` tells the association which target table column to use.
- The `UNIQUE(customer_code)` constraint and physical foreign key enforce integrity in the database.

Do not use `@NaturalId` instead of `@JoinColumn`, and do not assume `@Column(unique = true)` alone tells the framework to join to a non-PK column.

## 4. Uniqueness Is a Mandatory Data Condition, Not Just a Naming Choice

If the `customer` table contains two rows with duplicate `customer_code`, a `purchase_order` row with that code no longer identifies a unique customer.

Invalid data example:

| `customer.id` | `customer_code` |
|---:|---|
| 501 | `CUS-001` |
| 502 | `CUS-001` |

If `purchase_order.customer_code = 'CUS-001'`, the join can return **two rows**:

```sql
SELECT o.id, c.id AS customer_id
FROM purchase_order o
JOIN customer c
  ON o.customer_code = c.customer_code
WHERE o.id = 9001;
```

With a Java property `@ManyToOne Customer customer`, Hibernate cannot treat two distinct customers as a valid single-valued association.

Therefore:

1. **Existing data must have no duplicates** under the same comparison rules the database uses.
2. **The database must enforce uniqueness** with `UNIQUE` or an equivalent key.
3. **The application must align key-issuing and modification rules** with any other systems writing data.
4. **The foreign key must reference the exact column set protected as unique**.

Running a `SELECT` check before inserting is not enough under concurrency: two transactions can concurrently see the code is absent and both insert. A database unique constraint prevents this race.

### 4.1. Target Must Be Unique; Source Does Not Have to Be Unique

With `@ManyToOne`, **many** orders are allowed to reference **one** customer:

```text
purchase_order.customer_code = CUS-001
purchase_order.customer_code = CUS-001
purchase_order.customer_code = CUS-001
                           |
                           v
                  customer.customer_code = CUS-001 (unique)
```

Do not add `unique = true` to `@JoinColumn` on the orders table if the relationship is many-to-one, because doing so would force each customer code to appear in at most one order.

**`UNIQUE` on the target table** and **`UNIQUE` on the source table's foreign key column** are two constraints with different meanings.

| Constraint | Table | Meaning |
|---|---|---|
| `UNIQUE(customer_code)` | `customer` | Each code identifies at most one customer |
| `FOREIGN KEY(customer_code)` | `purchase_order` | Each order code points to a valid customer code |
| `UNIQUE(customer_code)` | `purchase_order` | Each customer has at most one order — usually **wrong** for `@ManyToOne` |

## 5. `@OneToOne` Referencing a Non-Primary-Key Column

Suppose a customer has at most one contact preference record stored in `customer_preference`. That table uses its own primary key, yet links via `customer_code`:

```sql
CREATE TABLE customer_preference (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    contact_channel VARCHAR(20) NOT NULL,
    CONSTRAINT fk_preference_customer
        FOREIGN KEY (customer_code)
        REFERENCES customer(customer_code)
);
```

Mapping on the preference side:

```java
@Entity
@Table(name = "customer_preference")
public class CustomerPreference {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_code",
        referencedColumnName = "customer_code",
        nullable = false,
        unique = true
    )
    private Customer customer;

    @Column(name = "contact_channel", nullable = false)
    private String contactChannel;
}
```

Here there are **two distinct uniqueness properties** to distinguish:

- `customer.customer_code` must be unique to identify the customer in the **target table**.
- `customer_preference.customer_code` must be unique to guarantee **at most one preference per customer**.

If the unique constraint on `customer_preference` is omitted, the database could allow multiple preference rows pointing to the same customer, violating the one-to-one semantics declared in Java.

A bidirectional relationship can declare `@OneToOne(mappedBy = "customer")` on `Customer`, but the inverse side should not redeclare `@JoinColumn` for the same association. The owning side is the entity containing the FK column.

## 6. Referencing a Composite `UNIQUE` Column Group Instead of One Column

In a multi-tenant system, `warehouse_code` may be unique only **within each tenant**. `warehouse_code` alone does not identify a warehouse globally.

For example:

| `warehouse.id` | `tenant_id` | `warehouse_code` |
|---:|---:|---|
| 101 | 10 | `WH-01` |
| 102 | 20 | `WH-01` |
| 103 | 10 | `WH-02` |

This data is valid because the pair `(tenant_id, warehouse_code)` is unique.

DDL:

```sql
CREATE TABLE warehouse (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    warehouse_code VARCHAR(30) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    CONSTRAINT uq_warehouse_tenant_code
        UNIQUE (tenant_id, warehouse_code)
);

CREATE TABLE stock_movement (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    warehouse_code VARCHAR(30) NOT NULL,
    quantity_change INTEGER NOT NULL,
    CONSTRAINT fk_movement_warehouse_code
        FOREIGN KEY (tenant_id, warehouse_code)
        REFERENCES warehouse (tenant_id, warehouse_code)
);
```

In `warehouse`, the primary key is still just `id`. The foreign key on `stock_movement` references a **composite alternate key**, not a composite primary key.

### 6.1. Declaring the Composite Unique Constraint on the Target Entity

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
    name = "warehouse",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_warehouse_tenant_code",
        columnNames = {"tenant_id", "warehouse_code"}
    )
)
public class Warehouse {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private Long tenantId;

    @Column(
        name = "warehouse_code",
        length = 30,
        nullable = false,
        updatable = false
    )
    private String warehouseCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Warehouse() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getWarehouseCode() { return warehouseCode; }
}
```

`@Table(uniqueConstraints = ...)` describes **uniqueness of the column pair**. Do not put `@Column(unique = true)` on `tenantId` or `warehouseCode` individually, because neither column is unique by itself.

If the application needs Hibernate's composite natural-ID lookup API, you can annotate each component property with `@NaturalId` to form a multi-attribute natural ID; this is supplementary metadata and does not replace the physical composite unique constraint.

### 6.2. Declaring `@JoinColumns` on the Source Entity

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinColumns;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "stock_movement")
public class StockMovement {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id",
            nullable = false
        ),
        @JoinColumn(
            name = "warehouse_code",
            referencedColumnName = "warehouse_code",
            nullable = false
        )
    })
    private Warehouse warehouse;

    private int quantityChange;

    protected StockMovement() {}

    public Warehouse getWarehouse() { return warehouse; }
}
```

Each `@JoinColumn` defines a **pair**:

| Column in `stock_movement` | Column in `warehouse` |
|---|---|
| `tenant_id` | `tenant_id` |
| `warehouse_code` | `warehouse_code` |

Hibernate must join on **both conditions simultaneously**:

```sql
SELECT m.id, w.id AS warehouse_id, w.display_name
FROM stock_movement m
JOIN warehouse w
  ON m.tenant_id = w.tenant_id
 AND m.warehouse_code = w.warehouse_code;
```

Joining only on `warehouse_code` could match a tenant 10 movement to tenant 20's warehouse. Joining only on `tenant_id` could match multiple warehouses of the same tenant.

### 6.3. One Composite Unique Constraint Differs from Two Single Unique Constraints

| Rule | Allows tenant 10 and tenant 20 to both have `WH-01`? | Allows tenant 10 to have `WH-01` and `WH-02`? |
|---|---|---|
| `UNIQUE(tenant_id, warehouse_code)` | Yes | Yes |
| Separate `UNIQUE(tenant_id)` and `UNIQUE(warehouse_code)` | No | No |
| No UNIQUE | Yes, but allows duplicate pairs | Yes |

Therefore, when referencing a composite business key, protect **the combination**, rather than wrongly enforcing uniqueness on each component separately.

### 6.4. Portability of Associations to Composite Alternate Keys

`@JoinColumns` is a JPA annotation for multi-column associations, but **referencing non-primary-key column sets** may have varying support across providers and JPA versions. Hibernate supports several forms of associations to unique properties or natural identifiers, yet complex non-PK cases must be tested with your exact Hibernate version, dialect, and deployment schema.

If your application requires high JPA portability or must support multiple providers, **foreign keys referencing primary keys** remain less implementation-dependent. Having a composite unique constraint in the database is necessary for integrity; it does not guarantee every ORM provider accepts every form of non-PK mapping.

## 7. A Unique Column Is Not Necessarily a Stable Key

A value can be unique today and still be a **poor reference key** if it changes easily.

For example, a customer's email:

```text
customer.email = "old@example.com"
purchase_order.customer_email = "old@example.com"
```

If the customer changes their email to `"new@example.com"`, all source rows referencing the old email become a problem to handle. Depending on DBMS constraints and update policies, the database may:

- Reject the change because a foreign key still references it.
- Allow the change if `ON UPDATE CASCADE` is configured.
- Require the application to perform controlled transactional migration/synchronization.

Even when the database supports cascading updates, **Hibernate's persistence context holding old entities and associations does not automatically refresh merely because the database cascaded a column update**. You must account for caches, active transactions, external data, and integrated systems.

### 7.1. Prefer Immutable Codes Once Issued

A business key suitable as a reference target typically has these properties:

- Uniqueness enforced by the database.
- Non-`NULL` for referenced records.
- Not prone to edits for display, legal, or user-facing reasons.
- Assigned once and kept stable; old codes are never reassigned to other objects.
- Consistent data types, normalization, and comparison rules between source and target.

An immutable `customer_code` is usually far better than `email`, `display_name`, or phone number—fields that naturally change over a customer's lifecycle.

### 7.2. `@NaturalId(mutable = true)` Does Not Make Foreign Keys Safer

Hibernate provides `@NaturalId(mutable = true)` metadata for mutable natural IDs. However, **ORM-level mutability does not solve physical referential constraints**.

If a key is used as a foreign key by many tables, allowing it to change requires a thorough update plan aligned with constraints, transactions, caches, and Hibernate change tracking. In most designs, referencing a stable primary key remains simpler when business keys change frequently.

## 8. `NULL`, `UNIQUE`, and Foreign Key Validity

### 8.1. `UNIQUE` Does Not Automatically Imply `NOT NULL`

Many DBMSs permit multiple `NULL` values in a column with a unique constraint (details vary by DBMS and constraint type). If an alternate key column can be null, it cannot reliably identify a single entity.

For example:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) UNIQUE
);
```

Do not assume this constraint guarantees every customer has a code to reference. A better design when the code serves as a reference key:

```sql
customer_code VARCHAR(40) NOT NULL UNIQUE
```

### 8.2. Optional Foreign Keys Can Be `NULL` on the Source Table

For an optional association:

```java
@ManyToOne(optional = true)
@JoinColumn(
    name = "customer_code",
    referencedColumnName = "customer_code",
    nullable = true
)
private Customer customer;
```

`purchase_order.customer_code = NULL` can represent an order not yet linked to a customer. This **does not require** `customer.customer_code` to also be nullable. On the contrary, the target should remain `NOT NULL UNIQUE` so every concrete code identifies a clear target.

### 8.3. Composite Alternate Keys with Nullable Components

With `UNIQUE(tenant_id, warehouse_code)`, some DBMSs allow duplicate pairs containing `NULL` depending on their null semantics. When both columns participate in business identity and foreign keys, declare them `NOT NULL` on the target table.

On the source table, if the association is optional, both columns may be nullable. However, a composite foreign key typically does not prevent partially `NULL` pairs under common `MATCH SIMPLE` rules.

You can add a check constraint:

```sql
ALTER TABLE stock_movement
ADD CONSTRAINT ck_movement_warehouse_pair
CHECK (
    (tenant_id IS NULL AND warehouse_code IS NULL)
    OR
    (tenant_id IS NOT NULL AND warehouse_code IS NOT NULL)
);
```

If `tenant_id` is a mandatory tenant identifier for the movement itself, allowing it to be `NULL` is likely invalid even when the warehouse is optional. In that case, **redesign the referenced columns or nullability policy** so tenant identity never becomes ambiguous—for example, keeping separate columns for tenant scope and optional warehouse code, or referencing the warehouse primary key.

## 9. Column Names, Data Types, and Comparison Rules Must Match

Hibernate determines joins from metadata, while the DBMS enforces constraints using **actual SQL types and comparison rules**.

For customer code:

```text
customer.customer_code       VARCHAR(40)
purchase_order.customer_code VARCHAR(40)
```

Align the following:

1. **Data type:** `VARCHAR` with `VARCHAR`, with sufficient length for business codes.
2. **Collation / case sensitivity:** are `CUS-001` and `cus-001` considered duplicates?
3. **Normalization:** are extra whitespace, mixed casing, or Unicode equivalents allowed?
4. **Encoding and DBMS:** do test and production environments share identical semantics?
5. **Indexes and constraints:** does the target column have the exact unique index/constraint form that a foreign key can reference?

For instance, if Java compares strings case-sensitively while the database uses a case-insensitive collation, the application and DB may disagree on whether two codes are distinct. Standardize normalization rules **before persisting**.

**Not every expression-based unique index is a valid foreign key target.** For example, a unique index on `lower(email)` does not mean you can declare `FOREIGN KEY(email) REFERENCES customer(lower(email))` as a standard FK. If you need to join on a normalized value, store **a physical normalized code column** with an explicit unique constraint and reference that column.

### 9.1. Checking Uniqueness with SQL

Before creating a unique constraint on existing data:

```sql
SELECT customer_code, COUNT(*) AS occurrences
FROM customer
GROUP BY customer_code
HAVING COUNT(*) > 1;
```

If the code is mandatory:

```sql
SELECT COUNT(*) AS missing_codes
FROM customer
WHERE customer_code IS NULL;
```

Evaluate how `GROUP BY` compares strings under the database's collation. If the application will normalize codes by trimming/uppercasing, check duplicates **under the intended normalized form**, not solely the old raw values.

## 10. Entity Persistence Lifecycle and the Role of Cascades

When using a non-PK association:

```java
Customer customer = entityManager.find(Customer.class, 501L);

PurchaseOrder order = new PurchaseOrder(
    9001L,
    customer,
    new BigDecimal("125000.00")
);

entityManager.persist(order);
```

Hibernate uses the association metadata to write the matching customer code into `purchase_order.customer_code`. In this example, `customer` is an existing entity with a valid `customerCode`.

Key reminders:

- `@ManyToOne` **does not cascade persist by default** to the parent entity.
- `CascadeType.PERSIST` should not be enabled carelessly on a many-orders-to-one-customer relation, because an order normally does not own customer creation lifecycle.
- Business-key associations must guarantee **the target value is already validly assigned** before writing the foreign key.
- The database foreign key is the final constraint preventing writes of codes missing from the target table.

If the application creates a new `Customer` and persists a `PurchaseOrder` in the same transaction, operation ordering and identifier generation/cascading must be valid. You cannot use a foreign key pointing to an unsaved code expecting the database to infer the target row.

### 10.1. Do Not Blindly Assign an ID-Only Proxy Expecting the Business Key to Always Be Available

For primary-key associations, `EntityManager.getReference` often creates a reference by ID without loading the full entity. For **non-PK unique-key associations**, Hibernate may need the actual code value of the target entity to populate the FK. Having only the Java `id` is not always enough to supply `customer_code` in an `INSERT` without additional data access.

If an input use case starts with only the customer code, a clean approach is querying the customer by code in the appropriate unit of work, verifying existence, and assigning the association. Choosing the optimal API depends on your Hibernate version and actual mapping; do not assume non-PK associations share every optimization characteristic of PK-targeted associations.

## 11. Portability Between JPA and Hibernate

`@JoinColumn` and `@JoinColumns` are standard Jakarta Persistence annotations. However, using `referencedColumnName` to target **non-primary-key columns**, especially composite alternate keys, is an area requiring **portability attention**.

Hibernate supports several forms of associations to unique keys/natural keys that other JPA providers may support only partially or handle differently. Compatibility also depends on:

- Hibernate and Jakarta Persistence versions in use.
- Column mappings, column overrides, and identifier mappings.
- Relationship kind (`@ManyToOne`, `@OneToOne`, join tables).
- Hibernate Dialect, JDBC metadata, and DBMS DDL/constraints.
- Features like natural-id caching, mutable natural IDs, or composite keys.

**Do not deduce "syntactically valid annotation" means "every JPA provider interprets it identically."** For systems requiring provider independence, pointing FKs to `@Id` remains the safest, most universal approach.

For a committed Hibernate system, non-PK mapping can be a sensible choice when legacy schemas or data contracts demand referencing by code. In that case, document the dependency and verify against the exact target database and mapping.

## 12. Query and Cache Optimization When Using Business Keys

### 12.1. Indexes on Both Sides

A unique constraint on `customer.customer_code` is usually backed by an index or equivalent structure in the DBMS. Nevertheless, **an index on the source table** `purchase_order.customer_code` may still be needed to query all orders for a customer.

For example:

```sql
CREATE INDEX idx_order_customer_code
ON purchase_order(customer_code);
```

Not every DBMS automatically indexes foreign key columns on the source table. As orders grow rapidly, filtering or joining on `customer_code` should be verified via execution plans.

With a composite unique key `(tenant_id, warehouse_code)`, index column order can affect queries filtering solely on `tenant_id`. Design indexes around actual query predicates, not just Java mappings.

### 12.2. Natural-ID Cache Does Not Replace Uniqueness

Hibernate offers natural-ID caching in suitable configurations, such as `@NaturalIdCache` alongside an enabled and configured second-level cache.

Caching can accelerate lookups from natural ID to entity identifier. However, it **does not**:

- Create a `UNIQUE` constraint in the database in place of a migration.
- Turn a mutable code into an immutable one.
- Prevent other applications from writing duplicate data.
- Replace foreign key constraints.
- Automatically fix data when business codes change in external systems.

Separate lookup optimization from relationship correctness. Uniqueness and referential integrity are data rules, not caching features.

### 12.3. Fetch Plans Remain a Separate Concern

A `@ManyToOne` targeting a business key can be configured as `LAZY`, yet actual queries, proxies, natural-key resolution timing, and Hibernate version may trigger extra SQL. When performance matters, measure query counts and execution plans rather than relying solely on `fetch = FetchType.LAZY`.

If an endpoint only needs the customer code from the orders table, a projection selecting the FK column or a DTO may be better than loading full `Customer` entities.

## 13. When the Schema Already Uses a PK Foreign Key but You Want Business-Key Lookups

Simply querying frequently by `customer_code` does not mean you must switch the physical foreign key from `customer_id` to the code.

A common model:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

Mapping keeps the ID-based FK:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

The application can still filter orders by natural key:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.customer.customerCode = :code",
    PurchaseOrder.class
)
.setParameter("code", "CUS-HN-001")
.getResultList();
```

Hibernate generates the appropriate join/query without migrating the physical foreign key to `customer_code`.

This is usually **less coupled to business-key stability**:

- The database links via an immutable `id` key.
- `customer_code` can still be used for lookups, input validation, or integrations.
- If a code ever changes, order foreign keys do not have to change.

**Choose a non-PK association only with concrete justification:** legacy schemas already using business keys, external system compatibility requirements, genuinely immutable identifier rules, or specific relational constraints.

## 14. Migrating from an ID Foreign Key to a Code Foreign Key

Suppose `purchase_order.customer_id` currently references `customer.id`, but a legacy integration requires switching to `purchase_order.customer_code`.

Do not change annotations and drop `customer_id` immediately. The migration typically needs staged steps.

### 14.1. Normalize and Protect the Target Code

First:

- Verify every referenced `customer` has a `customer_code`.
- Locate duplicate codes or casing-only differences if normalization is required.
- Clean anomalous data.
- Add appropriate `NOT NULL`/`UNIQUE` on `customer.customer_code`.
- Decide whether codes may change after issuance.

Verification query:

```sql
SELECT customer_code, COUNT(*)
FROM customer
GROUP BY customer_code
HAVING COUNT(*) > 1;
```

### 14.2. Add Source Column and Backfill

```sql
ALTER TABLE purchase_order
ADD COLUMN customer_code VARCHAR(40);

UPDATE purchase_order o
SET customer_code = (
    SELECT c.customer_code
    FROM customer c
    WHERE c.id = o.customer_id
);
```

The correlated-subquery backfill SQL is illustrative only. On large tables, use a DBMS-appropriate batched strategy and control lock duration.

Check for missing values:

```sql
SELECT COUNT(*) AS missing_codes
FROM purchase_order
WHERE customer_code IS NULL;
```

### 14.3. Add Constraints and Roll Out Application Changes in Stages

Once backfill succeeds, add the new foreign key:

```sql
ALTER TABLE purchase_order
ADD CONSTRAINT fk_order_customer_code
FOREIGN KEY (customer_code)
REFERENCES customer(customer_code);
```

If the code is mandatory and all rows are populated, add `NOT NULL` per your migration plan.

During rolling deployments, older application instances may still write `customer_id` while newer ones read `customer_code`. Design a **dual-write/compatible phase** or transition mechanism so new rows never populate only one of the two columns.

Only after:

- All read/write paths use the new column.
- Existing and in-flight transition data are synchronized.
- Reports, jobs, and integrated systems no longer need the old column.
- A clear rollback plan is ready.

... should you consider dropping `customer_id` and the old foreign key. DDL operations should be managed by migration tools per project policy.

### 14.4. Migrating in the Reverse Direction

If moving from a business-key FK back to a PK FK:

1. Add `customer_id` on the source table.
2. Backfill by joining the referenced code to `customer.id`.
3. Detect unmatched codes and orphan rows before adding constraints.
4. Create the FK to `customer(id)`.
5. Switch mappings/application code to the ID column.
6. Drop the old code FK once all consumers have switched.

This direction separates "relational link identity" from display codes that may change.

## 15. Troubleshooting and Data Checks for Non-PK References

| Symptom | Likely Cause | What to Check |
|---|---|---|
| Hibernate reports referenced column not found | `referencedColumnName` uses a Java property name instead of the SQL column name | Cross-check `@Column` and naming strategy |
| Mapping starts up, but association points to wrong row | Duplicate codes or missing composite-key component in join | Verify unique constraints and complete join conditions |
| Database refuses to create foreign key | Target column lacks suitable unique constraint, incompatible type/collation, or orphan data | Inspect DDL and DBMS diagnostics |
| Saving new order fails with foreign key violation | Customer code does not exist, changed, or mistyped | Query target table for the actual code |
| `@OneToOne` returns unexpected results | Source table lacks unique constraint on FK | Add constraint enforcing proper cardinality |
| Multiple source rows cannot point to the same customer | Accidentally set `unique = true` on source FK in `@ManyToOne` | Remove wrong unique constraint on source; keep UNIQUE on target |
| Hibernate reports repeated column mapping | Both scalar code field and association map the same writable column | Keep one writable mapping and mark the other read-only if needed |
| Changing customer code breaks updates | Code is referenced by other tables | Keep codes immutable or design controlled migrations/cascades |
| App works on one DBMS, fails on another | Differences in collation, nullable uniques, or alternate-key FK support | Verify schema and Hibernate Dialect on target environment |
| JPQL query finds no data | Confused entity/property names with SQL column names | Use proper Java paths; inspect Hibernate-generated SQL |

### 15.1. Diagnosing Broken Associations with SQL

For the order and customer example:

```sql
-- Find source codes not matching any target code.
SELECT o.id, o.customer_code
FROM purchase_order o
LEFT JOIN customer c
  ON o.customer_code = c.customer_code
WHERE o.customer_code IS NOT NULL
  AND c.id IS NULL;

-- Find duplicate target codes.
SELECT customer_code, COUNT(*) AS cnt
FROM customer
GROUP BY customer_code
HAVING COUNT(*) > 1;
```

If the database already enforces valid foreign keys and unique constraints, such violations cannot occur via normal SQL operations. These checks are especially valuable **before migrations** or when auditing unconstrained legacy schemas.

For a composite alternate key:

```sql
SELECT m.id, m.tenant_id, m.warehouse_code
FROM stock_movement m
LEFT JOIN warehouse w
  ON m.tenant_id = w.tenant_id
 AND m.warehouse_code = w.warehouse_code
WHERE w.id IS NULL;
```

If the relation is optional, exclude rows where the FK pair is `NULL` per business rules. The query above is a general diagnostic and does not classify every null combination.

## 16. Anti-Patterns to Avoid

### 16.1. "The data has no duplicates right now, so we don't need UNIQUE"

Insufficient. Duplicates can appear on the next insert, race between two transactions, import job, or integration bug. **A unique constraint is part of the data contract**, not an optional optimization.

### 16.2. "`@JoinColumn(unique = true)` makes the target column unique"

Incorrect. `unique = true` on `@JoinColumn` describes a constraint on the **join column in the source table**, altering relationship cardinality. Target uniqueness must be declared on the target table and exist physically in the database.

### 16.3. "Having `@NaturalId` means we don't need `referencedColumnName`"

Incorrect. When an association must point to a non-PK column, specify the target column explicitly in join metadata. `@NaturalId` and `referencedColumnName` serve two different responsibilities.

### 16.4. "Put individual unique constraints on each column of a composite key"

If `(tenant_id, warehouse_code)` is unique **as a pair**, putting separate `UNIQUE` constraints on `tenant_id` and `warehouse_code` blocks valid data. Protect **the pair together** and join on both columns.

### 16.5. "Email has UNIQUE, so it's safe as an FK"

Not necessarily. Emails often change, can be normalized inconsistently, and carry privacy/security implications. Using email as an FK spreads email changes across many tables and transactions. A surrogate `id` is usually far more durable.

### 16.6. "Hibernate will automatically fix the schema to match annotations"

Incorrect. With `ddl-auto=validate` or migration-managed schemas, Hibernate does not create missing `UNIQUE`/FK constraints. Even with schema auto-generation enabled, DBMS and version limits apply.

### 16.7. "A DB unique constraint is enough for every JPA/Hibernate provider"

Database constraints ensure **integrity**, not that every JPA provider supports all non-PK mapping variations. Verify your Hibernate version and test exact behavior against your application's schema.

## 17. Practice Exercise: Mapping Devices by Plant-Scoped Unique Code

A plant has many devices; `device_code` is unique only **within a plant**. Each device measurement is recorded in `measurement`.

DDL:

```sql
CREATE TABLE device (
    id BIGINT PRIMARY KEY,
    plant_code VARCHAR(20) NOT NULL,
    device_code VARCHAR(30) NOT NULL,
    model_name VARCHAR(100),
    CONSTRAINT uq_device_plant_code
        UNIQUE (plant_code, device_code)
);

CREATE TABLE measurement (
    id BIGINT PRIMARY KEY,
    plant_code VARCHAR(20) NOT NULL,
    device_code VARCHAR(30) NOT NULL,
    reading_value NUMERIC(12, 4) NOT NULL,
    CONSTRAINT fk_measurement_device
        FOREIGN KEY (plant_code, device_code)
        REFERENCES device(plant_code, device_code)
);
```

Target entity `Device` still uses a single primary key:

```java
@Entity
@Table(
    name = "device",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_device_plant_code",
        columnNames = {"plant_code", "device_code"}
    )
)
public class Device {

    @Id
    private Long id;

    @Column(name = "plant_code", nullable = false)
    private String plantCode;

    @Column(name = "device_code", nullable = false)
    private String deviceCode;

    private String modelName;
}
```

### 17.1. Requirements

1. Declare `Measurement.device` as a `@ManyToOne` referencing the code pair instead of `device.id`.
2. Explain why joining solely on `device_code` can be wrong.
3. Explain why the unique constraint must cover the **pair** `(plant_code, device_code)`.
4. If each device could have at most one measurement, how would the relation and source-table constraint change?
5. If operators can rename device codes, should the code still be used as a foreign key?

### 17.2. Reference Answer and Mapping

```java
@Entity
@Table(name = "measurement")
public class Measurement {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "plant_code",
            referencedColumnName = "plant_code",
            nullable = false
        ),
        @JoinColumn(
            name = "device_code",
            referencedColumnName = "device_code",
            nullable = false
        )
    })
    private Device device;

    @Column(name = "reading_value", nullable = false)
    private BigDecimal readingValue;
}
```

This snippet requires Jakarta Persistence and `java.math.BigDecimal` imports as in prior examples.

- `@JoinColumns` pairs `measurement.plant_code → device.plant_code` and `measurement.device_code → device.device_code`.
- Using only `device_code` confuses devices sharing the same code across different plants.
- `UNIQUE(plant_code, device_code)` is the correct constraint; neither column should be unique independently.
- For one-to-one, switch to `@OneToOne` and also place `UNIQUE(plant_code, device_code)` **on the `measurement` table** so each device has at most one measurement; verify whether that truly fits recording multiple readings over time.
- If device codes change easily, consider storing `measurement.device_id` referencing `device.id`, while retaining the unique constraint on `(plant_code, device_code)` for business-code lookup and validation.

### 17.3. Verification Query

JPQL using property names:

```java
List<Measurement> measurements = entityManager.createQuery(
    "select m from Measurement m " +
    "where m.device.plantCode = :plant " +
    "and m.device.deviceCode = :device",
    Measurement.class
)
.setParameter("plant", "PLANT-01")
.setParameter("device", "D-007")
.getResultList();
```

In Java, `plantCode` and `deviceCode` are properties of `Device`. In SQL, the join uses the two column pairs `plant_code`/`device_code` defined by the mapping.

## 18. Key Principles to Remember

- **The target entity's `@Id` does not have to be the physical column every foreign key references**, but non-PK references must be designed deliberately and verified against Hibernate/provider support.
- **`@JoinColumn(name = ..., referencedColumnName = ...)`** explicitly identifies source and target columns when joining to an alternate unique key.
- **`@JoinColumns`** specifies multiple column pairs for composite unique keys; it must include every component establishing uniqueness.
- **`@NaturalId`** is Hibernate metadata/lookup capability; it does not replace `@Id`, `@JoinColumn`, or actual unique constraints.
- **Uniqueness must be enforced by the database**, especially under concurrent transactions, multiple applications, or batch writers.
- **Unique on the target table and unique on the source table mean different things**: `@ManyToOne` does not want unique on the source FK, whereas `@OneToOne` generally does.
- **Business keys should be stable, non-null, and consistently compared**; merely "currently having no duplicates" is not enough.
- **Composite alternate keys need a constraint over the full column group**, not misplaced individual unique constraints.
- **Changing a referenced code is a data change**, not just refactoring a Java property name.
- **Migrations and version compatibility** must be planned when moving FKs from PK to non-PK or vice versa.

When considering a Hibernate association to a non-primary-key column, verify in order: **does the target column genuinely identify one unique row → does the database enforce the constraint → is the value stable and non-null → does `@JoinColumn(s)` map all columns accurately → do your Hibernate version and DBMS support that mapping**. Following this checklist lets you leverage business keys without sacrificing referential integrity or entity-graph consistency.
