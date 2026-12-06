# `@JoinColumn`, `@JoinColumns`, and composite key references in Hibernate

In Hibernate's ORM architecture, a single-valued association (*to-one association*) allows one entity to hold a reference to **one** other entity. Two common JPA annotations are `@ManyToOne` and `@OneToOne`. When translating this relationship to the relational model, Hibernate must know **where the foreign key column resides** and **which columns of the target table are referenced**.

`@JoinColumn` describes a single column participating in the join. `@JoinColumns` groups multiple `@JoinColumn` annotations to represent a join consisting of **multiple column pairs**, especially when the target entity uses a **composite primary key**.

A correct relationship must be consistent across three layers:

1. **Java:** the reference property has an entity type and is annotated with the relationship annotation.
2. **Hibernate/JPA:** metadata identifies the column pairs connecting the two tables.
3. **Database:** the columns exist, data types are compatible, and appropriate foreign key/unique constraints exist.

This lesson uses Java examples with `jakarta.persistence.*` and relational SQL. Table names, column names, and SQL queries are shown for clarity; the actual SQL Hibernate emits depends on the Hibernate Dialect, naming strategy, and DBMS version.

## 1. Visualizing where `@JoinColumn` sits

Suppose a customer has many orders, while **each order belongs to only one customer**:

```text
customer
+------+----------+
| id   | name     |
+------+----------+
| 11   | Lan      |
| 12   | Minh     |
+------+----------+

purchase_order
+------+-------------+-------------+
| id   | customer_id | order_code  |
+------+-------------+-------------+
| 201  | 11          | PO-201      |
| 202  | 11          | PO-202      |
| 203  | 12          | PO-203      |
+------+-------------+-------------+
```

The `PurchaseOrder.customer` relationship is a `@ManyToOne`. The foreign key `customer_id` lives in the `purchase_order` table and references `customer.id`.

```mermaid
flowchart LR
    P["PurchaseOrder<br/>@ManyToOne Customer customer"] --> J["@JoinColumn<br/>name = customer_id<br/>referencedColumnName = id"]
    J --> F["purchase_order.customer_id"]
    F --> C["customer.id<br/>PRIMARY KEY"]
```

In Java, instead of storing a numeric `customerId` and manually querying the `customer` table, the entity can reference `Customer` directly:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne
    @JoinColumn(name = "customer_id", referencedColumnName = "id")
    private Customer customer;
}
```

Hibernate relies on the mapping to read `customer_id` and locate the `Customer` entity with the matching `id`.

**`@JoinColumn` does not create an association property on its own.** The relationship annotation, such as `@ManyToOne` or `@OneToOne`, defines the association's semantics; `@JoinColumn` describes how the association uses SQL columns.

## 2. Key attributes of `@JoinColumn`

Typical syntax:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "customer_id",
    referencedColumnName = "id",
    nullable = false,
    foreignKey = @ForeignKey(name = "fk_order_customer")
)
private Customer customer;
```

| Attribute | Role | Notes |
|---|---|---|
| `name` | Name of the join column on the **foreign-key-holding table** in standard association examples | E.g. `purchase_order.customer_id` |
| `referencedColumnName` | Name of the column on the **referenced entity's table** | E.g. `customer.id` |
| `nullable` | Describes whether the join column allows SQL `NULL` | Must align with deployed constraints |
| `unique` | Requests a unique constraint on the join column during DDL generation | Use carefully, especially with `@OneToOne` |
| `insertable` | Indicates whether this mapping participates in writing the column in `INSERT` | Defaults to `true` |
| `updatable` | Indicates whether this mapping participates in updating the column in `UPDATE` | Defaults to `true` |
| `columnDefinition` | Custom SQL definition for the column, typically DBMS-specific | Reduces mapping portability if overused |
| `foreignKey` | Names or describes foreign key constraint generation for schema tools | Does not replace a real FK in the DB |
| `table` | Specifies the table owning the join column in certain multi-table mappings | Usually unnecessary for the primary table |

### 2.1. Distinguishing `name` and `referencedColumnName`

With:

```java
@JoinColumn(
    name = "buyer_ref",
    referencedColumnName = "id"
)
private Customer buyer;
```

we read it as:

```text
Table containing the association: buyer_ref
                                      |
                                      +----> Table customer: id
```

Do not swap the two names. `name` points to the column on the side **owning the association**, while `referencedColumnName` points to the column on the **target side**.

This is the standard interpretation when an association is mapped via a foreign key in the entity table holding the property. Some mappings like join tables or secondary tables have different configurations; inspect the annotations and their placement in specific cases.

### 2.2. When can `referencedColumnName` be omitted?

If the join references the **single primary key** of the target entity, `referencedColumnName` can usually be inferred. For a `Customer` entity with `@Id Long id`:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

Hibernate understands `customer_id` references `Customer`'s primary key. Writing `referencedColumnName = "id"` explicitly helps readers identify the target column, though it is not required in this single-key example.

Do not assume Hibernate can always infer each column of a composite key if you provide only one `@JoinColumn`. When the target key has multiple columns, you normally must specify **all column pairs** using `@JoinColumns`.

### 2.3. `optional = false` vs. `nullable = false`

`@ManyToOne(optional = false)` expresses that the association must not be absent at the JPA model layer. `@JoinColumn(nullable = false)` expresses that `NULL` is disallowed in the foreign key column.

Example:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

These two settings complement each other but are not identical:

- `optional = false` sits in association metadata.
- `nullable = false` sits in join-column metadata.
- The actual `NOT NULL` constraint in the database is the final line of defense across all write paths, including SQL outside Hibernate.

Do not merely change the Java annotation and assume an existing database column updates automatically. If the schema is managed by Flyway/Liquibase, create the corresponding migration.

## 3. Mapping `@ManyToOne` with a single foreign key

A fuller example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    private String name;

    protected Customer() {}

    public Long getId() {
        return id;
    }
}

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    private String orderCode;

    protected PurchaseOrder() {}

    public Customer getCustomer() {
        return customer;
    }
}
```

Equivalent DDL:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200)
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(50),
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

Hibernate may generate a SQL join:

```sql
SELECT o.id, o.customer_id, c.id, c.name
FROM purchase_order o
JOIN customer c ON o.customer_id = c.id
WHERE o.id = ?;
```

Actual SQL may not join immediately if the relation is lazy and has not been accessed yet. `@JoinColumn` specifies the **logical join condition between tables**; when Hibernate loads the association depends on fetch strategy and the query.

## 4. `@OneToOne`: still a join column, yet requires uniqueness

In a one-to-one relationship, an `Account` record has at most one `AccountProfile`, and an `AccountProfile` belongs to at most one `Account`.

The schema typically places the foreign key in the profile table:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY
);

CREATE TABLE account_profile (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL,
    bio VARCHAR(500),
    CONSTRAINT uq_account_profile_account UNIQUE (account_id),
    CONSTRAINT fk_account_profile_account
        FOREIGN KEY (account_id) REFERENCES account(id)
);
```

Owning-side mapping:

```java
@Entity
@Table(name = "account_profile")
public class AccountProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private Account account;
}
```

Here:

- `@OneToOne` describes cardinality.
- `account_profile.account_id` is the foreign key.
- `UNIQUE(account_id)` lets the database enforce that each account has at most one profile.

A foreign key **without UNIQUE** can allow multiple profiles to point to the same account, effectively behaving like `many-to-one` in the data even though Java declares `@OneToOne`.

### 4.1. Association ownership and `mappedBy`

If a bidirectional relationship is desired:

```java
// In AccountProfile — owning side, holding the FK column:
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "account_id", unique = true)
private Account account;

// In Account — inverse side:
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
```

`mappedBy = "account"` references the **Java property name** `AccountProfile.account`. The inverse side uses `mappedBy` and does not declare another `@JoinColumn` that creates a second foreign key.

Determine which side holds the foreign key column from the schema before choosing where to place `@JoinColumn`. If the application uses a unidirectional relationship, declaring an inverse field is unnecessary.

## 5. When the target entity has a composite primary key

Consider a multi-tenant system. Each order is identified by the **pair** `(tenant_id, order_no)`. `order_no` can repeat across tenants, so `order_no` alone cannot uniquely identify an order.

```text
purchase_order
+-----------+----------+-----------+
| tenant_id | order_no | status    |
+-----------+----------+-----------+
| 10        | 1001     | CREATED   |
| 20        | 1001     | PAID      |
| 10        | 1002     | PAID      |
+-----------+----------+-----------+
Primary key: (tenant_id, order_no)
```

Suppose the `shipment` table has its own primary key `id` and two columns to reference the exact order:

```text
shipment
+----+-----------------+----------------+---------------+
| id | order_tenant_id | order_number   | tracking_code |
+----+-----------------+----------------+---------------+
|  1 | 10              | 1001           | TRK-001       |
|  2 | 20              | 1001           | TRK-002       |
+----+-----------------+----------------+---------------+
Foreign key: (order_tenant_id, order_number)
    -> purchase_order(tenant_id, order_no)
```

Recording only `order_number = 1001` leaves the system unable to tell whether the shipment belongs to tenant 10 or tenant 20. The join must use **both columns together**.

```mermaid
flowchart LR
    subgraph S["shipment"]
      A["order_tenant_id"]
      B["order_number"]
    end
    subgraph P["purchase_order — Composite PK"]
      C["tenant_id"]
      D["order_no"]
    end
    A -->|"first pair"| C
    B -->|"second pair"| D
```

## 6. Defining the target entity with `@EmbeddedId`

Before declaring the association, create the composite key for `PurchaseOrder`. A common JPA approach uses `@Embeddable` combined with `@EmbeddedId`.

### 6.1. The `PurchaseOrderId` class

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class PurchaseOrderId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_no", nullable = false)
    private Long orderNo;

    protected PurchaseOrderId() {
        // For JPA/Hibernate key instantiation.
    }

    public PurchaseOrderId(Long tenantId, Long orderNo) {
        this.tenantId = tenantId;
        this.orderNo = orderNo;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public Long getOrderNo() {
        return orderNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PurchaseOrderId)) return false;

        PurchaseOrderId that = (PurchaseOrderId) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(orderNo, that.orderNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderNo);
    }
}
```

Both fields participate in `equals/hashCode` so key objects with the same values are treated as the same identifier. In practice, **never arbitrarily mutate components of a primary key while the entity is managed by Hibernate**.

### 6.2. The `PurchaseOrder` entity

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @EmbeddedId
    private PurchaseOrderId id;

    @Column(name = "status", length = 30)
    private String status;

    protected PurchaseOrder() {}

    public PurchaseOrder(PurchaseOrderId id, String status) {
        this.id = id;
        this.status = status;
    }

    public PurchaseOrderId getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

On this entity, Hibernate knows the primary key consists of **two columns**: `tenant_id` and `order_no`. `tenant_id` on the target table is not an independent primary key; likewise, `order_no` is not an independent primary key.

## 7. `@JoinColumns` references all components of the composite key

Now map `Shipment.order` to `PurchaseOrder`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinColumns;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "shipment")
public class Shipment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "order_tenant_id",
            referencedColumnName = "tenant_id",
            nullable = false
        ),
        @JoinColumn(
            name = "order_number",
            referencedColumnName = "order_no",
            nullable = false
        )
    })
    private PurchaseOrder order;

    private String trackingCode;

    protected Shipment() {}

    public Shipment(PurchaseOrder order, String trackingCode) {
        this.order = order;
        this.trackingCode = trackingCode;
    }

    public PurchaseOrder getOrder() {
        return order;
    }
}
```

Each annotation describes **one column pair**:

| Column in `shipment` — `name` | Column in `purchase_order` — `referencedColumnName` |
|---|---|
| `order_tenant_id` | `tenant_id` |
| `order_number` | `order_no` |

Hibernate can generate an equivalent join condition:

```sql
SELECT s.id, s.tracking_code, o.status
FROM shipment s
JOIN purchase_order o
  ON s.order_tenant_id = o.tenant_id
 AND s.order_number = o.order_no;
```

**Never omit the `tenant_id` column from the join** when `order_no` is unique only within a single tenant. If one component is missing, the join can return wrong multiple rows, or mapping initialization will fail because it does not reference a valid full key.

### 7.1. Corresponding DDL

```sql
CREATE TABLE purchase_order (
    tenant_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    status VARCHAR(30),
    CONSTRAINT pk_purchase_order
        PRIMARY KEY (tenant_id, order_no)
);

CREATE TABLE shipment (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_tenant_id BIGINT NOT NULL,
    order_number BIGINT NOT NULL,
    tracking_code VARCHAR(100),
    CONSTRAINT fk_shipment_order
        FOREIGN KEY (order_tenant_id, order_number)
        REFERENCES purchase_order (tenant_id, order_no)
);
```

Identity column syntax varies by DBMS. The key aspect of the schema is having **a single composite foreign key constraint** comprising both columns, matching the target table's key.

In addition, each column pair must have compatible data types: `shipment.order_tenant_id` compatible with `purchase_order.tenant_id`, and `shipment.order_number` compatible with `purchase_order.order_no`. Compatibility involves not just `Long` in Java, but also the actual SQL column definitions.

### 7.2. Why declare both `name` and `referencedColumnName` on each column?

With `@JoinColumns`, JPA requires explicitly specifying **both `name` and `referencedColumnName` for each `@JoinColumn`**. This removes ambiguity when multiple columns must be paired.

Misconfigured example:

```java
// Wrong or incomplete for a composite key:
@ManyToOne
@JoinColumns({
    @JoinColumn(name = "order_tenant_id"),
    @JoinColumn(name = "order_number")
})
private PurchaseOrder order;
```

This mapping omits the corresponding target columns. When you use different column names in the two tables, Hibernate cannot safely infer which column pairs with which based solely on declaration order or Java field names.

**`referencedColumnName` uses the SQL column name of the target entity**, such as `tenant_id`; do not use Java paths like `id.tenantId` or property names like `tenantId` when the mapped column name is `tenant_id`.

### 7.3. Column pair ordering

The column order shown in declarations should stay consistent with constraints and the schema for readability. What determines **mapping semantics** is that each `name ↔ referencedColumnName` pair is correct.

At the DDL level, composite foreign keys are declared with matching column lists in corresponding order. When designing indexes and optimizing queries, column order can also impact performance, especially for filter predicates matching the leading prefix of a composite index.

## 8. Querying and using an association to a composite key

With the `Shipment` entity, the business layer does not need to manually assemble two key values into SQL to locate the order:

```java
Shipment shipment = entityManager.find(Shipment.class, shipmentId);

PurchaseOrder order = shipment.getOrder();
PurchaseOrderId orderId = order.getId();

Long tenantId = orderId.getTenantId();
Long orderNo = orderId.getOrderNo();
```

Accessing `order.getId()` and other properties may be affected by lazy loading and proxies. Do not use detached entities to access unloaded lazy data without an active session.

### 8.1. JPQL filtering by individual key components

```java
List<Shipment> shipments = entityManager.createQuery(
    "select s from Shipment s " +
    "where s.order.id.tenantId = :tenantId " +
    "and s.order.id.orderNo = :orderNo",
    Shipment.class
)
.setParameter("tenantId", 10L)
.setParameter("orderNo", 1001L)
.getResultList();
```

In JPQL, `s.order.id.tenantId` is a **Java property path**. In the SQL Hibernate generates, the join uses the columns declared in `@JoinColumns`.

You can also query directly by the entity if you want to express the association directly:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    new PurchaseOrderId(10L, 1001L)
);

List<Shipment> shipments = entityManager.createQuery(
    "select s from Shipment s where s.order = :order",
    Shipment.class
)
.setParameter("order", order)
.getResultList();
```

`@ManyToOne` in this example has no default cascading. When creating a shipment pointing to an order, reference an already existing `PurchaseOrder` or one managed under a valid lifecycle; do not assume `persist(shipment)` automatically persists the order.

### 8.2. Fetch join to load the association when needed

```java
Shipment shipment = entityManager.createQuery(
    "select s from Shipment s " +
    "join fetch s.order " +
    "where s.id = :shipmentId",
    Shipment.class
)
.setParameter("shipmentId", shipmentId)
.getSingleResult();
```

`join fetch` lets Hibernate load `Shipment` and `PurchaseOrder` in the same query. This is a decision about **how data is loaded**, without changing the foreign key mapping defined by `@JoinColumns`.

`FetchType.LAZY` on a to-one association is a hint about load timing; exact behavior depends on Hibernate, bytecode enhancement/proxies, the query, and transaction context.

## 9. What if the target entity uses `@IdClass`?

`@JoinColumns` does not depend on whether the target entity uses `@EmbeddedId` or `@IdClass`. It links **SQL columns**, not Java key class names directly.

You can describe the target key with `@IdClass`:

```java
import java.io.Serializable;
import java.util.Objects;

public class PurchaseOrderPk implements Serializable {
    private Long tenantId;
    private Long orderNo;

    public PurchaseOrderPk() {}

    public PurchaseOrderPk(Long tenantId, Long orderNo) {
        this.tenantId = tenantId;
        this.orderNo = orderNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PurchaseOrderPk)) return false;
        PurchaseOrderPk that = (PurchaseOrderPk) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(orderNo, that.orderNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderNo);
    }
}
```

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
@IdClass(PurchaseOrderPk.class)
public class PurchaseOrderByIdClass {

    @Id
    @Column(name = "tenant_id")
    private Long tenantId;

    @Id
    @Column(name = "order_no")
    private Long orderNo;

    protected PurchaseOrderByIdClass() {}
}
```

This is **an alternative** to the `PurchaseOrder` entity with `@EmbeddedId`, not something declared simultaneously on the same table.

If `Shipment.order` has type `PurchaseOrderByIdClass`, the join annotation remains:

```java
@ManyToOne
@JoinColumns({
    @JoinColumn(
        name = "order_tenant_id",
        referencedColumnName = "tenant_id"
    ),
    @JoinColumn(
        name = "order_number",
        referencedColumnName = "order_no"
    )
})
private PurchaseOrderByIdClass order;
```

Reason: the target key columns are still `tenant_id` and `order_no`. The difference between `@EmbeddedId` and `@IdClass` mainly affects how Java/JPQL accesses identifiers; it does not remove the need to join on both columns.

## 10. One-to-one relationship to an entity with a composite key

`@OneToOne` can also use `@JoinColumns`. Suppose an order has at most one inspection report (`OrderInspection`), while the inspection record has its own primary key:

```sql
CREATE TABLE order_inspection (
    id BIGINT PRIMARY KEY,
    order_tenant_id BIGINT NOT NULL,
    order_number BIGINT NOT NULL,
    reviewed_by VARCHAR(100),
    CONSTRAINT fk_inspection_order
        FOREIGN KEY (order_tenant_id, order_number)
        REFERENCES purchase_order(tenant_id, order_no),
    CONSTRAINT uq_inspection_order
        UNIQUE (order_tenant_id, order_number)
);
```

Inspection-side mapping:

```java
@Entity
@Table(name = "order_inspection")
public class OrderInspection {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "order_tenant_id",
            referencedColumnName = "tenant_id",
            nullable = false
        ),
        @JoinColumn(
            name = "order_number",
            referencedColumnName = "order_no",
            nullable = false
        )
    })
    private PurchaseOrder order;
}
```

The two join columns remain the same as in `@ManyToOne`. The major difference lies in **cardinality** and the database needing to enforce that each order key pair cannot be referenced by multiple inspections in a one-to-one relationship.

With a composite foreign key, you need a **`UNIQUE(order_tenant_id, order_number)` constraint across the entire pair**. Putting `unique = true` individually on each `@JoinColumn` can generate two single-column constraints with the wrong semantics: many distinct orders share the same `order_tenant_id`, and many tenants can have the same `order_number`.

Therefore, for composite one-to-one relationships, prefer expressing uniqueness across the **whole group of columns** in the schema/migration. If you want Hibernate to generate DDL, you can use `@Table(uniqueConstraints = @UniqueConstraint(columnNames = {"order_tenant_id", "order_number"}))` while verifying the actual schema.

## 11. Composite foreign keys and `NULL` rules

Multi-column foreign keys pose a special issue when the relationship is allowed to be absent.

Suppose a `Shipment` is not yet attached to an order. You could have:

```text
order_tenant_id = NULL
order_number    = NULL
```

That is a clean representation of absence. However, half-missing states such as:

```text
order_tenant_id = 10
order_number    = NULL
```

can cause business errors or lead to differing behavior depending on DBMS constraint rules.

In many DBMSs, `MATCH SIMPLE` composite foreign key rules skip checking referential integrity if **any single component** is `NULL`. Consequently, a composite foreign key **is not always enough to enforce "both present or both absent."**

### 11.1. Required relationship

If every shipment must have an order:

```java
@ManyToOne(optional = false)
@JoinColumns({
    @JoinColumn(
        name = "order_tenant_id",
        referencedColumnName = "tenant_id",
        nullable = false),
    @JoinColumn(
        name = "order_number",
        referencedColumnName = "order_no",
        nullable = false)
})
private PurchaseOrder order;
```

At the same time, the schema should use:

```sql
order_tenant_id BIGINT NOT NULL,
order_number BIGINT NOT NULL,
FOREIGN KEY (order_tenant_id, order_number)
    REFERENCES purchase_order(tenant_id, order_no)
```

Making both `NOT NULL` prevents partial-key states and ensures the join is meaningful.

### 11.2. Optional relationship

If `Shipment.order` may be absent, allow both columns to be nullable and add a check constraint for group integrity:

```sql
ALTER TABLE shipment
ADD CONSTRAINT ck_shipment_order_pair
CHECK (
    (order_tenant_id IS NULL AND order_number IS NULL)
    OR
    (order_tenant_id IS NOT NULL AND order_number IS NOT NULL)
);
```

Then:

- Both columns `NULL`: no association.
- Both columns non-`NULL`: must match the foreign key.
- Only one column `NULL`: rejected by the check constraint.

The SQL syntax shown is compatible with PostgreSQL and many other DBMSs; verify `CHECK` support, foreign key behavior, and `NULL` semantics for your specific DBMS.

## 12. Using `@MapsId` when the foreign key is also the primary key

Sometimes a child table shares the **same composite primary key** as the parent table. This is a *shared primary key* or *derived identity* case. For instance, each `PurchaseOrder` has at most one `OrderApproval`, and `order_approval`'s key `(tenant_id, order_no)` is itself the foreign key to `purchase_order`.

Schema:

```sql
CREATE TABLE order_approval (
    tenant_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    approved_by VARCHAR(100) NOT NULL,
    CONSTRAINT pk_order_approval
        PRIMARY KEY (tenant_id, order_no),
    CONSTRAINT fk_approval_order
        FOREIGN KEY (tenant_id, order_no)
        REFERENCES purchase_order (tenant_id, order_no)
);
```

Instead of mapping the two columns separately as both primary key and foreign key with competing write ownership, JPA provides `@MapsId`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinColumns;
import jakarta.persistence.MapsId;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_approval")
public class OrderApproval {

    @EmbeddedId
    private PurchaseOrderId id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id",
            nullable = false
        ),
        @JoinColumn(
            name = "order_no",
            referencedColumnName = "order_no",
            nullable = false
        )
    })
    private PurchaseOrder order;

    @Column(name = "approved_by", nullable = false)
    private String approvedBy;

    protected OrderApproval() {}

    public OrderApproval(PurchaseOrder order, String approvedBy) {
        this.order = order;
        this.id = order.getId();
        this.approvedBy = approvedBy;
    }
}
```

Here:

- `@EmbeddedId` expresses `OrderApproval`'s primary key.
- `@MapsId` states that the `order` association supplies the identifier for the approval.
- `@JoinColumns` describes the two column pairs between child and parent tables.
- `order_approval.tenant_id` and `order_approval.order_no` serve as **PK and FK** in the same two physical columns.

When creating `OrderApproval`, the referenced `PurchaseOrder` must have a valid ID. Persisting parent/child entities and cascading (if configured) must still follow proper transactions and ordering.

### 12.1. `@MapsId("...")` for part of a composite key

Another case: a child entity has key `(orderId, lineNo)`, where `orderId` comes from a `@ManyToOne Order` relationship and `lineNo` is provided by the application.

You can use a key type:

```java
@Embeddable
public class OrderLineId implements java.io.Serializable {
    private Long orderId;
    private Integer lineNo;

    protected OrderLineId() {}

    // Constructor, getters, equals/hashCode...
}
```

and inside the entity:

```java
@EmbeddedId
private OrderLineId id;

@MapsId("orderId")
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", referencedColumnName = "id")
private Order order;
```

`@MapsId("orderId")` indicates that the **`orderId` component inside the embedded ID** is populated by the `order` relationship. This is a different snippet from the composite-parent `PurchaseOrder` example; when the parent also has a composite key, the embedded key's component type and mapping must match the parent's identifier.

**Do not habitually add `@MapsId` to every `@JoinColumns`.** It is meant for cases where the child entity's identity **is derived** from the referenced entity's key.

## 13. Column conflicts when storing both scalar foreign keys and an association

A common Hibernate error happens when developers declare FK columns as separate `Long` properties while also mapping a `@ManyToOne` relationship onto **the same columns** with default write access.

Example:

```java
// In Shipment:
@Column(name = "order_tenant_id")
private Long orderTenantId;

@Column(name = "order_number")
private Long orderNumber;

@ManyToOne
@JoinColumns({
    @JoinColumn(
        name = "order_tenant_id",
        referencedColumnName = "tenant_id"),
    @JoinColumn(
        name = "order_number",
        referencedColumnName = "order_no")
})
private PurchaseOrder order;
```

Here **two mappings both try to write** `order_tenant_id` and `order_number`. Hibernate may report repeated column mapping or require marking one side read-only.

### 13.1. Prefer a single source managing the foreign key

If business logic operates via the association, the clearest approach is declaring only:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumns({
    @JoinColumn(
        name = "order_tenant_id",
        referencedColumnName = "tenant_id"),
    @JoinColumn(
        name = "order_number",
        referencedColumnName = "order_no")
})
private PurchaseOrder order;
```

When needing the target ID, the application reads:

```java
PurchaseOrderId id = shipment.getOrder().getId();
Long tenantId = id.getTenantId();
Long orderNo = id.getOrderNo();
```

Handle `shipment.getOrder() == null` if the relation may be absent.

### 13.2. If both scalars and the association must be kept

One approach makes **the scalar fields the writable side**, with the association read-only:

```java
@Column(name = "order_tenant_id")
private Long orderTenantId;

@Column(name = "order_number")
private Long orderNumber;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumns({
    @JoinColumn(
        name = "order_tenant_id",
        referencedColumnName = "tenant_id",
        insertable = false,
        updatable = false
    ),
    @JoinColumn(
        name = "order_number",
        referencedColumnName = "order_no",
        insertable = false,
        updatable = false
    )
})
private PurchaseOrder order;
```

In this pattern, **changing `shipment.order` does not update the FK** because the association lacks write permissions on those columns. The application must manage the scalar values accurately and synchronize in-memory state properly; to replace references, you may need to reload the entity or refresh the persistence context depending on context.

Another option is making the association writable and the scalars read-only. Whichever option you choose, clearly document which mapping owns writes so different update paths do not use conflicting sources of truth.

When the child entity's PK is derived from the FK, `@MapsId` usually expresses the relationship more cleanly than manually adding scalar copies.

## 14. Referencing non-primary-key columns

`referencedColumnName` normally points to primary key columns. However, certain Hibernate mappings can reference an **alternate unique key**, such as a stable customer code:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE support_ticket (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(30),
    FOREIGN KEY (customer_code)
        REFERENCES customer(customer_code)
);
```

Conceptual mapping:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "customer_code",
    referencedColumnName = "customer_code"
)
private Customer customer;
```

When `customer_code` is not the PK, note:

- The target column must have suitable constraints, typically `UNIQUE` and `NOT NULL`, so each value identifies at most one entity.
- Do not reference a **non-unique** column, since one FK value could match multiple rows.
- Support for non-PK association mappings, how Hibernate resolves the entity, and portability across JPA providers vary by implementation; referencing the primary key remains the simplest and most portable option.
- If the business code is mutable, foreign keys pointing to it introduce update and synchronization costs.

For target keys consisting of **multiple non-PK unique columns**, rules requiring complete column-pair mappings and composite unique constraints still matter. Do not assume having `@JoinColumns` alone proves the target columns form a unique identifier.

## 15. `@ForeignKey` and SQL constraint generation

JPA supports describing foreign keys when the framework is responsible for schema generation. With a single-column join:

```java
@ManyToOne
@JoinColumn(
    name = "customer_id",
    referencedColumnName = "id",
    foreignKey = @ForeignKey(name = "fk_order_customer")
)
private Customer customer;
```

With a multi-column join, the constraint can be described at the `@JoinColumns` level:

```java
@ManyToOne
@JoinColumns(
    value = {
        @JoinColumn(
            name = "order_tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "order_number",
            referencedColumnName = "order_no"
        )
    },
    foreignKey = @ForeignKey(name = "fk_shipment_order")
)
private PurchaseOrder order;
```

Here `@ForeignKey` is `jakarta.persistence.ForeignKey` and describes DDL generation, particularly the constraint name. It **does not make Hibernate alter an existing database structure if the project only runs in `validate` mode**.

If the schema is managed by migrations, declare foreign keys directly in migrations and keep Java mappings aligned. Annotation configuration cannot substitute for actual constraints in the database.

For composite foreign key constraints, verify the generated SQL creates a single foreign key with **all columns in the matching order**. Do not accidentally create separate single-column FKs, as each individual column may not suffice to reference a row in the target table.

## 16. Bidirectional relationships with composite keys

Suppose a `PurchaseOrder` has many `Shipment` instances, while each `Shipment` belongs to one order. Since shipment already declares `@ManyToOne` with `@JoinColumns`, order can declare:

```java
// In PurchaseOrder:
@OneToMany(mappedBy = "order")
private java.util.List<Shipment> shipments =
        new java.util.ArrayList<>();
```

`mappedBy = "order"` points to the Java property `Shipment.order`. This side **does not re-declare `@JoinColumns`** because the physical foreign key is managed on `Shipment`.

When modifying a bidirectional association, the application should keep the object graph consistent:

```java
// Illustrative domain method:
public void addShipment(Shipment shipment) {
    shipments.add(shipment);
    shipment.assignOrder(this);
}
```

When implementing `assignOrder`, ensure it updates shipment's `order` field without causing infinite recursion between the two sides. The owning side (`Shipment.order`) determines the foreign key values when Hibernate synchronizes SQL.

For a bidirectional `@OneToOne`, the same rule applies: the side with `@JoinColumns` is the owning side, and the inverse side uses `mappedBy`. Do not declare two sets of foreign keys for the same relationship if the schema has only one constraint.

## 17. Common mistakes with composite key references

| Symptom | Common cause | Resolution |
|---|---|---|
| Mapping error when starting `SessionFactory` | Missing a `@JoinColumn` or missing `referencedColumnName` | Compare target PK column count with join pair count |
| `referencedColumnName` column not found | Used Java field name `tenantId` instead of column name `tenant_id` | Check target entity's `@Column`/naming strategy |
| Fetching an order from the wrong tenant | Joined only on `order_no` | Include `tenant_id` in both mapping and foreign key |
| FK constraint rejected on write | Target key pair does not exist | Check both key values and parent entity persistence lifecycle |
| `NOT NULL` error on FK column | Required association left `null` by application | Initialize valid association before persisting |
| Data contains half of a key pair | Columns are nullable without pair completeness constraint | Use `NOT NULL` or `CHECK` "both set or both null" |
| Repeated column mapping error | Scalar FK and association both write the column | Choose one write source or configure read-only properly |
| `@OneToOne` allows multiple children pointing to one parent | Missing unique constraint on **the entire FK pair** | Add `UNIQUE(col1, col2)` in the DB |
| JPQL query reports invalid `id` path | Confusing `@EmbeddedId` with `@IdClass` | Use the Java path matching the mapping |
| Lazy loading exception outside transaction | Association unloaded after `Session` closed | Use fetch join, entity graph, DTO, or proper transaction boundaries |
| Mapping mismatch after migration | Renamed, retyped, or reordered keys in DB without updating annotations | Sync DDL, mappings, constraints, and data |
| Error saving child entity using `@MapsId` | Parent lacks identifier or derived identity mapping is wrong | Ensure parent has an ID and link keys properly |

### 17.1. Steps to inspect a join error

When Hibernate reports an association error, start from the **existing DDL** and the mappings of both entities:

1. Identify the exact **primary key or unique key** on the target table.
2. List the foreign key columns on the source table.
3. For each `@JoinColumn`, read the `name → referencedColumnName` pair.
4. Confirm SQL names and data types on both ends.
5. Check nullable/unique metadata and deployed SQL constraints.
6. Check whether a second mapping also holds write access to those columns.
7. Run a small SQL query to inspect specific key pairs when discovering broken links.

Diagnostic SQL example:

```sql
SELECT s.id, s.order_tenant_id, s.order_number,
       o.tenant_id, o.order_no
FROM shipment s
LEFT JOIN purchase_order o
    ON s.order_tenant_id = o.tenant_id
   AND s.order_number = o.order_no
WHERE s.id = 1;
```

If real data fails to find the order, review how key pairs are inserted, the foreign key constraint, and parent table data; do not simply guess and rename annotations.

## 18. When designing multi-tenant schemas

Composite keys `(tenant_id, order_no)` are often used to scope document numbers per tenant. In this context, joining on both columns also helps protect tenant integrity.

Suppose two tenants both have order `1001`:

```text
(tenant_id=10, order_no=1001)
(tenant_id=20, order_no=1001)
```

A `Shipment` for tenant 10 should only reference `(10, 1001)`. If the shipment table has its own tenant column, design constraints to prevent the shipment's tenant from differing from the tenant in the order foreign key. For example, if `shipment.tenant_id` itself is the first component of the foreign key, use it directly in the composite FK rather than storing a separate copy:

```sql
CREATE TABLE shipment (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, order_no)
        REFERENCES purchase_order(tenant_id, order_no)
);
```

Then the annotation uses `name = "tenant_id"` for the first part of the join.

However, **foreign key constraints are not the entirety of tenant authorization**. Applications still require authentication, authorization, query scoping, and/or multi-tenancy strategies so data from other tenants is never leaked. Composite FKs prevent cross-tenant data links, while access control remains a separate responsibility.

## 19. Practice exercise: composite key reference for an enrollment

Suppose a school manages `Enrollment` with the primary key:

```sql
CREATE TABLE enrollment (
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    enrolled_at TIMESTAMP,
    PRIMARY KEY (student_id, course_code)
);
```

The `certificate` table references an enrollment:

```sql
CREATE TABLE certificate (
    id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    course_ref VARCHAR(20) NOT NULL,
    issued_at TIMESTAMP,
    FOREIGN KEY (learner_id, course_ref)
        REFERENCES enrollment(student_id, course_code)
);
```

Target entity with embedded key:

```java
@Embeddable
public class EnrollmentId implements java.io.Serializable {

    @Column(name = "student_id")
    private Long studentId;

    @Column(name = "course_code")
    private String courseCode;

    protected EnrollmentId() {}

    // Constructor, getters, equals, and hashCode using both fields.
}

@Entity
@Table(name = "enrollment")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    protected Enrollment() {}
}
```

### Requirements

1. Declare `Certificate.enrollment` using `@ManyToOne` and `@JoinColumns`.
2. Indicate which columns belong to `certificate` and which belong to `enrollment`.
3. Explain why `referencedColumnName = "studentId"` is wrong when the SQL mapping is `student_id`.
4. If an enrollment can be issued at most one certificate, what constraint must be added?
5. If a certificate is allowed to be unlinked from an enrollment, how do you prevent a half-`NULL` FK pair?

### Reference answer

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinColumns;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "certificate")
public class Certificate {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "learner_id",
            referencedColumnName = "student_id",
            nullable = false
        ),
        @JoinColumn(
            name = "course_ref",
            referencedColumnName = "course_code",
            nullable = false
        )
    })
    private Enrollment enrollment;
}
```

Here:

- `certificate.learner_id` references `enrollment.student_id`.
- `certificate.course_ref` references `enrollment.course_code`.
- `referencedColumnName` is the **SQL column name** mapped in `EnrollmentId`, not the Java field name.
- If the relationship is truly one-to-one, add a `UNIQUE(learner_id, course_ref)` constraint across **the whole pair**, along with `@OneToOne` if that is the true cardinality of the model.
- If omitting enrollment is permitted, make both columns nullable and add a SQL `CHECK` requiring them to be both `NULL` or both non-`NULL`. A mapping like `@ManyToOne(optional = true)` must align with the schema.

The exercise demonstrates that what matters is not whether `learner_id` has the same name as `student_id`: **`@JoinColumns` specifies the corresponding column pairs**, while the database uses a composite foreign key to enforce integrity.

## 20. Key principles to remember

- **`@ManyToOne` and `@OneToOne`** define the type of single-valued association between entities.
- **`@JoinColumn(name = ...)`** normally points to the foreign key column on the association-owning table.
- **`referencedColumnName`** points to the SQL column name on the target entity, not a Java field name or JPQL path.
- **`@JoinColumns`** describes multiple columns forming a single link; use it when the target entity has a composite key that must be referenced in full.
- **A composite foreign key is one constraint across the entire column set**. Do not split it into separate meaningless single-column foreign keys.
- **`@EmbeddedId` vs. `@IdClass` on the target side** does not change the requirement to accurately map every join column pair.
- **`@OneToOne` with a composite foreign key** must enforce uniqueness across **the entire column tuple**, rather than mechanically putting `unique = true` on individual columns.
- **`optional`, `nullable`, and SQL constraints** must stay in sync; pay attention to cases where only one component of a composite FK is `NULL`.
- **`@MapsId`** handles cases where the foreign key simultaneously participates in or determines the child entity's primary key.
- **Choose a single mapping to own FK column writes** when an entity has both scalar FKs and an association, avoiding repeated column mapping errors.
- **The inverse side uses `mappedBy`** to point to the owning property rather than declaring a second set of join columns for the same relation.

When reading a Hibernate association, trace the path **entity holding the reference → actual foreign key columns → target entity's unique key columns → database constraints**. When the target key has multiple components, both joins and constraints must include all of them. This approach keeps `@JoinColumn` and `@JoinColumns` mappings clear, accurate in cardinality, and safe against linking records across rows that share only part of a key.
