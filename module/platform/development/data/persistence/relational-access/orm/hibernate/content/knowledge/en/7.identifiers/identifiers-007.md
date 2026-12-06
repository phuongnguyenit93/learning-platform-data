# Derived Identities and `@MapsId`

In Hibernate/Jakarta Persistence, every entity needs an **identifier** (usually a `PRIMARY KEY`) to distinguish records. Normally an entity has its own `id`. However, some entities **cannot establish identity without another entity**: account settings share the exact same ID as the account; an order line is identified by `(order_id, line_no)`; a course enrollment is identified by `(student_id, course_id)`.

These are cases of **derived identity**: all or part of a dependent entity's primary key is taken from a parent entity's primary key. Jakarta Persistence provides the **`@MapsId`** annotation to link a `@OneToOne` or `@ManyToOne` association to that identifier property.

Mastering `@MapsId` helps map **keys that are simultaneously PK and FK** correctly, avoid mapping the same column twice, manage persistence ordering for dependent entities, and keep the Java model aligned with relational database constraints.

## 1. Mental Model: Independent vs. Derived Primary Keys

Suppose we have two tables:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE account_settings (
    account_id BIGINT PRIMARY KEY,
    theme VARCHAR(20) NOT NULL,
    CONSTRAINT fk_settings_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

`account_settings.account_id` is simultaneously:

- **Primary key (PK)** of the `account_settings` row: at most one settings row per account.
- **Foreign key (FK)** referencing `accounts.id`: every settings row belongs to a real account.

Data relationship:

```text
accounts                                   account_settings
+--------+------------+                   +------------+--------+
| id PK  | username   |                   | account_id | theme  |
+--------+------------+                   +------------+--------+
| 101    | "anna"     |------------------>| 101        | "dark" |
| 102    | "binh"     |                   +------------+--------+
+--------+------------+                          PK + FK
                   1 -------- 0..1
```

Here, `AccountSettings`'s ID **is not generated independently**. It is derived from `Account.id`. The set of possible values for `account_settings.account_id` depends on `accounts` keys, and changing ownership would simultaneously change the settings' identity.

Compare this with a one-to-one model using an independent key:

```sql
CREATE TABLE account_settings_independent (
    id BIGINT PRIMARY KEY,               -- separate PK
    account_id BIGINT NOT NULL UNIQUE,   -- unique FK
    theme VARCHAR(20) NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

Both can represent a one-to-one relationship at the data level, yet **only the first model has a derived PK**. In the second model, `id` and `account_id` are two separate attributes; do not use `@MapsId` if you want an independent primary key.

### 1.1. Forms of Derived Identity

| Form | Dependent Entity's Primary Key | Common Association | Typical Mapping |
| --- | --- | --- | --- |
| **Shared PK** | Equal to the parent entity's entire PK | `@OneToOne` | `@Id` + `@OneToOne` + `@MapsId` |
| **Composite PK containing one FK** | `(parent_id, local_key)` | `@ManyToOne` | `@EmbeddedId` + `@MapsId("parentId")` |
| **Composite PK containing multiple FKs** | `(first_parent_id, second_parent_id)` | Two `@ManyToOne` associations | `@EmbeddedId` + multiple `@MapsId("...")` |
| **Composite PK where parent's PK is also composite** | Contains the parent's PK components | `@ManyToOne` or `@OneToOne` | `@EmbeddedId` with attribute typed as parent's key + `@MapsId` |

The common thread is that the **FK forms part or all of the PK**, rather than merely acting as a regular foreign key.

## 2. What Exactly Does `@MapsId` Define?

The standard annotation is imported from:

```java
import jakarta.persistence.MapsId;
```

Placed on a `@OneToOne` or `@ManyToOne` association, it indicates that **this association supplies the primary key value** for the property marked `@Id`, `@EmbeddedId`, or a component inside `@EmbeddedId`.

Example:

```java
@Id
private Long id;

@OneToOne(fetch = FetchType.LAZY, optional = false)
@MapsId
@JoinColumn(name = "account_id")
private Account account;
```

When `account.id = 101`, the identifier of the entity carrying `@MapsId` is also `101`. Hibernate uses the `account` association to populate that value onto the dependent entity's ID.

With a composite key:

```java
@EmbeddedId
private OrderLineId id;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@MapsId("orderId")
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

The string `"orderId"` is the **Java attribute name in the `OrderLineId` class**, not the SQL column name. The `orderId` part of `OrderLineId` receives its value from `PurchaseOrder`'s primary key.

### 2.1. With or Without the `value` Parameter

| Syntax | Meaning |
| --- | --- |
| `@MapsId` or `@MapsId("")` | Association supplies the entire identifier of the dependent entity; typically used with shared PK |
| `@MapsId("orderId")` | Association supplies a single component named `orderId` inside a composite ID |
| `@MapsId("studentId")`, `@MapsId("courseId")` | Two associations supply two distinct components inside a composite ID |

When the entity has a simple single primary key matching the parent's ID type, the attribute name can be omitted. With an `@EmbeddedId` containing **multiple components**, explicitly name the mapped component via `@MapsId("...")`.

`@MapsId` **is not** an ID-number generator like `@GeneratedValue`. It draws the identifier from the **parent association**; whether the parent's key is generated by a sequence, identity, UUID, or manually assigned by the application is a separate mechanism.

## 3. Example 1 — `@OneToOne` Sharing a Primary Key

Build two entities:

- `Account`: an account whose ID is database-generated.
- `AccountSettings`: settings attached to an account, taking the account's ID as its PK.

### 3.1. SQL Tables

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE account_settings (
    account_id BIGINT PRIMARY KEY,
    theme VARCHAR(20) NOT NULL,
    CONSTRAINT fk_account_settings_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
```

`GENERATED BY DEFAULT AS IDENTITY` corresponds to DBMSs such as modern PostgreSQL; other engines may use different key-generation syntax. The PK and FK constraints are the core focus of this lesson.

### 3.2. Parent Entity `Account`

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "username", nullable = false, unique = true)
    private String username;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountSettings settings;

    protected Account() {
    }

    public Account(String username) {
        this.username = Objects.requireNonNull(username);
    }

    public Long getId() {
        return id;
    }

    public AccountSettings getSettings() {
        return settings;
    }

    public void attachSettings(AccountSettings settings) {
        this.settings = Objects.requireNonNull(settings);
        settings.assignAccount(this);
    }
}
```

`mappedBy = "account"` indicates **the owning side of the association is `AccountSettings.account`**. Declaring `cascade` propagates persist/remove from the parent to the child entity in this example. **There is no rule saying `@MapsId` automatically enables cascade**; that is an explicit lifecycle decision on the parent entity.

`orphanRemoval = true` is only appropriate if `AccountSettings` truly depends on `Account`'s lifecycle in the domain. If the system retains data or performs soft deletes, reconsider this option.

### 3.3. Dependent Entity `AccountSettings`

```java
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
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    @Column(name = "account_id")
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    @Column(name = "theme", nullable = false, length = 20)
    private String theme;

    protected AccountSettings() {
    }

    public AccountSettings(String theme) {
        this.theme = Objects.requireNonNull(theme);
    }

    void assignAccount(Account account) {
        this.account = Objects.requireNonNull(account);
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    public String getTheme() {
        return theme;
    }
}
```

Observe four key points:

1. `id` **has no** `@GeneratedValue`; the settings ID comes from `account.id`.
2. `@MapsId` is placed on the **owning association** `AccountSettings.account`, not on `Account.settings`.
3. `@JoinColumn(name = "account_id")` uses the **same column** that is both an FK to `accounts` and the PK of `account_settings`.
4. `fetch = FetchType.LAZY` expresses a lazy-fetching intent; with `@OneToOne`, whether SQL is avoided depends on the association side, bytecode enhancement, and provider. Do not promise that every access to settings will avoid SQL completely.

This model avoids two separate ID columns and does not require `insertable = false, updatable = false` just to prevent duplicate mappings. `@MapsId` expresses column sharing cleanly in standard JPA.

### 3.4. Persisting Parent and Child in One Transaction

In a Java SE application using resource-local transactions:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Account account = new Account("anna");
    AccountSettings settings = new AccountSettings("dark");
    account.attachSettings(settings);

    em.persist(account); // CascadeType.ALL brings settings into the persistence context.

    tx.commit(); // Hibernate synchronizes and commits within the transaction.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

You can picture the SQL result:

```sql
INSERT INTO accounts(username) VALUES ('anna');
-- database issues ID, e.g., 101

INSERT INTO account_settings(account_id, theme)
VALUES (101, 'dark');
```

This is **illustrative SQL**, not a guarantee of the exact SQL sequence Hibernate emits: ID generation, flush ordering, and statement batching depend on mappings, dialect, and version. The invariant after commit is:

```text
Account.id              = 101
AccountSettings.id      = 101
AccountSettings.account = Account with id 101
```

**Do not assume `settings.getId()` is already populated when the constructor runs or immediately after `persist()` before `flush()`.** With `@MapsId`, synchronizing the Java ID value may complete during the flush phase, depending on provider and parent ID generation.

### 3.5. Finding a Dependent Entity Using the Parent's Key

```java
AccountSettings settings = em.find(AccountSettings.class, 101L);

if (settings != null) {
    System.out.println(settings.getTheme());
}
```

There is no need to query by `account.id` with a `JOIN` just to find the child key: `101` is the primary key of `AccountSettings`. When querying via the parent association in JPQL:

```java
AccountSettings settings = em.createQuery(
        "select s from AccountSettings s where s.account.id = :accountId",
        AccountSettings.class
    )
    .setParameter("accountId", 101L)
    .getSingleResult();
```

`getSingleResult()` throws an exception if no result is found (and behaves differently if multiple results exist). For optional lookups, use `find()` by ID or an appropriate query API.

## 4. Why Does a Shared PK Truly Form a One-to-One Relationship?

In `account_settings`, `account_id` is the **PRIMARY KEY**, so two rows cannot coexist:

```text
(account_id=101, theme='dark')
(account_id=101, theme='light')  ← PK violation
```

The FK requires `101` to exist in `accounts`. Combined:

- Each settings row references **exactly one** account.
- Each account has **at most one** settings row.
- An account may **not yet have** settings unless another constraint forces it to exist.

More precisely, the table model expresses **Account 1 → 0..1 AccountSettings**, even though `AccountSettings.account` is required. To require every account to have settings upon creation, enforce it in business logic, transactions, or storage architecture; a child table FK cannot force a parent table to have a child.

This is the distinction between:

- **Relationship cardinality**, enforced via PK/UNIQUE and FK.
- **Mandatory existence of a child for a parent**, usually a business rule.

## 5. Example 2 — `@ManyToOne` Forming Part of a Composite Key

An order line can be identified by:

```text
(order_id, line_no)
```

Where:

- `order_id` comes from the `PurchaseOrder` entity.
- `line_no` is a line number meaningful only **within a single order**.

Order `200` and order `201` can both have line `1`; however, **there cannot be two rows for `(200, 1)`**.

### 5.1. Schema

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_lines_quantity CHECK (quantity > 0)
);
```

Key model:

```text
purchase_orders                      order_lines
+---------+--------------+           +----------+---------+--------------+
| id PK   | order_number |           | order_id | line_no | product_name |
+---------+--------------+           +----------+---------+--------------+
| 200     | "PO-200"     |-----------| 200      | 1       | "Keyboard"   |
|         |              |-----------| 200      | 2       | "Mouse"      |
+---------+--------------+           +----------+---------+--------------+
                                    PRIMARY KEY(order_id, line_no)
                                       ^ FK to purchase_orders.id
```

### 5.2. Composite Key `OrderLineId`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "line_no", nullable = false)
    private Integer lineNo;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNo() {
        return lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

`OrderLineId` is a **key-representing value object**, marked `@Embeddable`. It has a no-arg constructor, key fields, and value-based equality (`equals()`/`hashCode()`); this design follows composite identifier principles in Jakarta Persistence.

To prevent mutating identity after persist, **do not expose arbitrary setters on the key**. `orderId` may start as `null` when a new Java object is created if the parent order's ID has not yet been issued; Hibernate will map this component from the `order` association via `@MapsId`.

### 5.3. Parent Entity `PurchaseOrder`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public Long getId() {
        return id;
    }
}
```

In this example, `PurchaseOrder` does not yet have a `lines` collection. A bidirectional association is unnecessary if business logic does not navigate from order to lines; a **unidirectional association** on `OrderLine.order` suffices to map the derived identity.

### 5.4. Dependent Entity `OrderLine`

```java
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
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_name", nullable = false, length = 150)
    private String productName;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(
        PurchaseOrder order,
        int lineNo,
        String productName,
        int quantity
    ) {
        this.order = Objects.requireNonNull(order);
        this.id = new OrderLineId(null, lineNo);
        this.productName = Objects.requireNonNull(productName);

        if (lineNo <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                "lineNo and quantity must be positive"
            );
        }
        this.quantity = quantity;
    }

    public OrderLineId getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public Integer getLineNo() {
        return id.getLineNo();
    }
}
```

Core mechanism:

```text
order.id = 200
line.id = (orderId = null, lineNo = 1)
line.order = order

@MapsId("orderId")
             ↓
The corresponding primary key value in line.id is derived from order.id

After synchronization:
line.id = (orderId = 200, lineNo = 1)
```

`@MapsId("orderId")` does **not** mean Hibernate gets `lineNo` from the order. It maps only the single composite-key component named `orderId`.

### 5.5. Persisting in Dependency Order

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = new PurchaseOrder("PO-200");
    em.persist(order);

    OrderLine first = new OrderLine(order, 1, "Keyboard", 2);
    OrderLine second = new OrderLine(order, 2, "Mouse", 1);

    em.persist(first);
    em.persist(second);

    // Can flush if needing to read synchronized IDs within the transaction.
    em.flush();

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

After successful synchronization:

```text
purchase_orders.id = 200

order_lines:
(order_id = 200, line_no = 1, product_name = "Keyboard", quantity = 2)
(order_id = 200, line_no = 2, product_name = "Mouse", quantity = 1)
```

In this example, cascading from `OrderLine` up to `PurchaseOrder` is not enabled. The application **persists the parent first**, then persists the dependents in the same transaction. If the parent already exists and is managed, simply attach the reference and persist the line. If using cascades from an aggregate root, declare cascade explicitly on the appropriate side; `@MapsId` by itself does not persist the parent.

Do not treat the exact SQL statement order or whether an ID appears before `flush()` as an immutable contract: `IDENTITY`, `SEQUENCE`, flush modes, and providers can vary those timings.

### 5.6. Finding and Deleting by Composite Key

```java
OrderLineId key = new OrderLineId(200L, 1);

OrderLine line = em.find(OrderLine.class, key);
if (line != null) {
    em.remove(line); // Inside an active transaction.
}
```

`em.find(OrderLine.class, 200L)` **is invalid** for this `@EmbeddedId` entity; the key must be an `OrderLineId` with both components.

With Spring Data JPA, the corresponding repository usually declares:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {
}
```

This repository form is only meaningful when Spring Data JPA is added and configured. Plain Hibernate ORM does not provide `JpaRepository`.

## 6. Example 3 — Primary Key Composed of **Two Foreign Keys**

Course enrollment table:

```sql
CREATE TABLE students (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    id BIGINT PRIMARY KEY,
    title VARCHAR(120) NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

There is no separate `enrollment_id`; an enrollment's identifier is the pair `(student_id, course_id)`.

### 6.1. ID Class for the Composite Key

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {

    @Column(name = "student_id", nullable = false)
    private Long studentId;

    @Column(name = "course_id", nullable = false)
    private Long courseId;

    protected EnrollmentId() {
    }

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = studentId;
        this.courseId = courseId;
    }

    public Long getStudentId() {
        return studentId;
    }

    public Long getCourseId() {
        return courseId;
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

`EnrollmentId` is an `@Embeddable` class used with `@EmbeddedId`. It is **not** an `@IdClass`, even though the class name ends with `Id`.

### 6.2. Entity with Two `@MapsId` Annotations

Suppose `Student` and `Course` are mapped as entities with `@Id Long id` and corresponding rows exist:

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;
import java.time.LocalDateTime;

@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id = new EnrollmentId();

    @MapsId("studentId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @MapsId("courseId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private LocalDateTime enrolledAt;

    protected Enrollment() {
    }

    public Enrollment(Student student, Course course, LocalDateTime at) {
        this.student = java.util.Objects.requireNonNull(student);
        this.course = java.util.Objects.requireNonNull(course);
        this.enrolledAt = java.util.Objects.requireNonNull(at);
    }

    public EnrollmentId getId() {
        return id;
    }
}
```

`Enrollment` has two `@ManyToOne` associations. Each association supplies **one part** of the composite key. Example:

```text
student.id = 13
course.id = 8
          ↓
enrollment.id = (studentId = 13, courseId = 8)
```

The `enrollments` table both represents a many-to-many relationship at the data level and can carry business attributes such as `enrolled_at`, status, and grades. When an intermediate entity with its own data is needed, this mapping usually models the domain better than a plain `@ManyToMany`.

> The `Enrollment` snippets assume `Student` and `Course` entities already exist. In a full application, they need their own `@Entity` and `@Id` mappings, and `Enrollment` must only be persisted after valid references are attached.

## 7. Case Where the Parent Also Has a Composite Key

A dependent entity can include the **parent's entire composite key** as a component of the child's key.

For example, parent `Shipment` has key `(warehouseCode, shipmentNo)`, and child `ShipmentItem` has key `(shipmentKey, itemNo)`:

```text
Shipment PK:     ShipmentId(warehouseCode, shipmentNo)
ShipmentItem PK: ShipmentItemId(shipmentId: ShipmentId, itemNo)
```

Illustrative structure:

```java
@Embeddable
public class ShipmentId implements java.io.Serializable {
    // warehouseCode, shipmentNo, equals(), hashCode(), ...
}

@Embeddable
public class ShipmentItemId implements java.io.Serializable {
    private ShipmentId shipmentId;
    private Integer itemNo;
    // no-arg constructor, equals(), hashCode(), ...
}

@Entity
public class ShipmentItem {

    @EmbeddedId
    private ShipmentItemId id;

    @MapsId("shipmentId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "warehouse_code",
            referencedColumnName = "warehouse_code"
        ),
        @JoinColumn(
            name = "shipment_no",
            referencedColumnName = "shipment_no"
        )
    })
    private Shipment shipment;
}
```

This is an **abbreviated mapping outline**; to compile and run, fully declare `Shipment`, the ID classes, imports, and consistent column mappings. The key point is that `@MapsId("shipmentId")` points to the `shipmentId` attribute having the **same key type as the parent** (`ShipmentId`), while `@JoinColumns` maps all FK columns.

When using `@EmbeddedId`, **do not place entity associations inside the key class just for convenience** if you want portability under Jakarta Persistence. Hibernate supports extensions for associations inside composite IDs, yet the standard and clearer approach is keeping IDs as **key values**, placing associations on the entity, and using `@MapsId`.

## 8. Why Not Just Declare Both `@Id` and `@JoinColumn` Independently?

A mapping that fails to express derived identity:

```java
@Id
@Column(name = "account_id")
private Long id;

@OneToOne
@JoinColumn(name = "account_id")
private Account account;
```

Both attributes attempt to manage **the same column for inserts/updates**, causing Hibernate to report an error like:

```text
Repeated column in mapping ... column: account_id
(should be mapped with insert="false" update="false")
```

Or a developer temporarily adds:

```java
@JoinColumn(
    name = "account_id",
    insertable = false,
    updatable = false
)
```

That workaround resolves the column-writing conflict in some mappings, yet **still forces you to manually keep `id` and `account.id` consistent**. It does not declare that the child's key is derived from the parent's key.

For true derived identity, use:

```java
@Id
private Long id;

@OneToOne(optional = false)
@MapsId
@JoinColumn(name = "account_id")
private Account account;
```

`@MapsId` both expresses domain meaning and directs the provider to unify the PK/FK column rather than maintaining two independent writable attributes.

**Note:** Some models need an FK to reference a parent while the child's PK remains independent. In that case **do not use** `@MapsId`; map a normal `@ManyToOne`/`@OneToOne`, adding `UNIQUE` if a one-to-one relationship is desired.

## 9. Entity Lifecycle and Mandatory Rules of Derived Identity

Jakarta Persistence specifies that if a dependent entity's identifier is derived via `@MapsId` or an `@Id` association, **the dependent cannot become persistent before the parent entity reference has been assigned**.

Distinguish:

- **Setting the parent reference:** `line.order = order` or `settings.account = account`.
- **Making the parent persistent:** `em.persist(order)` or fetching a managed parent.
- **Making the child persistent:** `em.persist(line)`; dependents may cascade from an aggregate root if configured.

A typical workflow:

```text
1. Create or load parent
2. Assign parent to child
3. Persist parent if new (or configure valid cascade)
4. Persist child / cascade persist
5. Flush / commit: provider synchronizes FK + derived PK
```

### 9.1. Child Missing Parent

```java
AccountSettings settings = new AccountSettings("dark");
em.persist(settings); // settings.account has not been set!
```

This is an invalid state for shared-PK derived identity. An error may surface at persist, flush, or commit, depending on provider and flush strategy; typically involving a missing parent reference, identifier, or foreign key.

**Do not work around this by manually setting `settings.id = 101` while leaving `settings.account` as `null`.** With `@MapsId`, the association is the source of identity; it requires a valid reference.

### 9.2. New Parent Not Yet Persisted

```java
Account account = new Account("anna");
AccountSettings settings = new AccountSettings("dark");
account.attachSettings(settings);

em.persist(settings); // Without cascade or managed parent: not guaranteed.
```

Some cases lead to a transient-parent reference error at flush. Do not rely on Hibernate magically reordering or discovering an unmanaged parent object. Instead:

```java
em.persist(account);  // Cascades from Account.settings in the Section 3 example.
```

or persist the parent first, then persist the child if cascades are not used.

### 9.3. `@MapsId` Does Not Mean Cascade Delete

`@MapsId` expresses **identity**, not default **lifecycle management**:

```java
@MapsId
@OneToOne(optional = false)
private Account account;
```

Nothing here is equivalent to:

```java
cascade = CascadeType.REMOVE
orphanRemoval = true
ON DELETE CASCADE
```

Those are independent decisions:

| Mechanism | Effect |
| --- | --- |
| `@MapsId` | Child's key takes key value from the parent association |
| `CascadeType.PERSIST` | Propagates persist along the association where cascade is declared |
| `CascadeType.REMOVE` | Propagates remove along the declared direction |
| `orphanRemoval = true` | Deletes child entity when it becomes orphaned from the owning relation per JPA rules |
| SQL `ON DELETE CASCADE` | Database automatically deletes child rows when parent row is deleted at the FK level |

If soft deletes, auditing, or history retention are needed, cascade remove or orphan removal may be inappropriate. **Never blindly enable cascade from child to parent**, because deleting an order line must never implicitly delete the entire order.

## 10. Can the Parent of a Managed Entity Be Changed?

Consider `OrderLine` with ID `(200, 1)` belonging to `PurchaseOrder(200)`. If you change:

```java
line.setOrder(otherOrder); // Suppose otherOrder.id = 201
```

then domain-wise the key would need to become `(201, 1)`. **Changing the primary key of an already persistent entity is not supported as a normal update** in Jakarta Persistence/Hibernate.

Design rules:

- The primary key establishes the **stable identity** of the entity.
- Changing the parent when the parent's ID is in the PK means **changing identity**.
- If the business truly needs to move a line from one order to another, consider **deleting the old entity and creating a new entity**, with appropriate transactions, constraint checks, and auditing.
- If moving parents happens frequently, question whether the **FK belongs in the PK**. An independent PK with a mutable FK may fit better.

Likewise, `lineNo` in `(order_id, line_no)` should not be arbitrarily modified once the entity is persistent. To change display ordering, keep `line_no` as a stable identifier and add a separate `display_order` column.

## 11. Composite Keys Must Have Accurate `equals()` and `hashCode()`

JPA requires composite primary key classes to have equality semantics consistent with database primary keys. Example:

```java
OrderLineId a = new OrderLineId(200L, 1);
OrderLineId b = new OrderLineId(200L, 1);
OrderLineId c = new OrderLineId(200L, 2);

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
```

Without overriding `equals()`/`hashCode()`, two key objects representing the same `(200, 1)` may be treated as unequal in Java collections, causing confusion in lookups, caches, comparisons, and identity management.

Use ID components with stable `equals/hashCode` compatible with database data type equality. Avoid approximate or frequently shifting types like `double`, `float`, timestamps subject to precision truncation, or strings normalized differently between Java and the database.

### 11.1. Do Not Put Entity References Inside the ID Class to Implement equals

Avoid doing this:

```java
@Embeddable
public class OrderLineId {
    private PurchaseOrder order;
    private Integer lineNo;
}
```

The portable purpose of `@EmbeddedId` is holding **identifier values**, while associations reside on the entity with `@MapsId`. Putting associations inside the ID class can depend on Hibernate extensions, trigger proxy/lazy-loading issues, and complicate equality.

### 11.2. Entity equals/hashCode Can Differ from the Key Class

An entity with a database-generated key typically has a `null` ID before persist. If the entity's `equals/hashCode` relies directly on an ID that shifts from null to a value after persist, putting the entity in a `HashSet` beforehand risks subtle failures.

For this topic, the primary requirement is that the **composite ID class** implements proper equality. Entity equality should be designed consistently with the key generation strategy and lifecycle; do not blindly copy an implementation from the ID class onto the entity.

## 12. Reading Data with JPQL and Repositories

Assume the `OrderLine` entity from Section 5. A JPQL query using ID components:

```java
List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.id.orderId = :orderId " +
        "order by l.id.lineNo",
        OrderLine.class
    )
    .setParameter("orderId", 200L)
    .getResultList();
```

An equivalent query via the association:

```java
List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.order.id = :orderId " +
        "order by l.id.lineNo",
        OrderLine.class
    )
    .setParameter("orderId", 200L)
    .getResultList();
```

Both express the intent, while the actual SQL is generated by Hibernate/dialect. Accessing `l.order.id` in JPQL does not necessarily load the entire parent object; verify actual SQL when tuning.

With Spring Data JPA, you might have:

```java
public interface OrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {

    List<OrderLine> findByIdOrderIdOrderByIdLineNo(Long orderId);
}
```

This derived query follows the `id.orderId` property path. For a composite ID, the repository ID type must be **`OrderLineId`**, not `Long`.

An advanced note: Spring Data JPA `save()` methods must determine whether an entity is new or existing. With **application-assigned IDs** or non-null composite IDs, `isNew` detection may choose `merge()` instead of `persist()` unless a version field or custom newness detection is configured. `@MapsId` **does not bypass** this rule. When insert behavior and cascade ordering matter, understand how the repository detects new/managed state or use `EntityManager.persist()` at the appropriate boundary.

## 13. `@MapsId` and Related Annotations: Which One to Choose?

| Tool | When to Use | Relation to Derived Identity |
| --- | --- | --- |
| `@Id` | Entity has a simple single ID property | Can combine with `@MapsId` to share PK with parent |
| `@GeneratedValue` | Entity generates its own ID via a chosen strategy | **Usually belongs on the parent**, not on a child key populated by `@MapsId` |
| `@EmbeddedId` | Entity uses an object representing a composite key | Combines with `@MapsId("field")` so part of the key comes from an FK |
| `@IdClass` | Entity represents a composite key via multiple `@Id` attributes | Alternative JPA option for composite identity; mapping differs from `@EmbeddedId` |
| `@MapsId` | `@OneToOne`/`@ManyToOne` association supplies all or part of the PK | Core of derived identity |
| `@JoinColumn` / `@JoinColumns` | Specifies FK column names and referenced columns | Must align with the dependent PK columns |
| `@PrimaryKeyJoinColumn` | Configures joins via primary key in certain models | May require manually synchronizing ID values instead of `@MapsId`'s derived identity behavior |
| `@UniqueConstraint` / SQL `UNIQUE` | Prevents duplicate FKs to form a one-to-one relationship | Does not make the FK a PK |
| `cascade`, `orphanRemoval` | Controls propagation of actions and lifecycle | Independent of how IDs are created/mapped |
| `@NaturalId` (Hibernate-specific) | Unique business identifier, e.g., customer code | Does not replace JPA primary keys and is not `@MapsId` |

### 13.1. When to Consider `@IdClass`?

If you want to expose composite ID components as direct `@Id` attributes on the entity, `@IdClass` can be used. However, do not view `@IdClass` and `@EmbeddedId` as mere syntax differences: JPQL paths, code structure, and equality rules differ.

This lesson's examples use `@EmbeddedId` because it groups key components into a readable **value object** and illustrates `@MapsId("orderId")` clearly. In systems already using `@IdClass`, follow the mapping rules for your Jakarta Persistence version and decide whether to migrate based on existing architecture.

### 13.2. `@PrimaryKeyJoinColumn` Differs from `@MapsId`

An older-style shared primary key mapping might use `@PrimaryKeyJoinColumn`:

```java
@Id
private Long id;

@OneToOne
@PrimaryKeyJoinColumn(name = "account_id")
private Account account;
```

With that approach, in specific models the developer must ensure **the child ID is manually synchronized from the parent ID**. `@MapsId` directly expresses deriving the ID through the association and is usually the better fit for standard JPA derived identity.

## 14. Diagnosing Errors When Using `@MapsId`

### 14.1. Missing Parent Reference

Symptom: persisting child without a parent causes an identifier/constraint error or transaction rollback.

Cause: the dependent entity does not know where to derive its identity from.

Resolution: **assign the parent association before persist**, using a valid parent object and proper cascade/save ordering.

### 14.2. `TransientPropertyValueException` or Transient Reference Errors

Symptom: Hibernate reports that an object references an unsaved entity.

Common cause: the child is persisted while a new parent remains transient without the required cascade.

Resolution: persist the parent first or declare cascade from the aggregate root in the right direction, then persist the dependent within the transaction.

### 14.3. `Repeated column in mapping`

Symptom: the same column such as `account_id` or `order_id` is mapped multiple times for writing.

Cause: declaring both a scalar ID and an independent association attempting to manage the same column without an appropriate `@MapsId` model.

Resolution: decide whether the column truly belongs to the PK/FK; if so, use `@MapsId`. If it is just a separate read property, configure ownership and writability properly.

### 14.4. SQL Foreign Key Violation

Symptom: inserting into `order_lines` fails because `order_id` does not exist in `purchase_orders`.

Cause: parent does not exist, wrong transaction, wrong order/cascade policy, or invalid ID/reference used.

Resolution: ensure the parent is persistent and properly synchronized, use valid keys, and check SQL and transaction boundaries.

### 14.5. `PRIMARY KEY` or `UNIQUE` Violation

Symptom: creating two `Enrollment` rows with the same `(student_id, course_id)`, or creating two settings rows for the same account.

Cause: domain logic attempted to create two entities with identical identity.

Resolution: choose the proper business behavior—**create new, update existing, or reject the request**. Never drop PK/UNIQUE constraints if they accurately model the domain.

### 14.6. `@MapsId("...")` Field Name Mismatch

Symptom: Hibernate cannot find the specified attribute or reports an invalid mapping.

Cause: `@MapsId("order_id")` used the **SQL column name**, whereas the embeddable declared the **Java field name** `orderId`.

Wrong:

```java
@MapsId("order_id")
@ManyToOne
private PurchaseOrder order;
```

Correct when the ID class has field `orderId`:

```java
@MapsId("orderId")
@ManyToOne
private PurchaseOrder order;
```

### 14.7. Changing Parent or PK Component After Persist

Symptom: identifier-altered error, inconsistent updates, or hard-to-track data.

Cause: a derived primary key is entity identity, not a business field meant for arbitrary editing.

Resolution: create a new identity if changing parent is required, or design an independent PK if reassigning parents is a normal business operation.

## 15. Database Design, Migrations, and Performance

### 15.1. Defining Keys in the Database to Enforce Invariants

`@MapsId` handles the Java mapping; the database requires matching constraints:

```sql
PRIMARY KEY (order_id, line_no)
FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
```

Do not rely on annotations alone. ETL jobs, admin scripts, and external systems outside Hibernate may also write data, so **database PK/FK constraints** remain an essential safeguard.

### 15.2. Composite Key Indexing

With PK `(order_id, line_no)`, many DBMSs create an index on that column combination. Queries like:

```sql
SELECT *
FROM order_lines
WHERE order_id = ?
ORDER BY line_no;
```

can usually leverage that index well. Queries filtering only by `line_no`, however, may not use that index as efficiently depending on engine and statistics. Column order in a composite PK affects query/index design; do not choose it solely because a column is an FK.

### 15.3. Not Every Dependent Relationship Should Use a Composite PK

Advantages of `(order_id, line_no)`:

- Naturally constrains each line number to be unique within each order.
- Key clearly expresses parent-scoped identity.
- Avoids adding an extra `id` column if no other requirement demands it.

Limitations:

- Any other table referencing a specific order line must carry **both columns**.
- The domain might later need to move lines between orders or change `lineNo`, altering identity.
- APIs/URLs/DTOs with composite keys may require extra serialization and validation logic.
- With wider PKs (multiple foreign keys or long codes), propagated indexes and foreign keys can increase storage and join costs.

If many external systems reference `OrderLine`, an independent PK can be easier to operate while still enforcing a unique constraint:

```sql
CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    UNIQUE (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

In this design, **do not use `@MapsId`** because `order_id` is not part of the primary key.

### 15.4. Switching from a Regular FK to a Shared PK Requires Planned Migration

Suppose settings currently has `(id PK, account_id UNIQUE FK)` and needs to move to `(account_id PK/FK)`. Do not just change annotations:

1. Check `account_id` for nulls, duplicates, or orphan rows.
2. Check whether any table references the old `settings.id`; update those FKs and consumers.
3. Design migrations to alter PKs, FKs, indexes, and prepare a DBMS-appropriate rollback plan.
4. Update entity mappings, DTOs, endpoints, and queries using the ID.
5. Verify inserts, updates, removes, and loading work on the new schema.

Complexity depends on live data and database key-modification capabilities. Hibernate schema generation does not replace controlled migrations in production.

## 16. Best Practices When Building Aggregates

A derived ID often signals that the child entity lives inside the **parent's context**, though it does not by itself define Domain-Driven Design aggregate boundaries.

If `AccountSettings` exists only alongside `Account`:

```text
Account aggregate
 ├── Account (aggregate root, ID generated independently)
 └── AccountSettings (shared PK via @MapsId)
```

`Account` can create and attach settings, enabling cascade persist and orphanRemoval as needed. Yet if the child has a distinct lifecycle or transaction boundary, re-evaluate cascade and lifecycle choices.

For `OrderLine`:

```text
PurchaseOrder aggregate
 ├── PurchaseOrder(id)
 └── OrderLine(orderId, lineNo)
```

Helpful guidelines:

- Create children through methods on the aggregate root to attach the proper parent.
- Issue `lineNo` under a per-order uniqueness policy, accounting for concurrent requests.
- Disallow arbitrary `setOrder()` or `setLineNo()` calls after persist.
- Define clear rules for deleting lines, deleting orders, and auditing.
- Keep transactions short and measure queries when traversing collections.
- Do not assume `@MapsId` loads the relationship automatically when only the ID is needed; decide fetching strategies separately.

For instance, if two concurrent requests compute "next line number = MAX(line_no) + 1" on the same order, both can pick the same number and one will hit a PK conflict. Locking, sequence allocation, or concurrency control is required; `@MapsId` **does not solve race conditions by itself**.

## 17. Checking a Mapping with Concrete Questions

Before choosing `@MapsId`, ask yourself:

| Question | If the Answer Is "Yes" |
| --- | --- |
| Does the child's PK equal the parent's entire PK? | Consider shared PK with `@OneToOne @MapsId` |
| Does the child's PK contain an FK to the parent? | Consider `@EmbeddedId` + `@MapsId("...")` |
| Can a child exist without knowing its parent? | If not, derived identity reflects that constraint |
| Does the parent need to change during the child's lifetime? | If frequently, reconsider putting the parent FK in the PK |
| Does the child need a stable ID for external systems to reference? | Consider an independent PK + unique constraint instead of a composite PK |
| Are matching PK/FK or UNIQUE constraints already in the database? | Java mappings must align with the managed schema |
| Who persists/removes the child entity? | Configure cascade and orphan removal explicitly; do not rely on `@MapsId` |
| Is portability across Jakarta Persistence required? | Use key value types and `@MapsId`; avoid embedding entity associations directly in embedded IDs |

`@MapsId` can be combined with other business rules, yet `@MapsId` itself only expresses **how identity is determined**.

## 18. Practice Scenarios

### Scenario 1: Employee Profile

Tables `employees(id PK)` and `employee_profiles(employee_id PK/FK, address, avatar_url)`. Each employee has at most one profile. Which form should `EmployeeProfile` use?

**Hint:** `@Id Long id` and `@OneToOne @MapsId @JoinColumn(name = "employee_id") Employee employee`; no `@GeneratedValue` on `EmployeeProfile.id`.

### Scenario 2: Invoice Line

Table `invoice_lines(invoice_id, line_no, item_code, quantity)` has PK `(invoice_id, line_no)`. How does a line's ID depend on the invoice's ID?

**Hint:** `@EmbeddedId InvoiceLineId(invoiceId, lineNo)`, paired with `@ManyToOne @MapsId("invoiceId")` referencing `Invoice`; `lineNo` is assigned per invoice scope.

### Scenario 3: User-to-Role Join Table

Table `user_roles(user_id, role_id, assigned_at)` has PK `(user_id, role_id)`. A role assignment is identified by two associations. What should be used?

**Hint:** An `@EmbeddedId` with `userId` and `roleId`, and two `@ManyToOne` associations with `@MapsId("userId")` and `@MapsId("roleId")`. If the table had no business attributes and needed no separate entity, `@ManyToMany` could be an alternative; weigh access and mutability requirements.

### Scenario 4: Moving a Line from Order 10 to Order 11

The line's identity is `(10, 3)`. Should you just mutate `line.order` to `Order(11)` while the line is still managed?

**Hint:** No. That alters the primary key to `(11, 3)`. Depending on business rules, delete/re-create the line within a transaction or redesign the key if moving orders happens often.

### Scenario 5: Data Disappears After Deleting Parent

A system uses `orphanRemoval=true` and `CascadeType.ALL` on `Account.settings`; deleting `Account` removes the settings. Is `@MapsId` responsible?

**Hint:** No. `@MapsId` handles identity. Deletion depends on `CascadeType.REMOVE` (included in `ALL`), orphan removal, and/or database FK cascades. Distinguish these before modifying.

### Scenario 6: Wrong Field Name

The ID class has field `invoiceId`, while the entity uses `@MapsId("invoice_id")`. Result?

**Hint:** The string in `@MapsId` must reference the **Java attribute name** `invoiceId`, not the column name `invoice_id`.

### Scenario 7: Querying by ID

`OrderLine` uses `@EmbeddedId OrderLineId`. Is `EntityManager.find(OrderLine.class, 1L)` valid?

**Hint:** No. Pass `new OrderLineId(orderId, lineNo)` as the primary key; the ID type is `OrderLineId`.

## 19. Official Documentation

- [Jakarta Persistence 3.2 — Specification: derived identities](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): defines derived PKs, `@MapsId` rules, simple/composite keys, and parent–dependent relationships.
- [Jakarta Persistence 3.2 — `@MapsId` API](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/mapsid): `ManyToOne`/`OneToOne` associations, meaning of `value`, and parent-assignment requirements before persist.
- [Jakarta Persistence 3.2 — `@EmbeddedId` API](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/embeddedid): requirements for composite IDs and combining with `@MapsId`.
- [Hibernate ORM User Guide — Identifiers / Derived Identifiers](https://docs.hibernate.org/stable/orm/userguide/html_single/): identifier types in Hibernate and notes on composite identifiers.
- [Jakarta Persistence 3.2 — `@OneToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/onetoone) and [Jakarta Persistence 3.2 — `@ManyToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/manytoone): association mappings used alongside `@MapsId`.

Examples use the `jakarta.persistence.*` namespace from modern Jakarta Persistence. Older JPA apps may still use `javax.persistence.*`; when upgrading, align the API, Hibernate, and framework together rather than swapping imports in a single entity.

## Conclusion

**Derived identity** means a child entity's identity is formed from the identity of one or more parent entities. The **`@MapsId`** annotation binds a `@OneToOne` or `@ManyToOne` association to that key portion:

- **`@Id` + `@OneToOne @MapsId`** when child and parent share the exact same primary key.
- **`@EmbeddedId` + `@ManyToOne @MapsId("parentId")`** when the child's composite key contains an FK to the parent.
- Multiple **`@MapsId("...")`** annotations can be used when a composite key combines components from multiple parents.

To map correctly, always set parent references before persisting the dependent, persist parents under an appropriate lifecycle, implement equality on composite IDs, keep PKs stable once persistent, and protect constraints in the database with real PK/FK definitions. `@MapsId` solves **identity mapping**; cascading, deletion, fetching, transactions, and concurrency must still be designed separately to match business needs.
