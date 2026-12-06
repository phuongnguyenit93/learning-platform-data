# Using `@MapsId` for Shared Keys or Keys with Linked Components

In JPA, an entity is identified by its primary key (`@Id` or `@EmbeddedId`). Usually each entity's primary key is assigned independently, such as with `@GeneratedValue`. However, some data models require **an entity's identifier to depend on the identifier of another entity**:

- An `AccountProfile` has a primary key **identical to** the corresponding `Account`'s key: a one-to-one relationship with a **shared primary key**.
- An `OrderLine` has a composite key **(order_id, line_no)**. The `order_id` portion is simultaneously a foreign key pointing to `PurchaseOrder`: this is a **composite key with a linked component**.
- An `Enrollment` record has a composite key **(student_id, course_id)**; each component comes from a `@ManyToOne` association.

If you merely declare the key columns and associations independently, developers easily end up having to **manually synchronize two representations of the same value**: `orderLine.id.orderId` and `orderLine.order.id`, or `profile.id` and `profile.account.id`. JPA provides the **`@MapsId`** annotation to express this relationship directly.

**`@MapsId` tells the provider that a `@ManyToOne` or `@OneToOne` association supplies the identifier value for the entire primary key or one attribute within the dependent entity's primary key.** When configured properly, the entity relationship and the dependent entity's identifier are mapped consistently over the same foreign key/primary key column.

This lesson belongs to the **composite keys** topic, though we first examine the simpler shared-key model because that is the case where `@MapsId` takes no `value` argument. We then extend to `@EmbeddedId` with one or multiple linked components.

## 1. The Concept of Derived Identity

An entity is said to have **derived identity** when its identifier depends on a relationship with another entity (its parent, principal, or identity owner).

Three common forms:

| Identity Form | Dependent Entity | Source of Identifier Value | `@MapsId` |
|---|---|---|---|
| **Shared primary key** | `AccountProfile` | Entire ID comes from `Account.id` | `@MapsId`, without an attribute name |
| **One component of a composite key** | `OrderLine` | `OrderLineId.orderId` comes from `PurchaseOrder.id` | `@MapsId("orderId")` |
| **Multiple linked components** | `Enrollment` | `studentId` from `Student.id`, `courseId` from `Course.id` | Two `@MapsId("...")` on the two associations |

Distinguish three concepts:

1. **Primary key:** a column or set of columns uniquely identifying a row in a table.
2. **Foreign key:** a column or set of columns referencing a key in another table, checked by the database when constrained.
3. **Derived identity:** on the dependent entity, part or all of the primary key is simultaneously sourced from an association; the corresponding columns are typically **both PK and FK**.

Example:

```text
accounts                         account_profiles
+----------+                     +----------+-------------+
| id (PK)  |                     | id (PK)  | language    |
+----------+                     +----------+-------------+
| 21       | <--- PK/FK --------- | 21       | vi          |
+----------+                     +----------+-------------+

account_profiles.id is simultaneously:
  - Primary key of account_profiles
  - Foreign key to accounts.id
```

In this example, `AccountProfile` **does not need its own sequence/identity generator**. The profile's primary key value is derived from the linked account.

## 2. What Does `@MapsId` Mean in JPA?

The annotation lives in the `jakarta.persistence` package:

```java
import jakarta.persistence.MapsId;
```

It is placed on the **relationship field or getter** on the dependent entity, typically paired with `@OneToOne` or `@ManyToOne`.

There are two basic forms:

```java
// The association supplies the entire single/dependent key for the dependent entity.
@OneToOne
@MapsId
private Account account;
```

```java
// The association supplies one component inside @EmbeddedId.
@ManyToOne
@MapsId("orderId")
private PurchaseOrder order;
```

**`value` in `@MapsId("orderId")` is the Java property name inside the composite key class**, not the SQL column name and not the table name.

When an association maps to a single key field with a matching ID type, omit `value`. When a composite key has a component corresponding to the parent entity, explicitly specify that component's name so the provider knows where to place the association's ID.

### What Does `@MapsId` Do and Not Do?

| Responsibility | Handled by `@MapsId`? |
|---|---|
| Expresses that the association supplies all/part of identity | **Yes** |
| Coordinates metadata between `@Id`/`@EmbeddedId` and the foreign-key association | **Yes** |
| Lets the provider derive the ID value from the linked entity | **Yes**, per derived identity rules |
| Automatically creates/persists the parent entity when not yet persisted | **No** |
| Automatically enables `CascadeType.PERSIST` or `REMOVE` | **No** |
| Automatically creates foreign-key constraints on an existing database | **Not guaranteed**; depends on DDL/migrations |
| Allows mutating an entity's primary key after saving | **No** |
| Guarantees lazy loading across all providers/configurations | **No** |

`@MapsId` is **ORM identity metadata**, not a SQL statement or a cascading directive.

## 3. Case 1: Shared Primary Key with `@OneToOne`

Suppose an application has `accounts` and `account_profiles`. Each account has at most one extended profile; the profile exists solely to supplement that account.

Requirements:

- `Account` has a numeric ID assigned by the database.
- `AccountProfile` has no independent ID.
- `AccountProfile.id == Account.id` for the matching account.
- `account_profiles` uses column `id` simultaneously as its primary key and foreign key.

### 3.1. Parent Entity `Account`

```java
package example.domain;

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

    @Column(nullable = false, unique = true, length = 100)
    private String username;

    protected Account() {
    }

    public Account(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username is required");
        }
        this.username = username;
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }
}
```

This is a standard parent entity: `Account.id` is generated via `GenerationType.IDENTITY` and stored in `accounts`.

### 3.2. Dependent Entity `AccountProfile`

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapsId;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "id", nullable = false)
    private Account account;

    @Column(name = "language_code", nullable = false, length = 10)
    private String languageCode;

    protected AccountProfile() {
    }

    public AccountProfile(Account account, String languageCode) {
        if (account == null || languageCode == null || languageCode.isBlank()) {
            throw new IllegalArgumentException("account and language are required");
        }
        this.account = account;
        this.languageCode = languageCode;
    }

    public Long getId() {
        return id;
    }

    public Account getAccount() {
        return account;
    }

    public String getLanguageCode() {
        return languageCode;
    }

    public void changeLanguage(String languageCode) {
        if (languageCode == null || languageCode.isBlank()) {
            throw new IllegalArgumentException("language is required");
        }
        this.languageCode = languageCode;
    }
}
```

Examine each key annotation:

| Declaration | Role |
|---|---|
| `@Id private Long id` | Primary key of `AccountProfile` |
| `@OneToOne(optional = false)` | Each profile depends on one account |
| `@MapsId` | The entire `AccountProfile.id` is derived from `Account.id` |
| `@JoinColumn(name = "id")` | Profile's `id` column is also the join/FK column to `accounts.id` |
| No `@GeneratedValue` on profile | Profile uses the account's ID rather than generating its own |

Notably, **you do not need to call `profile.setId(account.getId())`**. The `profile.account` association designates the identity source; the provider synchronizes the value via `@MapsId`.

`@OneToOne(fetch = FetchType.LAZY)` requests lazy loading. With one-to-one associations, actual runtime behavior also depends on the provider, bytecode enhancement, proxies, and association direction. `@MapsId` does not guarantee every access remains lazy.

### 3.3. Corresponding Relational Schema

```sql
CREATE TABLE accounts (
    id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    id            BIGINT PRIMARY KEY,
    language_code VARCHAR(10) NOT NULL,
    CONSTRAINT fk_profile_account
        FOREIGN KEY (id) REFERENCES accounts(id)
);
```

The DDL uses illustrative identity syntax; adjust it for your target DBMS.

Here:

1. `accounts.id` is assigned by the database/provider via `IDENTITY`.
2. `account_profiles.id` is an ordinary `BIGINT` column, **with no separate auto-increment mechanism**.
3. The primary key `account_profiles.id` prevents two profiles from sharing one account ID.
4. Foreign key `fk_profile_account` prevents a profile from pointing to a non-existent account.

The **PK + FK** constraint pair expresses the one-to-one relationship at the database layer. `@MapsId` expresses the same meaning at the JPA model layer.

### 3.4. Creating Data in a Transaction

Java SE example using a resource-local `EntityManager`:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Account account = new Account("minh");
    em.persist(account);

    AccountProfile profile = new AccountProfile(account, "vi");
    em.persist(profile);

    em.getTransaction().commit();

    System.out.println("Account id: " + account.getId());
    System.out.println("Profile id: " + profile.getId());
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

In this flow, `account` enters the persistence context before `profile`. For `IDENTITY`, the provider may execute an early `INSERT` to obtain the account's ID and then use that ID when inserting the profile. With other key generation strategies, exact timing of ID allocation and row insertion may vary.

**Illustrative outcome**:

```text
accounts
id   username
31   minh

account_profiles
id   language_code
31   vi
```

What the model guarantees is that the profile's key is tied to the account's key. Do not rely on when `profile.id` becomes non-`null` before `flush`; if the application needs a synchronized value for a subsequent step, operate inside an appropriate transaction and consider calling `flush()`.

### 3.5. Can the Relationship Be Mapped Bidirectionally?

Yes. To navigate from `Account` to `AccountProfile`, add the inverse side on `Account`:

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountProfile profile;

public void attachProfile(AccountProfile profile) {
    if (profile == null) {
        throw new IllegalArgumentException("profile is required");
    }
    this.profile = profile;
    // Synchronize profile.account via an appropriate constructor/helper.
}
```

This snippet illustrates inverse-side metadata; real usage requires imports and a helper keeping **both sides of the association** consistent. `mappedBy = "account"` indicates that `AccountProfile.account` owns the relationship. Do not put `@JoinColumn` on both sides expecting two columns to synchronize automatically.

`cascade = CascadeType.ALL` is a separate lifecycle choice. In a strictly dependent relationship, `PERSIST` and `REMOVE` may make sense, though deletion policies must be evaluated carefully. **`@MapsId` does not automatically imply cascade**; without cascade configured, the application must still persist related entities in the right order and transaction scope.

## 4. Case 2: Composite Key with One Component Derived from an Association

This is the central scenario for `@MapsId` in a lesson on **composite keys**.

An order has multiple lines. Each line is distinguished by:

- `order_id`: ID of the order containing the line.
- `line_no`: line sequence number **within the order**.

`OrderLine`'s primary key is the pair **`(order_id, line_no)`**. Different orders can each have `line_no = 1`, yet there cannot be two rows with `(order_id = 42, line_no = 1)`.

```text
purchase_orders                   order_lines
+----------+                     +----------+---------+-------+
| id (PK)  |                     | order_id | line_no | sku   |
+----------+                     +----------+---------+-------+
| 42       | <--- FK ------------ | 42       | 1       | A100  |
| 43       |                     | 42       | 2       | B200  |
+----------+                     | 43       | 1       | C300  |
                                 +----------+---------+-------+
                                 PRIMARY KEY(order_id, line_no)
```

### 4.1. Parent Entity `PurchaseOrder`

```java
package example.domain;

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

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("orderCode is required");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }
}
```

### 4.2. Composite Key Class `OrderLineId`

`@Embeddable` holds the **identifying values**, not the association itself:

```java
package example.domain;

import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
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

Points to note:

- `OrderLineId` **is not an entity**, so it has no `@Entity` or standalone `@Id`.
- It has an appropriate no-arg constructor and implements `Serializable` for broad JPA compatibility and traditional key contracts.
- `equals`/`hashCode` compare all key attributes rather than object identity.
- `orderId` comes from `PurchaseOrder.id`, while `lineNo` is supplied by business logic.
- Once the entity is persistent, key components must be treated as stable; do not expose APIs allowing arbitrary mutation of `orderId` or `lineNo`.

### 4.3. Child Entity with `@EmbeddedId` and `@MapsId("orderId")`

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @EmbeddedId
    private OrderLineId id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("orderId")
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    protected OrderLine() {
    }

    public OrderLine(PurchaseOrder order, int lineNo, String sku) {
        if (order == null || lineNo <= 0 || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.order = order;
        this.id = new OrderLineId(null, lineNo);
        this.sku = sku;
    }

    public OrderLineId getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public String getSku() {
        return sku;
    }
}
```

Here:

- `@EmbeddedId` declares `OrderLineId` as the composite primary key.
- `@ManyToOne` declares the association from the order line to the purchase order.
- **`@MapsId("orderId")`** confirms that `OrderLineId.orderId` is derived from `OrderLine.order.id`.
- `@JoinColumn(name = "order_id")` specifies the **database column** participating in both the composite key and the foreign key.
- The remaining `lineNo` is the business-assigned key part; it does not come from the parent entity's ID.

Passing `new OrderLineId(null, lineNo)` is intentional: before `PurchaseOrder` is persisted, its auto-generated ID may not yet exist. The provider is responsible for synchronizing the `@MapsId` key component during persistence.

**The name inside `@MapsId("orderId")` must match `orderId` in `OrderLineId`.** Writing `@MapsId("order_id")` confuses the SQL column name with the Java property name.

### 4.4. Mapping the Composite Key Columns

We want this schema:

```sql
CREATE TABLE purchase_orders (
    id         BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no  INTEGER NOT NULL,
    sku      VARCHAR(50) NOT NULL,
    CONSTRAINT pk_order_lines
        PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Under certain naming strategies, if column names inside `@EmbeddedId` are left implicit, columns derived from `orderId` and `lineNo` might differ from `order_id`/`line_no`. To map reliably to the schema above, declare them on the key class:

```java
@Embeddable
public class OrderLineId implements Serializable {
    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_no")
    private Integer lineNo;

    // Constructors, getters, equals, and hashCode as in the previous example.
}
```

The `order_id` column now lives inside `@EmbeddedId` and serves as the join column of `@ManyToOne`. `@MapsId("orderId")` states explicitly that **it is one column serving two unified mapping purposes**, avoiding two independent writable key sources.

Do not arbitrarily add `insertable = false, updatable = false` to `@JoinColumn` simply because you see two paths touching the same column. Read-only settings have separate semantics and can break derived identity if used as a workaround to avoid configuring `@MapsId`. Let the provider coordinate the key via standard annotations.

### 4.5. Saving the Parent Entity and Order Lines

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    PurchaseOrder order = new PurchaseOrder("PO-2026-0042");
    em.persist(order);

    OrderLine line1 = new OrderLine(order, 1, "SKU-A");
    OrderLine line2 = new OrderLine(order, 2, "SKU-B");

    em.persist(line1);
    em.persist(line2);

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Logically, the two lines are saved with key pairs:

```text
OrderLine 1: (order_id = ID of newly created order, line_no = 1)
OrderLine 2: (order_id = ID of newly created order, line_no = 2)
```

`em.persist(order)` is called first so the provider can manage the parent's ID. Creating an `OrderLine` pointing to a transient `PurchaseOrder` without persisting the parent and without an appropriate cascade can fail on flush because the association references an unsaved entity.

### 4.6. Why Use `@MapsId("orderId")` Instead of Setting Both Manually?

Never create two sources that can conflict:

```java
line.id.orderId = 42L; // Suppose code exposed a setter.
line.order = orderWithId99; // ID from association differs from ID in key.
```

In the `@MapsId` model, the association is the source of truth for the linked identity component. Business code sets `order` properly and lets the provider sync `orderId`. Once persistent, do not move a line to another order by reassigning `order`: that mutates **part of the primary key**. The safe approach is creating a new line with the appropriate identity and handling the old line per business rules.

## 5. Case 3: Two Associations Forming the Entire Composite Key

A many-to-many join table sometimes should not be mapped solely with `@ManyToMany`. When the join record carries business attributes such as enrollment date, status, or grade, create an **association entity**.

Example:

```text
students              enrollments                    courses
+---------+          +----------------------------+  +---------+
| id (PK) | <------  | student_id (PK, FK)        |  | id (PK) |
+---------+          | course_id  (PK, FK)        | ----> 
                     | enrolled_at                |
                     +----------------------------+

PRIMARY KEY(student_id, course_id)
```

`Enrollment` has composite key `(studentId, courseId)`. Both components are derived from the two associations `student` and `course`.

### 5.1. Key Class

```java
package example.domain;

import java.io.Serializable;
import java.util.Objects;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class EnrollmentId implements Serializable {
    @Column(name = "student_id")
    private Long studentId;

    @Column(name = "course_id")
    private Long courseId;

    protected EnrollmentId() {}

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

### 5.2. Association Entity

Assume `Student` and `Course` both have `@Id Long id`:

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "enrollments")
public class Enrollment {
    @EmbeddedId
    private EnrollmentId id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("studentId")
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("courseId")
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    protected Enrollment() {}

    public Enrollment(Student student, Course course, Instant enrolledAt) {
        if (student == null || course == null || enrolledAt == null) {
            throw new IllegalArgumentException("Enrollment data required");
        }
        this.student = student;
        this.course = course;
        this.enrolledAt = enrolledAt;
        this.id = new EnrollmentId(null, null);
    }

    public EnrollmentId getId() {
        return id;
    }
}
```

**Notable point:** two associations simultaneously participate in constructing a single `@EmbeddedId`. `@MapsId("studentId")` and `@MapsId("courseId")` target **two different properties**, letting the provider pull each related entity's key into the right component.

A matching schema:

```sql
CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL,
    course_id   BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id)  REFERENCES courses(id)
);
```

Because `(student_id, course_id)` is the primary key, a student cannot have two `Enrollment` rows with the same key for one course. If the business allows re-enrolling in the same course multiple times, add another identifying component (such as `attemptNo`) or adopt a surrogate key with unique constraints matching the new rule.

### 5.3. Saving an Enrollment

```java
Student student = em.find(Student.class, studentId);
Course course = em.find(Course.class, courseId);

if (student == null || course == null) {
    throw new IllegalArgumentException("Student or course does not exist");
}

Enrollment enrollment = new Enrollment(student, course, Instant.now());
em.persist(enrollment);
```

This snippet assumes execution **inside an appropriate transaction**. `student` and `course` are existing entities loaded via `find`. The provider uses their identifiers to populate `Enrollment`'s composite key.

No `@GeneratedValue` is needed for `EnrollmentId.studentId` or `courseId` because those values come from the associations. `Student` and `Course` IDs can use whatever generation strategy each parent entity defines.

## 6. `@MapsId` with Single vs. Composite Keys: Mechanism Comparison

| Comparison Point | One-to-One Shared PK | Composite Key Component | Two FKs in Composite Key |
|---|---|---|---|
| Dependent entity | `AccountProfile` | `OrderLine` | `Enrollment` |
| Key annotation | `@Id Long id` | `@EmbeddedId OrderLineId id` | `@EmbeddedId EnrollmentId id` |
| Association supplying ID | `@OneToOne Account` | `@ManyToOne PurchaseOrder` | Two `@ManyToOne` |
| `@MapsId` | Parameterless | `@MapsId("orderId")` | `@MapsId("studentId")`, `@MapsId("courseId")` |
| Column that is both PK & FK | `id` | `order_id` | `student_id`, `course_id` |
| Remaining key component | None | `line_no` | None |
| Auto-generated ID on dependent side | No | Not for FK part; `lineNo` is app-defined | No |

The exact same derived-identity mechanism solves all three models. What changes is **how much of the ID comes from associations**, and how the key is typed in Java.

## 7. Distinguishing `@MapsId` from `@JoinColumn` and `@PrimaryKeyJoinColumn`

These annotations often appear around the same problems, yet they are not completely interchangeable.

### `@JoinColumn`

`@JoinColumn(name = "order_id")` specifies the **join/foreign key column** for an association. An ordinary association with `@JoinColumn` does not mean that column participates in the primary key.

Example:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

This is merely a normal many-to-one relationship if `customer_id` is not part of the entity ID.

### `@MapsId`

`@MapsId("orderId")` defines the **binding between the relationship and an ID component**. Combined with `@JoinColumn(name = "order_id")`, the provider knows `order_id` is both a join column and part of the composite key.

### `@PrimaryKeyJoinColumn`

`@PrimaryKeyJoinColumn` appears in certain shared-primary-key or inheritance mappings. In a one-to-one shared PK model, specifying a primary-key join alone does not express **how the dependent's ID is derived and synchronized** as clearly as `@MapsId`.

When the goal is using the parent entity's key for a dependent entity under the JPA API, `@MapsId` is generally the more direct, explicit way to express derived identity. `@PrimaryKeyJoinColumn` still has its own contexts and semantics; do not swap annotations casually without reviewing the mapping.

### Is `@IdClass` Related?

JPA also supports `@IdClass` for composite keys. With `@IdClass`, `@Id` fields are usually declared directly on the entity alongside a matching ID class. When identity depends on an association, the derived-identity model also enforces name-and-type mapping rules between the referenced entity's key and the ID class.

`@MapsId` pairs especially cleanly with `@EmbeddedId`, which is the focus of this lesson's examples. Do not assume every composite key must use `@EmbeddedId`; choosing between `@IdClass` and `@EmbeddedId` depends on design goals and specification rules.

## 8. Persistence Flow, Cascading, and Persist Ordering

One of the most common mistakes is assuming `@MapsId` automatically adds the parent entity to the persistence context.

Suppose:

```java
PurchaseOrder order = new PurchaseOrder("PO-2026-0090");
OrderLine line = new OrderLine(order, 1, "SKU-A");

em.persist(line);
```

If `order` is still **transient** and the association lacks an appropriate cascade, the provider may lack a valid primary key for `order_id`; flushing can throw an error concerning an unsaved entity.

### Option 1: Persist the Parent First

```java
em.persist(order);
em.persist(line);
```

This makes the lifecycle explicit: first persist the order, then persist the dependent line.

### Option 2: Configure Cascading Intentionally

Example on the child side:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    optional = false,
    cascade = CascadeType.PERSIST
)
@MapsId("orderId")
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

With `PERSIST` cascade, `em.persist(line)` can propagate to `order`. However, cascading from **multiple lines up to one order** does not always reflect true business lifecycle ownership. Usually, cascades are controlled downward from the aggregate root (the order) to its lines rather than upward from each line to the order.

A common bidirectional design:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Here, `PurchaseOrder` is the aggregate root and manages line creation, addition, and removal. To work properly, `PurchaseOrder` needs a helper that consistently sets `line.order = this` and `line.id.lineNo`; the snippet here illustrates mapping, not a complete aggregate implementation.

**`CascadeType.REMOVE` is not enabled automatically by `@MapsId`.** Deleting a parent while children exist depends on cascade mappings, `orphanRemoval`, foreign key rules, and business design. Database `ON DELETE CASCADE` is separate from JPA cascading and must be configured explicitly in the schema if used.

### Transactions and When Keys Appear

When the parent ID uses `GenerationType.IDENTITY`, the database may have to execute the parent `INSERT` immediately to obtain its ID. When the parent ID uses `SEQUENCE` or `TABLE`, the provider can allocate a number upfront and insert the parent at an appropriate flush point. Therefore:

- Do not write business logic assuming an ID is already non-`null` immediately after `new`.
- Do not assume every SQL statement executes in exact Java line order inside a transaction.
- If you need to verify constraints or obtain synchronized IDs before subsequent logic, operate inside a transaction and issue an intentional `flush()`.
- `flush()` synchronizes SQL within the transaction; it **is not a commit**. The transaction can still roll back.

## 9. Consistency Between Associations and Composite Keys

With `@MapsId`, a primary key component is directly the identifier of an association. That is both a convenience and a business constraint.

### 9.1. Do Not Update the Primary Key After an Entity Is Persistent

Suppose an `OrderLine` is saved with key `(order_id = 42, line_no = 2)`. Reassigning `order` to a different `PurchaseOrder` would force `orderId` in the key to change. JPA does not guarantee portable behavior when mutating the identifier of a persistent entity.

Instead of:

```java
orderLine.changeOrder(otherOrder); // Mutates part of identity.
```

Model moving a line to another order explicitly:

1. Load and validate the current line and target order.
2. Create a new line with the appropriate `OrderLineId` (or use a different identifier model if the business requires flexible reassignment).
3. Delete or mark the old line as replaced per business rules.
4. Execute within a controlled transaction.

### 9.2. Do Not Supply Two Contradictory Value Sources

Avoid passing both `orderId` and `PurchaseOrder` and assigning them unchecked:

```java
public OrderLine(Long orderId, PurchaseOrder order, int lineNo) {
    this.id = new OrderLineId(orderId, lineNo);
    this.order = order; // May hold an order.id differing from orderId.
}
```

A cleaner constructor takes `PurchaseOrder` and `lineNo`, letting `@MapsId` synchronize `orderId`. Never treat `id.orderId` and `order.id` as two independent business attributes.

### 9.3. `equals()` and `hashCode()` for the Key Class

An `@Embeddable` used as a composite ID must compare by value with semantics matching database keys. Avoid:

```java
@Override
public boolean equals(Object other) {
    return this == other; // Defeats the purpose of a composite-key value type.
}
```

Include all key components with matching types and comparison logic. Also avoid mutating fields used in `hashCode()` while the object sits in a `HashSet` or acts as a `HashMap` key: changing the hash after insertion breaks lookups.

For entities with generated IDs, before persisting, the composite key may contain a `null` ID part. Thus, when designing `equals`/`hashCode` on **the entity itself**, account for the `transient → managed` transition to avoid bugs from changing IDs. Keep equality rules of the **ID class** clearly separate from those of the **entity**.

## 10. Querying Entities with Derived Keys

Once mapped accurately, JPA queries these entities via JPQL/Criteria as usual.

### 10.1. Finding with `@EmbeddedId`

```java
OrderLineId id = new OrderLineId(orderId, 2);
OrderLine line = em.find(OrderLine.class, id);
```

This assumes both key components are known. `EntityManager.find` accepts the **composite key object**, not just a `Long orderId` when the entity defines `@EmbeddedId`.

### 10.2. Querying by Key Path

```java
List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.id.orderId = :orderId " +
        "order by l.id.lineNo",
        OrderLine.class)
    .setParameter("orderId", orderId)
    .getResultList();
```

`l.id.orderId` is the **Java property path** inside `OrderLineId`, not the column name `order_id`. The provider uses mapping metadata to emit matching SQL.

### 10.3. Querying Through the Association

```java
List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.order.id = :orderId " +
        "order by l.id.lineNo",
        OrderLine.class)
    .setParameter("orderId", orderId)
    .getResultList();
```

Because `l.order` maps to the relationship defining `orderId`, the provider can optimize the query using the foreign key column. Never assume JPQL emits the exact same SQL or fixed number of JOINs across all providers.

### 10.4. Querying Enrollments by Both Components

```java
EnrollmentId id = new EnrollmentId(studentId, courseId);
Enrollment enrollment = em.find(Enrollment.class, id);
```

Or:

```java
List<Enrollment> enrollments = em.createQuery(
        "select e from Enrollment e " +
        "where e.student.id = :studentId " +
        "order by e.enrolledAt desc",
        Enrollment.class)
    .setParameter("studentId", studentId)
    .getResultList();
```

These queries operate on the `Enrollment` entity, while `EnrollmentId` serves as the identifier object rather than a queryable standalone entity.

## 11. Data Mapping and Database Constraints

Although `@MapsId` teaches the provider about derived identity, **database constraints remain essential**.

| Invariant to Guarantee | Where to Express It |
|---|---|
| Each profile has only one account ID | `account_profiles.id` as PK |
| A profile cannot exist without an account | FK `account_profiles.id → accounts.id` |
| An order cannot have two lines with the same `line_no` | Composite PK `(order_id, line_no)` |
| Order line must point to a valid order | FK `order_lines.order_id → purchase_orders.id` |
| A student enrolls in each course at most once | Composite PK `(student_id, course_id)` |
| Valid business status | Business methods, validation, and appropriate constraints |

Do not rely solely on annotations to assume constraints exist in a pre-existing database schema. When using migrations, explicitly create primary keys, foreign keys, nullability, and indexes. If relying on provider schema generation, verify the generated DDL and deployment behavior for your provider version.

### Can a Foreign Key Inside a Primary Key Be `NULL`?

In the relational model, primary key columns cannot be null. Therefore `order_id` in `order_lines` and `student_id`/`course_id` in `enrollments` cannot be missing when saving valid records. `optional = false` on the association expresses this intent at the ORM layer, while the database should still enforce primary key and foreign key constraints.

### Indexes and Performance

With `PRIMARY KEY(order_id, line_no)`, many databases build an index supporting queries by `order_id` and by the full key pair. However, queries filtering solely by `line_no` or the second association may need an additional index.

For example, on `enrollments`:

```sql
CREATE INDEX idx_enrollments_course_id
    ON enrollments(course_id);
```

When the primary key is `(student_id, course_id)`, a separate index on `course_id` can speed up fetching students enrolled in a given course. Actual effectiveness depends on the DBMS and execution plan.

## 12. Lazy Loading, Batch Fetching, and Performance Issues

`@MapsId` does not automatically solve relationship loading.

For example, `Enrollment` has:

```java
@ManyToOne(fetch = FetchType.LAZY)
@MapsId("studentId")
private Student student;

@ManyToOne(fetch = FetchType.LAZY)
@MapsId("courseId")
private Course course;
```

Querying many enrollments and then calling `getStudent().getName()` or `getCourse().getTitle()` in sequence can trigger many extra queries (the **N+1** problem). When the UI needs student names and course titles, use:

```java
List<Enrollment> items = em.createQuery(
        "select e from Enrollment e " +
        "join fetch e.student " +
        "join fetch e.course " +
        "where e.id.studentId = :studentId",
        Enrollment.class)
    .setParameter("studentId", studentId)
    .getResultList();
```

Or use entity graphs, projections/DTOs, and appropriate pagination.

In particular, with a `@OneToOne` shared primary key, many providers need extra information when navigating the inverse side to determine whether a linked entity exists; certain setups may issue queries even when `LAZY` is declared. This behavior depends on the provider and bytecode enhancement; inspect actual SQL when tuning.

**Do not confuse query optimization with key modeling:** `@MapsId` expresses identity; `JOIN FETCH`, entity graphs, batch sizes, and transaction scope determine how related data is fetched.

## 13. Version Compatibility and Namespaces

`@MapsId` has been part of JPA since generations preceding modern Jakarta Persistence. Package imports vary by generation:

```java
// Legacy JPA 2.x applications:
import javax.persistence.MapsId;

// Jakarta Persistence 3.x applications:
import jakarta.persistence.MapsId;
```

Examples in this lesson use `jakarta.persistence`. To compile and run, pick matching versions of the Jakarta Persistence API, JPA provider, and framework/container. Do not mix `javax.persistence` and `jakarta.persistence` arbitrarily in the same mappings.

### Composite Key Classes and `record`

The `@EmbeddedId` examples use standard `@Embeddable` classes with a no-arg constructor and `Serializable`, fitting traditional JPA coding conventions.

Jakarta Persistence 3.2 expands support for **Java records** as embeddables and primary key classes, so you may see:

```java
@Embeddable
public record OrderLineId(Long orderId, Integer lineNo) {}
```

However, treat records as portable only when both **your specification version and provider** support them. A record is still not an `@Entity`. With derived identity and `@MapsId`, the provider must populate ID values; immutable records can carry different initialization behavior compared to mutable key classes. If your project targets older JPA versions or multiple providers, a standard `@Embeddable` class offers safer compatibility.

### Avoid Provider-Specific Annotations Unless Necessary

Hibernate has proprietary ways to map derived identities and composite keys. They can be useful in Hibernate-only projects, but if portable JPA architecture is the goal, start with `@MapsId` alongside `@EmbeddedId`/`@Id`, `@ManyToOne`/`@OneToOne`, and `@JoinColumn`.

## 14. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Provider reports attribute not found in `@MapsId("...")` | Used SQL column name instead of ID class property name | Change to the exact Java property name in `@EmbeddedId` |
| Duplicate column mapping error | Declared both ID field and join column independently without `@MapsId` or mismatched mapping | Use `@MapsId` to link mappings sharing the column |
| Duplicate primary key in child table | Created two rows with the same key pair or same shared ID | Check identity model and constraints |
| Foreign-key violation | Parent entity does not exist or was not persisted properly | Persist parent first or configure intentional cascades |
| `TransientPropertyValueException` or similar provider error | Association points to an unsaved transient entity | Verify association state and cascades |
| `NullPointerException` when constructing `OrderLineId` | Creating/reading key before provider has IDs | Construct key with app-assigned parts, bind association, mind when IDs are accessed |
| Error changing `order` on saved line | Changing relationship mutates primary key | Model as deleting/recreating line or revise ID model |
| Insert succeeds yet bidirectional relationship looks wrong in RAM | Forgot to sync both sides of association in helper | Maintain `parent.children` and `child.parent` consistently |
| N+1 queries when reading associations | Unsuitable fetch strategy | Use JPQL fetch joins, entity graphs, or DTOs |
| Detached entity fails to update automatically | Outside persistence context or transaction | Reload or merge deliberately inside a transaction |
| Entity not found via `em.find(OrderLine.class, orderId)` | Key is a composite ID rather than `Long` | Construct `new OrderLineId(orderId, lineNo)` |

### 14.1. Mistake: Mapping Composite Key Without Linking `@MapsId`

```java
@EmbeddedId
private OrderLineId id;

@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

If `OrderLineId.orderId` also maps column `order_id`, this creates two mappings writing the same column without informing the provider that one derives identity from the other. Declare:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@MapsId("orderId")
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

### 14.2. Mistake: Applying `@GeneratedValue` to a Derived Key

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@OneToOne
@MapsId
private Account account;
```

In a shared-ID model, the profile must use `Account.id` as its ID. Adding an independent generator to the same `id` field contradicts derived identity. Remove `@GeneratedValue` from the dependent entity.

### 14.3. Mistake: Treating `@MapsId` as a Cascade Declaration

```java
Account account = new Account("thao");
AccountProfile profile = new AccountProfile(account, "en");
em.persist(profile); // Does not cascade automatically if relationship omits cascade.
```

To be explicit, call `em.persist(account)` before persisting the profile. If persisting profile should cascade to account, configure `cascade = CascadeType.PERSIST` and verify whether cascading upward fits your domain model.

### 14.4. Mistake: Allowing Composite Key Components to Be Edited Like Regular Attributes

```java
public void changeLineNo(int newLineNo) {
    this.id = new OrderLineId(id.getOrderId(), newLineNo);
}
```

Once a line is persistent, changing `lineNo` mutates identity. If display reordering is needed, separate a regular `displayOrder` attribute from the key, or redesign the ID as a surrogate key. Never rely on mutating primary keys to model routine business changes.

## 15. Key Design Decisions

### When Does a Shared Primary Key Truly Fit?

It fits when the dependent object:

- Has a lifecycle tightly coupled to a single principal entity.
- Does not need a meaningful independent identifier separate from its principal.
- Has at most one dependent instance per principal.
- Is naturally located by the principal's key.

Examples: extended account profiles, resource-specific settings, or singular metadata for a master record.

If the dependent can move to a different owner, live independently, or exist as multiple records per owner, a shared primary key is too restrictive.

### When Does a Composite Key with Associations Fit?

It fits when an entity's identity is meaningful **within a parent's scope** or **from a combination of linked entities**:

- `OrderLine(orderId, lineNo)`: unique line number within each order.
- `Enrollment(studentId, courseId)`: one student per course.
- `InventoryBalance(warehouseId, productId)`: one inventory balance row per warehouse/product pair.

If key components change often, are referenced by too many other tables, or are wide/unwieldy, consider a **surrogate key** (`Long id`/UUID) and add a `UNIQUE` constraint on the business key pair. Associations then become regular foreign keys without needing `@MapsId`.

### Do Not Mistake a Composite Key for an Forever-Immutable Business Rule

Today a student can enroll at most once per course, yet tomorrow terms, retakes, or course sections may be introduced. If the ID consists strictly of `studentId` and `courseId`, the schema cannot represent the new requirement without altering identity. Validate true cardinality and lifecycle rules before locking in a composite PK.

## 16. Practice Exercises

### Exercise A: Account Settings Sharing the Same ID

Design two tables:

```text
users(id PK, email)
user_settings(user_id PK/FK -> users.id, theme)
```

Requirements:

1. Create a `User` entity with a database-generated `@Id`.
2. Create `UserSettings` with `@Id Long userId` and `@OneToOne @MapsId @JoinColumn(name="user_id")`.
3. Write a transaction saving both user and settings.
4. Load settings via `em.find(UserSettings.class, user.getId())`.
5. Observe that one user cannot have two settings rows thanks to the shared primary key.

### Exercise B: Goods Receipt Lines

Schema:

```text
goods_receipts(id PK)
receipt_lines(receipt_id PK/FK, line_no PK, quantity)
```

Requirements:

1. Create `ReceiptLineId(receiptId, lineNo)` with `@Embeddable`, `Serializable`, and `equals/hashCode`.
2. Create `ReceiptLine` using `@EmbeddedId`.
3. Use `@ManyToOne @MapsId("receiptId")` pointing to `GoodsReceipt`.
4. Write a transaction creating a receipt with three lines and verify non-colliding key pairs.
5. Attempt to create two lines with the same `(receiptId, lineNo)` and observe DB uniqueness enforcement.

### Exercise C: Role Assignment Records

Schema:

```text
users(id PK)
roles(id PK)
user_roles(user_id PK/FK, role_id PK/FK, granted_at)
```

Requirements:

1. Create `UserRoleId(userId, roleId)`.
2. Create entity `UserRole` with two `@ManyToOne` fields, each carrying `@MapsId` pointing to the matching ID attribute.
3. Query roles by `user.id` using JPQL.
4. Consider whether expiration timestamps or multiple re-grants are needed, and decide if the current composite key suffices for the business.

## 17. Self-Check Questions

**1. Is `@MapsId` placed on `@EmbeddedId` or on the association?**

It is placed on the **association field/getter** (`@ManyToOne` or `@OneToOne`) to declare that the relationship supplies all or part of the dependent entity's identity.

**2. Does `@MapsId("orderId")` point to the `order_id` column?**

Not directly. `"orderId"` is the Java property name inside `OrderLineId`. `@JoinColumn(name = "order_id")` specifies the SQL column name for the association.

**3. Why does `AccountProfile` not need `@GeneratedValue`?**

Because `AccountProfile.id` is derived from `Account.id` via `@MapsId`. Generating a separate ID sequence could cause the two keys to diverge, breaking the shared primary key model.

**4. Does `@MapsId` automatically save a transient account?**

No. Saving the parent requires calling `persist` appropriately or configuring cascades. `@MapsId` only describes identity linkage.

**5. Why does `OrderLine` use `@EmbeddedId` while `PurchaseOrder` only has `@Id`?**

Because an order line's identity is the pair `(orderId, lineNo)`, whereas a purchase order has a single `id` key. Two entities do not have to share the same key representation style.

**6. Can you use two `@MapsId` annotations in one entity?**

Yes, such as `Enrollment` using `studentId` and `courseId`, each component derived from a separate association.

**7. Does a composite key with an association need a database foreign key constraint?**

Yes. `@MapsId` defines the ORM mapping, whereas a database FK protects data from dangling references, including writes originating outside JPA.

**8. Should you reassign `OrderLine.order` after persisting to move a line to another order?**

No, because doing so mutates a primary key component. Business logic typically creates/removes lines or adopts a different key design.

**9. When using `@EmbeddedId`, is calling `em.find(OrderLine.class, 42L)` valid?**

No. You must pass an `OrderLineId` containing all corresponding key components.

**10. Does `@MapsId` automatically prevent N+1 queries?**

No. It describes the source of identity; lazy/eager fetching, JPQL, entity graphs, and provider SQL generation control what queries run.

## 18. Summary

`@MapsId` solves **derived identity** in JPA: a dependent entity's primary key is derived wholly or partially from an association with another entity. With a **shared primary key**, `@Id` combines with `@OneToOne @MapsId` so two entities share the exact same key value. With a **composite key having linked components**, `@EmbeddedId` combines with `@ManyToOne @MapsId("keyPropertyName")` to link a component of the composite key to the parent entity's key; a single entity can have multiple associations contributing to its composite ID.

Sound design ensures consistency across both layers: in **Java/JPA**, key mappings, property names, and associations align; in the **database**, composite primary keys and foreign keys enforce data integrity. `@MapsId` does not automatically enable cascading, permit mutating identity after saving, or replace transaction and fetch-strategy design.

When an entity's key genuinely depends on another entity, `@MapsId` lets your code express domain rules accurately, eliminates manual ID copying, and yields a cleaner ORM model for shared and composite keys.
