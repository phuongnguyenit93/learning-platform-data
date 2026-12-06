# Derived Identity from Related Entities in JPA

## 1. What Is Derived Identity?

In **Jakarta Persistence (JPA)**, every entity requires an identifier (*primary key*) so the provider can distinguish records and manage them inside the persistence context. An ordinary primary key can be owned directly by the entity, such as `Product.id` of type `Long`. However, there are data models where **all or part of an entity's primary key is derived from the key of another entity it references**.

This organization is called **derived identity**.

Two classic scenarios:

1. **Shared primary key:** table `account_profiles` has primary key `account_id`, which is simultaneously a foreign key to `accounts.id`. One profile belongs to exactly one account and shares that account's ID.
2. **Composite key containing a parent entity's key:** an order line is identified by `(order_id, line_no)`. `order_id` comes from the `SalesOrder` entity, while `line_no` is the line sequence number within that order.

Diagram:

```text
accounts                          account_profiles
+----------+                    +----------------+
| id (PK)  |<-------------------| account_id (PK, FK)
| username |                    | display_name   |
+----------+                    +----------------+

sales_orders                      sales_order_lines
+----------+                    +------------------+
| id (PK)  |<-------------------| order_id (PK, FK) |
| customer |                    | line_no  (PK)     |
+----------+                    | quantity         |
                                +------------------+

Order line primary key = (order ID, line sequence number)
```

What matters is that **the relationship to the related entity participates in forming the dependent entity's identity**. This is a data-modeling decision: not every `@ManyToOne` or `@OneToOne` association is a derived identity.

In JPA, the most widely used mappings are:

- **`@EmbeddedId` + `@MapsId`**: create a dedicated composite key object and let the association supply part or all of the key.
- **`@IdClass`**: place key components directly on the entity; a key component can be an association marked with `@Id`.
- **`@Id` + `@MapsId`**: very convenient when a dependent entity has a single key **shared** with the parent entity, typically `@OneToOne`.

This lesson uses the modern Jakarta Persistence `jakarta.persistence` API. In legacy JPA applications, imports may use `javax.persistence`. Examples follow JPA specification entities and relationships; DDL syntax may need adjustment for your target database engine.

## 2. Distinguishing Independent Identity from Derived Identity

### 2.1. Independent Identity

The `Comment` entity has its own primary key `id` and a foreign key `post_id`:

```text
comments
+------------------+
| id      (PK)     |
| post_id (FK)     |
| content          |
+------------------+
```

Common mapping:

```java
@Entity
public class Comment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "post_id", nullable = false)
    private Post post;

    protected Comment() {}
}
```

`Comment` has an independent `id`, so `post_id` **is not part of the primary key**. Even though a `Comment` might be business-invalid without a `Post`, this is **not a derived identity mapping**.

### 2.2. Derived Identity

For `OrderLine`:

```text
order_lines
+---------------------------+
| order_id (PK, FK)          |
| line_number (PK)           |
| product_name              |
| quantity                  |
+---------------------------+

PRIMARY KEY (order_id, line_number)
FOREIGN KEY (order_id) REFERENCES orders(id)
```

There is no separate `id` per line. Line 1 of order 100 and line 1 of order 101 are **two distinct entities**, because their full keys are `(100, 1)` and `(101, 1)` respectively.

If `(100, 1)` already exists in the database, you cannot insert another row with the same pair even if the product name differs, because the `PRIMARY KEY` constraint rejects it.

### 2.3. A Criterion for Identifying Derived Identity

Ask: **Is part or all of the dependent entity's primary key determined by another entity's key through an association?**

- If **yes**, consider derived identity.
- If **no**, the relationship is likely an ordinary foreign key.

Derived identity describes **how the key is constructed**; it does not implicitly configure cascading, load timing, deletion behavior, or whether parent reassignment is allowed. Those concerns must be configured or handled separately.

## 3. Foundation: Composite Keys in JPA

### 3.1. What Does a Composite Key Contain?

For an order line, the ID has two components:

```text
SalesOrderLineId
  orderId: Long
  lineNumber: Integer
```

Standard requirements for a composite key class:

- Has a no-arg constructor with appropriate visibility.
- Implements `Serializable` per JPA primary key class rules.
- Implements `equals()` and `hashCode()` consistent with key value equality.
- Key components use valid types matching the entity mapping.
- Keys are **stable values**; avoid mutating them once the entity is managed/persisted.

**Two standard composite key declaration styles:**

| Mechanism | Entity Shape | Key Class Shape |
|---|---|---|
| `@EmbeddedId` | One field of the ID class type, e.g. `SalesOrderLineId id`. | `@Embeddable` class holding `orderId`, `lineNumber`. |
| `@IdClass` | Multiple `@Id` attributes directly on the entity. | Key class with attributes **matching names** of the entity's ID attributes, typed per JPA rules. |

Derived identity can be mapped with either mechanism. The next section begins with `@EmbeddedId` because it expresses the key pair intuitively.

### 3.2. The Parent Entity Must Have a Valid Key

Example parent entity `SalesOrder`:

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "sales_orders")
@SequenceGenerator(
    name = "sales_order_gen",
    sequenceName = "sales_order_seq",
    allocationSize = 1
)
public class SalesOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sales_order_gen"
    )
    private Long id;

    @Column(name = "customer_name", nullable = false, length = 120)
    private String customerName;

    protected SalesOrder() {
        // No-arg constructor for JPA.
    }

    public SalesOrder(String customerName) {
        if (customerName == null || customerName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer name");
        }
        this.customerName = customerName;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerName() {
        return customerName;
    }
}
```

Here `SalesOrder` has an independent identifier `Long id` generated from a database sequence. Each `SalesOrderLine` can use this value as **a key component** of its own.

## 4. Core Example: `@EmbeddedId` Combined with `@MapsId`

### 4.1. Creating the Composite Key Class `SalesOrderLineId`

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class SalesOrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_no")
    private Integer lineNumber;

    protected SalesOrderLineId() {
        // Constructor for JPA.
    }

    public SalesOrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof SalesOrderLineId that)) {
            return false;
        }
        return Objects.equals(orderId, that.orderId)
                && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Two parts of the key:

- `orderId`: ID of the `SalesOrder` the line references.
- `lineNumber`: line sequence number **within an order**.

`@Embeddable` here marks an embedded ID value, not a standalone entity. Never call `em.persist(lineId)` because it **is not an entity**.

Key fields are normally treated as immutable once assigned. Do not expose public setters allowing callers to mutate `orderId` or `lineNumber` on a persistent entity.

### 4.2. Creating the Dependent Entity `SalesOrderLine`

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "sales_order_lines")
public class SalesOrderLine {

    @EmbeddedId
    private SalesOrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "product_name", nullable = false, length = 150)
    private String productName;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    protected SalesOrderLine() {
        // Constructor for JPA.
    }

    public SalesOrderLine(
            SalesOrder order,
            int lineNumber,
            String productName,
            int quantity
    ) {
        this.order = Objects.requireNonNull(order);
        if (lineNumber <= 0) {
            throw new IllegalArgumentException("Line number must be positive");
        }
        if (productName == null || productName.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // The orderId component will be synchronized by JPA from order.id.
        this.id = new SalesOrderLineId(null, lineNumber);
        this.productName = productName;
        this.quantity = quantity;
    }

    public SalesOrderLineId getId() {
        return id;
    }

    public SalesOrder getOrder() {
        return order;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }
}
```

The most important lines:

```java
@MapsId("orderId")
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private SalesOrder order;
```

Meaning:

1. `@ManyToOne`: multiple order lines can belong to the same order.
2. `@JoinColumn(name = "order_id")`: column linking to `SalesOrder`'s key.
3. `@MapsId("orderId")`: **the `order` association supplies the `orderId` component of the composite key `SalesOrderLineId`**.
4. `@EmbeddedId`: `SalesOrderLine`'s primary key is the full pair `(orderId, lineNumber)`.

Thus `order_id` is **a single physical column** serving simultaneously as a **foreign key** and **part of the primary key**. There is no need to create a second `sales_order_id` column just to map the association.

### 4.3. How `@MapsId("orderId")` Works

The value inside `@MapsId(...)` is the **property name in the ID class**, not the SQL column name and not the association field name.

```text
SalesOrderLine
   |
   +-- id: SalesOrderLineId
   |       +-- orderId: Long       <---+
   |       +-- lineNumber: Integer    |
   |                                  |
   +-- order: SalesOrder              |
           +-- id: Long --------------+
                @MapsId("orderId")
```

In the example:

- `"orderId"` is correct because `SalesOrderLineId` has a field named `orderId`.
- `"order_id"` is **wrong** here because that is the SQL column name.
- `"order"` is wrong unless the ID class defines an `order` attribute.

When assigning a `SalesOrder` to `SalesOrderLine.order`, the provider is responsible for using the parent's key as the corresponding derived identity component. Synchronizing that value into the in-memory ID object may be deferred until the provider performs the necessary persistence/flush work. Therefore, do not read `line.getId().getOrderId()` on a brand-new object assuming it is already populated right after construction.

### 4.4. Do the Association and Composite Key Declare Duplicate Columns?

Both places reference the `order_id` column:

```java
// Inside SalesOrderLineId:
@Column(name = "order_id")
private Long orderId;

// Inside SalesOrderLine:
@MapsId("orderId")
@JoinColumn(name = "order_id")
private SalesOrder order;
```

This mapping is intentional: `@MapsId` links the ID component to the corresponding association, preventing the provider from treating them as two independent writable properties competing over one column. If you omit `@MapsId` while keeping both mappings, the provider may report a **repeated column mapping** or force the application into fragile manual synchronization of `orderId` and `order.id`.

## 5. Corresponding SQL Table Structure

Example DDL for a database supporting sequences:

```sql
CREATE SEQUENCE sales_order_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE sales_orders (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL
);

CREATE TABLE sales_order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT pk_sales_order_lines
        PRIMARY KEY (order_id, line_no),

    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES sales_orders(id)
);
```

Sample rows:

```text
sales_orders
+-----+---------------+
| id  | customer_name |
+-----+---------------+
| 301 | Customer An   |
| 302 | Customer Binh |
+-----+---------------+

sales_order_lines
+----------+---------+--------------+----------+
| order_id | line_no | product_name | quantity |
+----------+---------+--------------+----------+
| 301      | 1       | Notebook     | 2        |
| 301      | 2       | Pencil       | 5        |
| 302      | 1       | Paper pack   | 1        |
+----------+---------+--------------+----------+
```

The key set in `sales_order_lines` is:

```text
(301, 1)
(301, 2)
(302, 1)
```

`(301, 1)` and `(302, 1)` do not collide because `order_id` differs. Conversely, two lines with `(301, 1)` violate the primary key.

The foreign key constraint ensures every `order_id` references an existing order (unless a schema is designed otherwise, though in this derived-identity model the key column must have a value). This is enforced by the database, not just Java code.

## 6. Persisting Entities with Derived Identity

### 6.1. Persist Order for Parent and Child Entities

Because `SalesOrder` uses a sequence-generated key, create the parent first and then create dependent lines:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        SalesOrder order = new SalesOrder("Customer An");
        em.persist(order);

        // Ensure the provider has assigned the parent's identifier.
        em.flush();

        SalesOrderLine first = new SalesOrderLine(
                order, 1, "Notebook", 2
        );
        SalesOrderLine second = new SalesOrderLine(
                order, 2, "Pencil", 5
        );

        em.persist(first);
        em.persist(second);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

The example uses **`RESOURCE_LOCAL`** and assumes `EntityManagerFactory emf` is initialized for a persistence unit containing both entities. `em.flush()` makes the parent ID assignment explicit in this example; it **is not a commit**. With an appropriate provider and ID generation strategy, the parent may already receive its ID upon `persist`, so not every flow strictly requires flushing before constructing the child.

Note:

- Do not manually generate `orderId` in business code via `MAX(id) + 1`.
- `SalesOrderLine.order` must reference the appropriate parent.
- `SalesOrderLineId.lineNumber` must be supplied, because JPA only derives **`orderId`** from the association; it does not invent business line numbers.
- `em.persist(line)` will not automatically save `SalesOrder` without an appropriate cascade configuration when the parent is unmanaged.
- Both the order and its lines should belong to **one transaction** when business rules require atomicity.

### 6.2. Is Manually Assigning the Parent ID Necessary?

A common pitfall is maintaining two conflicting sources of truth:

```java
line.getId().setOrderId(123L);
line.setOrder(otherOrder);
```

If `otherOrder.id = 999`, `id.orderId` and `order.id` conflict. `@MapsId` is designed so the association supplies the ID component and prevents such divergence.

In the constructor above, the embedded key is initialized with `orderId = null` and a valid `lineNumber`. The provider uses `order.id` to populate the corresponding key part when saving. If the parent already has an ID and you want a complete key object before saving, code can compute `new SalesOrderLineId(order.getId(), lineNumber)` while still keeping the `order` association consistent. Never put an incomplete composite key into a `HashMap` or `HashSet` and mutate its key parts afterward.

### 6.3. Whether an Entity Is Saved Differs from Whether a Key Was Assigned

After `persist`, a provider may have populated IDs for parent and child in memory, yet the transaction can still roll back due to a constraint violation or business error. **Having an ID does not mean the record is committed**.

Sequences can also leave gaps in IDs after rollbacks. A child's derived identity should therefore be understood as **identity derived from its parent**, not confirmation that a transaction succeeded.

## 7. Looking Up Entities with Derived Identity

### 7.1. Using `EntityManager.find` with the Full Composite Key

When both `orderId` and `lineNumber` are known:

```java
SalesOrderLineId key = new SalesOrderLineId(301L, 2);

SalesOrderLine line =
        em.find(SalesOrderLine.class, key);
```

`EntityManager.find` requires **the complete ID class object**, not just `orderId`:

```java
// Insufficient to identify a single line:
em.find(SalesOrderLine.class, 301L);
```

Because an order has multiple lines, `301L` does not uniquely identify a `SalesOrderLine`.

### 7.2. JPQL Accessing Key Components

With `@EmbeddedId`:

```java
List<SalesOrderLine> lines = em.createQuery(
    """
    SELECT l
    FROM SalesOrderLine l
    WHERE l.id.orderId = :orderId
    ORDER BY l.id.lineNumber
    """,
    SalesOrderLine.class
)
.setParameter("orderId", 301L)
.getResultList();
```

Querying through the association also works:

```java
List<SalesOrderLine> lines = em.createQuery(
    "SELECT l FROM SalesOrderLine l WHERE l.order.id = :orderId",
    SalesOrderLine.class
)
.setParameter("orderId", 301L)
.getResultList();
```

The two forms reflect two perspectives:

- `l.id.orderId`: traverses the child's embedded key structure.
- `l.order.id`: traverses the association and parent's ID.

Both target the order's key, though the SQL generated by the provider may differ depending on metadata and query optimization. JPQL uses **Java attribute names**, never SQL `order_id` directly.

### 7.3. Criteria API

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<SalesOrderLine> query =
        cb.createQuery(SalesOrderLine.class);

Root<SalesOrderLine> line = query.from(SalesOrderLine.class);

query.select(line).where(
    cb.equal(line.get("id").get("orderId"), 301L)
);

List<SalesOrderLine> result =
        em.createQuery(query).getResultList();
```

In large codebases, you can use the **static metamodel** to avoid string attribute names, while the derived-identity mechanism remains unchanged.

## 8. Deriving the Entire Key: `@OneToOne` and Parameterless `@MapsId`

Another common case is a **shared primary key one-to-one**. Each account has at most one profile; the profile's ID is the account's own ID.

### 8.1. The `Account` Entity

```java
package com.example.accounts;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 80)
    private String username;

    protected Account() {}

    public Account(String username) {
        this.username = username;
    }

    public Long getId() {
        return id;
    }
}
```

### 8.2. The `AccountProfile` Entity Sharing `Account`'s Key

```java
package com.example.accounts;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapsId;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {

    @Id
    @Column(name = "account_id")
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    @Column(name = "display_name", nullable = false, length = 100)
    private String displayName;

    protected AccountProfile() {}

    public AccountProfile(Account account, String displayName) {
        this.account = Objects.requireNonNull(account);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }
}
```

Differences from the composite key example:

- `AccountProfile` has a **single key** `Long id`.
- `@MapsId` **without a `value` parameter** means the `account` association maps the **entire identifier** of `AccountProfile`.
- `AccountProfile` **does not use `@GeneratedValue`** on its ID; the value comes from `Account.id`.
- `@JoinColumn(name = "account_id")` simultaneously defines the foreign key column and the primary key column on the profiles table.

A corresponding SQL schema:

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(80) NOT NULL
);

CREATE TABLE account_profiles (
    account_id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,

    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id)
        REFERENCES accounts(id)
);
```

`IDENTITY` syntax is illustrative and may differ on real databases. The main point is that `account_profiles.account_id` is **both PK and FK**.

### 8.3. Saving Parent and Dependent

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Account account = new Account("nguyen.an");
        em.persist(account);
        em.flush();

        AccountProfile profile =
                new AccountProfile(account, "Nguyen An");
        em.persist(profile);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

If `account.getId()` is `800L`, once the provider synchronizes the profile's ID, `profile.getId()` equals `800L`. `profile` cannot hold an ID independent of `account`.

The table structure guarantees each account has **at most one** profile row because `account_id` is the primary key. It **does not automatically ensure every account must have a profile**: an account can exist with no row in `account_profiles`. If business rules require both to always be created together, place account/profile creation inside the same transaction and control the write flow.

## 9. Parameterized vs. Parameterless `@MapsId`

| Scenario | Child's Key | Association Annotation | Meaning |
|---|---|---|---|
| Order line with `(orderId, lineNumber)` | `@EmbeddedId SalesOrderLineId` | `@MapsId("orderId")` + `@ManyToOne` | Parent supplies **one component** of the composite key. |
| Profile sharing `accountId` | `@Id Long id` | `@MapsId` + `@OneToOne` | Parent supplies the **entire** single key of the child. |
| Entity with composite key containing parent's full composite key | Child's ID class contains matching ID component | `@MapsId` per permitted derived identity rules | Parent can supply an entire group of key components depending on ID structure. |

The `"orderId"` argument in `@MapsId("orderId")` is a field/property name inside **`@EmbeddedId`**. Without an argument, `@MapsId` indicates that the association supplies the entire corresponding ID rather than a single named sub-attribute.

Choose the variant matching your **designed key structure** rather than placing `@MapsId` arbitrarily on relationships.

## 10. Alternative Approach: Derived Identity with `@IdClass`

Not every application wants an `@EmbeddedId` field. JPA allows defining keys using `@IdClass`.

### 10.1. The `SalesOrderLineKey` Class

```java
package com.example.orders;

import java.io.Serializable;
import java.util.Objects;

public class SalesOrderLineKey implements Serializable {

    // Name must match the entity's "order" ID attribute.
    // Type matches the primary key type of SalesOrder (Long).
    private Long order;

    private Integer lineNumber;

    public SalesOrderLineKey() {}

    public SalesOrderLineKey(Long order, Integer lineNumber) {
        this.order = order;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof SalesOrderLineKey that)) {
            return false;
        }
        return Objects.equals(order, that.order)
                && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(order, lineNumber);
    }
}
```

Easy pitfall: if the entity's ID attribute is **an association named `order` of type `SalesOrder`**, the ID class uses **an attribute named `order` of type `Long`** (the single key type of `SalesOrder`), rather than holding a `SalesOrder` object.

### 10.2. Illustrative `@IdClass` Entity

To keep the two examples separate in the same project, this entity maps to an illustrative table `sales_order_lines_idclass`:

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "sales_order_lines_idclass")
@IdClass(SalesOrderLineKey.class)
public class SalesOrderLineByIdClass {

    @Id
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Id
    @Column(name = "line_no")
    private Integer lineNumber;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    protected SalesOrderLineByIdClass() {}

    public SalesOrderLineByIdClass(
            SalesOrder order, int lineNumber, int quantity
    ) {
        this.order = order;
        this.lineNumber = lineNumber;
        this.quantity = quantity;
    }
}
```

This declaration states:

- `@IdClass(SalesOrderLineKey.class)` defines the class representing the composite key.
- `@Id` is placed on **the `order` association** and on `lineNumber`.
- Under derived identity, the key component in the ID class has **the same property name `order`**, but its type is **the parent's primary key type** (`Long`).
- JPA maps `SalesOrderLineByIdClass.order` to column `order_id`, serving as both foreign key and part of the primary key.

Expected table structure:

```sql
CREATE TABLE sales_order_lines_idclass (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL,

    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES sales_orders(id)
);
```

Lookup by ID class:

```java
SalesOrderLineKey key =
        new SalesOrderLineKey(301L, 2);

SalesOrderLineByIdClass line =
        em.find(SalesOrderLineByIdClass.class, key);
```

### 10.3. Comparing the Two Mapping Styles

| Aspect | `@EmbeddedId + @MapsId` | `@IdClass` with `@Id` Association |
|---|---|---|
| How key is stored in entity | One `id` attribute of an `@Embeddable` class. | Key components appear as attributes on the entity. |
| Declaring association in key | `@MapsId("orderId")` specifies which part of the embedded ID comes from parent. | Association is annotated `@Id`; ID class has a matchingly named attribute. |
| Reading key components in JPQL | Typically via `l.id.orderId`. | Typically via `l.order.id` and `l.lineNumber`. |
| Building key to call `find` | `new SalesOrderLineId(orderId, lineNumber)`. | `new SalesOrderLineKey(orderId, lineNumber)`. |
| Pros | ID class represents the composite key cleanly and passes easily across boundaries. | Direct access to components on the entity without `entity.getId().get...`. |
| Watch-outs | Syncing ID and association via `@MapsId`; `value` name must match embedded ID. | Matching rules for association names and ID class types are easy to get wrong. |

Both are valid derived-identity mappings supported by the JPA model. Choose **one consistent style per entity type**, avoiding unintended simultaneous `@EmbeddedId` and `@IdClass` declarations on the same entity.

## 11. Multiple Parent Entities Participating in a Composite Key

For example, a course enrollment (`Enrollment`) is identified by **(student_id, course_id)**. This key is **derived from two related entities**.

Suppose:

- `Student.id` is `Long`.
- `Course.id` is `Long`.
- `Enrollment` adds a business attribute `enrolledAt`.

### 11.1. Embedded Key Class

```java
@Embeddable
public class EnrollmentId implements Serializable {

    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {}

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = studentId;
        this.courseId = courseId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EnrollmentId that)) return false;
        return Objects.equals(studentId, that.studentId)
                && Objects.equals(courseId, that.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
```

In a real file, add appropriate imports including `jakarta.persistence.Embeddable`, `java.io.Serializable`, and `java.util.Objects`.

### 11.2. Entity with Two `@MapsId` Annotations

```java
@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @MapsId("studentId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @MapsId("courseId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private LocalDate enrolledAt;

    protected Enrollment() {}

    public Enrollment(Student student, Course course, LocalDate enrolledAt) {
        this.student = Objects.requireNonNull(student);
        this.course = Objects.requireNonNull(course);
        this.enrolledAt = Objects.requireNonNull(enrolledAt);

        // IDs of both parents will be mapped into the key.
        this.id = new EnrollmentId(null, null);
    }
}
```

The example assumes `Student` and `Course` entities have `Long id` keys, along with corresponding JPA/`LocalDate`/`Objects` imports.

Columns `student_id` and `course_id` form the **primary key**, while serving as two independent **foreign keys**. This illustrates an *association entity* replacing a pure join table when the join record also holds data such as `enrolledAt`, status, or grade.

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at DATE NOT NULL,

    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

A student can enroll in many courses, and a course can have many students. However, a pair `(student_id, course_id)` can be stored **only once**, unless business rules change the key design (such as adding term or attempt number).

## 12. Parent and Dependent Entity Lifecycles

### 12.1. Parent Must Be Established Before Saving Dependent

With derived identity, the child's key depends on the parent's key. Therefore, a dependent entity generally **cannot be validly persisted** unless attached to an appropriate parent.

Faulty example:

```java
SalesOrderLine line =
        new SalesOrderLine(null, 1, "Notebook", 2);
```

The constructor in section 4 rejects `order == null`. Even without that check, JPA and the database could not construct a valid `order_id` when the parent key is undefined.

Another case:

```java
SalesOrder order = new SalesOrder("Customer An");
SalesOrderLine line = new SalesOrderLine(order, 1, "Notebook", 2);

em.persist(line);
```

If `order` is a new unsaved entity and the association **has no cascade persist**, saving `line` can fail because the parent is neither managed nor holding a valid ID. The straightforward approach is:

```java
em.persist(order);
em.persist(line);
```

or configuring cascades aligned with business lifecycles. When the parent uses a generation strategy like `IDENTITY`, the provider may need to run the parent INSERT before obtaining its ID, and the provider manages SQL ordering according to mappings and transactions.

### 12.2. `@MapsId` Is Not Equivalent to `cascade`

`@MapsId` declares that the association contributes **primary key values**. It **does not grant cascading behavior**.

To persist parent and children through an aggregate root, declare the collection relationship from parent to child:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<SalesOrderLine> lines = new ArrayList<>();
```

Then a helper on the parent can construct the line and keep both sides consistent:

```java
public void addLine(String productName, int quantity) {
    int nextLineNumber = lines.size() + 1;
    SalesOrderLine line = new SalesOrderLine(
        this, nextLineNumber, productName, quantity
    );
    lines.add(line);
}
```

This **illustrates aggregate structure**, not a line-numbering algorithm fit for every business: if middle lines can be deleted or line numbers edited, `lines.size() + 1` can collide on `line_no`. Production systems should establish a stable line-numbering scheme across the order lifecycle.

If using `CascadeType.REMOVE` or `orphanRemoval = true`, evaluate deletion semantics and business constraints carefully. In particular, never cascade remove from child up to parent: deleting one order line **must never delete the entire order**.

### 12.3. Who Owns the Relationship?

In a bidirectional relationship:

```text
SalesOrder.lines  (@OneToMany(mappedBy = "order"))
SalesOrderLine.order (@ManyToOne + @JoinColumn + @MapsId)
```

`SalesOrderLine.order` is the **owning side** of the relationship. It controls the `order_id` foreign key. Adding an object only to `SalesOrder.lines` without setting `line.order` leaves the two sides of the object graph inconsistent.

A proper helper must keep both the parent collection and the child reference synchronized. With derived identity, that consistency also governs the **primary key**.

### 12.4. Can You Change the Parent After Saving?

Ordinarily, **you should not reassign a persisted dependent entity to a different parent** when that association participates in the primary key.

For example, `SalesOrderLine` has key `(301, 2)`; changing `order` to order 302 turns the key into `(302, 2)`. That is an **identity change**, not an ordinary foreign key update. JPA does not guarantee that changing a managed entity's primary key behaves as a standard update.

The safe design treats identity as **immutable after persist**. If business rules genuinely require moving a line to another order, delete the old dependent and create a new dependent under the target parent inside a properly designed transaction, accounting for unique/FK constraints and business history.

## 13. `equals()`, `hashCode()`, and Key Stability

Key classes like `SalesOrderLineId` and `SalesOrderLineKey` must implement `equals()`/`hashCode()` over **all key components**.

Example:

```java
new SalesOrderLineId(301L, 1)
        .equals(new SalesOrderLineId(301L, 1)); // true

new SalesOrderLineId(301L, 1)
        .equals(new SalesOrderLineId(302L, 1)); // false
```

Two keys compare equal only if both `orderId` and `lineNumber` match.

One hazard with derived keys is when the **parent has not yet received an ID** at key-object construction time:

```java
SalesOrderLineId key =
        new SalesOrderLineId(null, 1);

Set<SalesOrderLineId> keys = new HashSet<>();
keys.add(key);

// Later, if key.orderId changes from null to 301L,
// hashCode also changes -> HashSet may fail to locate the key.
```

Never add an incomplete ID to a `HashSet` or use it as a `HashMap` key and then mutate its components. Wait until the key is fully determined, or construct a fresh immutable value object for keys at appropriate application boundaries.

**Entities do not always need identical `equals/hashCode` to ID classes.** Implementing `equals/hashCode` on entities with generated identifiers must account for transient/managed/detached states and proxies. For ID classes, key-based equality rules are straightforward; never use the `SalesOrder` association and whole object graph in an ID class's `hashCode` when derived `@IdClass` rules only require the parent's ID type.

## 14. Data Loading and Performance Considerations

Derived identity does not dictate fetch strategy:

```java
@MapsId("orderId")
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private SalesOrder order;
```

`FetchType.LAZY` expresses intent to defer loading the parent object when supported by the provider. In JPA, to-one fetching can depend on provider behavior and specific configurations; do not assume `LAZY` guarantees zero extra SQL on every access.

A query fetching hundreds of `SalesOrderLine` rows followed by calling `line.getOrder().getCustomerName()` on each line can trigger **N+1 queries** if parents are loaded one by one. When business logic needs the parent, use `JOIN FETCH` or an entity graph:

```java
List<SalesOrderLine> lines = em.createQuery(
    """
    SELECT l
    FROM SalesOrderLine l
    JOIN FETCH l.order
    WHERE l.id.orderId = :orderId
    ORDER BY l.id.lineNumber
    """,
    SalesOrderLine.class
)
.setParameter("orderId", 301L)
.getResultList();
```

Conversely, if you only need `orderId` and `lineNumber` to populate a DTO, you do not need to load the parent at all. The embedded key already holds the identifier values many queries need directly.

In the database, the composite primary key index normally has column order `(order_id, line_no)`. Queries filtering by `order_id` can leverage that key order in many RDBMSs; if you frequently filter solely by `line_no`, evaluate a secondary index against your real workload. Do not add indexes blindly just because `@MapsId` is present; decide from queries and execution plans.

## 15. When Is Derived Identity a Reasonable Choice?

### 15.1. Good Fits

**Shared primary key one-to-one:** supplemental details extending a primary entity such as `AccountProfile`, `CustomerPreferences`, or data split out to restrict access, whose lifecycle is tightly bound to the parent.

**Locally numbered child entities:** `OrderLine(orderId, lineNumber)`, `InvoiceLine(invoiceId, lineNumber)`, or `DocumentVersion(documentId, versionNumber)`, when the sequence number is only meaningful inside the parent.

**Join tables with their own attributes:** `Enrollment(studentId, courseId)`, `Membership(userId, groupId)`, or `ProjectAssignment(projectId, employeeId)` carrying timestamps, statuses, or roles.

### 15.2. Cases Where an Independent Key May Be Better

Consider a dedicated generated key `Long id` + a unique constraint on the business column pair if:

- Children frequently move between different parents.
- Many other tables reference the child and a composite key would propagate multi-column foreign keys widely.
- UIs/APIs need short, stable identifiers independent of parent relationships.
- The design deliberately separates **technical identity** from **business uniqueness**.
- Associated records can span multiple versions/relationships where changing parents is routine business behavior.

Alternative example:

```sql
CREATE TABLE sales_order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,

    CONSTRAINT uq_order_line
        UNIQUE (order_id, line_no),

    FOREIGN KEY (order_id)
        REFERENCES sales_orders(id)
);
```

In this model, `id` is an independent key and `(order_id, line_no)` is a **business unique key**, not the primary key. Both approaches carry different trade-offs; choose based on identity lifecycle and how the system references data.

## 16. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `@MapsId("order_id")` cannot find attribute | Used **SQL column name** instead of field name `orderId` inside embedded ID. | Change to `@MapsId("orderId")`. |
| Provider reports duplicate mapping for column `order_id` | Mapped both scalar ID and association separately without linking derived identity properly. | Use `@MapsId` with consistent mappings. |
| Saving child fails because parent is transient | Parent not yet persisted, cascade not configured. | Persist parent first or configure appropriate cascade. |
| Child key has `orderId = null` right after creation | Parent has not been assigned an ID or provider has not yet synced derived ID. | Wait for persistence/flush; never use an unstable key as a collection key. |
| Duplicate key on `(order_id, line_no)` | Created two lines with the same sequence number in one order. | Enforce unique line numbering within parent and keep DB PK. |
| `@IdClass` reports wrong type / missing property | ID class names do not match entity ID attributes; `order` association declared as `SalesOrder` in key instead of ID type `Long`. | Use exact name `order` and type `Long` for single-key parent. |
| `EntityManager.find` returns null even though parent exists | Passed only parent ID or wrong composite key component. | Pass complete `SalesOrderLineId(orderId, lineNumber)`. |
| Changing `line.order` on managed entity fails | Modifying relationship mutates child's primary key. | Treat PK as immutable; if moving is needed, create a new entity and remove/handle old dependent. |
| Deleting parent fails with foreign key error | Children still reference parent; cascade/remove not designed. | Define deletion rules and transactions; handle children first or configure cascade intentionally. |
| Collection count and `line.order` disagree | Updated only the inverse side of a bidirectional relationship. | Use helpers maintaining both sides, especially the owning side. |
| Query loading hundreds of lines fires many parent queries | N+1 from lazy/eager association usage patterns. | Use `JOIN FETCH`/entity graph when parent is needed, or query DTOs. |
| HashMap/HashSet cannot find key after persist | `hashCode` changed when derived ID transitioned from null to assigned value. | Use only stable keys; never mutate keys after adding to hash collections. |
| Child has its own `@GeneratedValue` despite shared PK | Configured two conflicting ID sources. | With shared PK `@MapsId`, derive ID from parent; remove independent child generator. |

### 16.1. Why Not Just Use `insertable = false, updatable = false`?

An older pattern sometimes seen:

```java
@EmbeddedId
private SalesOrderLineId id;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "order_id",
    insertable = false,
    updatable = false
)
private SalesOrder order;
```

This configuration turns the association into a **column-read-only** mapping for SQL writes, requiring code to manually populate `id.orderId`. It works for certain legacy requirements, yet **does not directly express** that the key is derived from the relationship like `@MapsId`.

When standard derived identity is the goal, `@MapsId("orderId")` is clearer and avoids maintaining `order` and `id.orderId` as two disconnected sources of data.

### 16.2. Why Not Add `@GeneratedValue` to `lineNumber`?

`lineNumber` is a sequence number **within a single parent**, not a system-wide independent ID. Standard generators like `SEQUENCE` allocate numbers across a database sequence without knowing to restart from 1 per `order_id`.

If business rules require per-order numbering, the application needs its own concurrency-safe mechanism—for example, performing line edits inside transactions holding a lock on the parent or following aggregate rules. Do not put `@GeneratedValue` on part of a composite key expecting the provider to generate parent-scoped local numbers automatically.

## 17. Practice Scenario: Extending an Order

Suppose `SalesOrder` with ID `501` already exists and has saved:

```text
(order_id, line_no) = (501, 1)
(order_id, line_no) = (501, 2)
```

To add line 3:

```java
SalesOrder order = em.find(SalesOrder.class, 501L);

SalesOrderLine next = new SalesOrderLine(
        order,
        3,
        "Folder",
        10
);

em.persist(next);
```

When the transaction commits successfully, the table holds key `(501, 3)`. If a concurrent transaction also tries to save `(501, 3)`, the **primary key constraint** protects the database against duplicate composite keys; one transaction fails with a constraint error.

If you later want to update the quantity of line 2:

```java
SalesOrderLineId id =
        new SalesOrderLineId(501L, 2);

SalesOrderLine line =
        em.find(SalesOrderLine.class, id);

if (line != null) {
    line.changeQuantity(7);
}
```

Inside a proper transaction, JPA dirty checking synchronizes `quantity` to the database. **The `(501,2)` key does not change**; this is a normal business-attribute update.

To delete line 1:

```java
SalesOrderLine oldLine = em.find(
        SalesOrderLine.class,
        new SalesOrderLineId(501L, 1)
);

if (oldLine != null) {
    em.remove(oldLine);
}
```

After deletion, remaining lines **do not have to be renumbered**; renumbering would inadvertently alter primary keys. If the UI needs consecutive line numbers for display, compute display order separately while keeping `lineNumber` as a stable record identifier.

## 18. Self-Check Questions

**1. When does an entity have derived identity?**  
When all or part of its primary key is determined by the primary key of another entity it references via an association.

**2. Where does `@MapsId("orderId")` get the name `orderId`?**  
It is the component name inside the embedded key `SalesOrderLineId`, not the SQL column name `order_id`.

**3. Does `@EmbeddedId` require `equals/hashCode`?**  
The composite key class must define equality and hash code consistently over all key components, alongside JPA ID requirements such as `Serializable`.

**4. Does `@MapsId` automatically persist an unmanaged parent?**  
No. `@MapsId` describes identity mapping. Cascading and transaction/lifecycle control are separate mechanisms that must be configured appropriately.

**5. Does a shared primary key one-to-one need `@GeneratedValue` on the child?**  
Normally no. The child uses `@MapsId` to receive the ID from the parent; the parent is the key generator source.

**6. With `@IdClass`, why is the `order` attribute in the ID class `Long` while the entity holds `SalesOrder order`?**  
Because of the derived identity rule: a key attribute in the ID class matching an association uses **the identifier type of the referenced entity**.

**7. Can you find an order line using `em.find(SalesOrderLine.class, 501L)`?**  
No. `SalesOrderLine` has a composite key, so you must pass a `SalesOrderLineId` containing both `orderId` and `lineNumber`.

**8. What happens if you change the parent of a managed child?**  
That may change the child's primary key. JPA does not guarantee changing a persistent entity's primary key behaves as a normal update; keep keys stable and create a new child when an identifying association must change.

**9. Why do `(501,1)` and `(502,1)` not collide?**  
Because the key is a **pair** of parent ID and line number; the two pairs differ in their `orderId` component.

**10. Must a dependent entity always use `@MapsId` to have derived identity?**  
No. `@IdClass` with an `@Id`-annotated association is also a way to express derived identity. `@MapsId` is especially clear with `@EmbeddedId` or shared primary keys.

## 19. Summary

**Derived identity from related entities** allows an entity to construct its primary key using the key of an entity it depends on. This mechanism is essential when modeling **composite keys**, **child lines inside aggregates**, **association entities with attributes**, and **shared-primary-key one-to-one relationships**.

Three forms to remember:

```java
// 1. Composite key + parent contributes one key component:
@EmbeddedId
private SalesOrderLineId id;

@MapsId("orderId")
@ManyToOne
private SalesOrder order;
```

```java
// 2. Shared primary key, child takes entire key from parent:
@Id
private Long id;

@MapsId
@OneToOne
private Account account;
```

```java
// 3. Composite key with @IdClass,
// relationship is part of the identity:
@IdClass(SalesOrderLineKey.class)
@Entity
public class SalesOrderLineByIdClass {

    @Id
    @ManyToOne
    private SalesOrder order;

    @Id
    private Integer lineNumber;

    protected SalesOrderLineByIdClass() {}
}
```

Whichever form you choose, keep **Java key attributes ↔ JPA associations ↔ SQL PK/FK columns** consistent. Because the derived relationship determines the child's identity, set it accurately before saving and avoid changing it after the entity is persistent. Transactions, cascades, and database primary key and foreign key constraints work together to maintain the integrity of this model.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API: `@MapsId`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/mapsid)
- [Jakarta Persistence API: `@EmbeddedId`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/embeddedid)
- [Jakarta Persistence API: `@IdClass`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/idclass)
