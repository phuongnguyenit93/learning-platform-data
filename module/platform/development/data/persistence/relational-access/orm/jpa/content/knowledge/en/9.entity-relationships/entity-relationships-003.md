# The Owning Side and the Role of `mappedBy` in JPA

In the Java Persistence API (JPA), two entities can be linked via `@ManyToOne`, `@OneToMany`, `@OneToOne`, or `@ManyToMany`. A critical question when mapping a **bidirectional relationship** is: **Which side is responsible for maintaining the link in the database?**

JPA calls that side the **owning side** of the relationship. The other side is the **inverse/non-owning side**; the inverse side typically declares the `mappedBy` attribute to tell JPA that the link is actually managed by a property on the opposite entity.

Properly understanding the owning side and `mappedBy` helps avoid errors: generating unwanted extra tables/columns, foreign keys not being updated, relationships being valid only in memory while wrong in the database, or persisting an entity without JPA knowing how to link it to the other entity.

This lesson belongs to the **Entity Relationships** topic, focusing on association ownership principles, the three common types of bidirectional relationships, synchronizing both sides, and distinguishing ownership from cascade, orphan removal, fetch, and transactions.

## 1. One Relationship, Two Views

Suppose a sales system has orders and order lines:

- A `PurchaseOrder` has many `OrderLine`s.
- Each order line belongs to exactly one order.
- The database stores tables `purchase_order` and `order_line`.
- Table `order_line` has a foreign key `order_id` pointing to `purchase_order.id`.

Relationship diagram:

```text
                purchase_order
             +------------------+
             | id (PK)          |
             | order_code       |
             +------------------+
                    ^
                    |
                    | order_line.order_id
                    | (FK -> purchase_order.id)
                    |
             +------------------+
             | order_line       |
             +------------------+
             | id (PK)          |
             | order_id (FK)    |
             | sku              |
             | quantity         |
             +------------------+

  Java:
  PurchaseOrder -----------------> List<OrderLine>
       <-------------------------- OrderLine.order
               two directions
```

In Java, a `PurchaseOrder` object can navigate to its list of `OrderLine`s; simultaneously, each `OrderLine` can navigate back to `PurchaseOrder`. That is a **bidirectional relationship**.

However, at the SQL layer only **one foreign key relationship** is needed: `order_line.order_id`. If JPA interprets the two Java directions as two independent relationships, the mapping might generate an extra join table or fail to update the FK properly. `mappedBy` informs JPA that **the two Java references are two faces of the same link**.

## 2. Two Foundational Concepts: Owning Side and Inverse Side

### 2.1. What Is the Owning Side?

The **owning side** is the side JPA uses as the primary mapping source to **persist changes to the link** in the database.

In the bidirectional `PurchaseOrder`–`OrderLine` relationship:

```java
// On OrderLine: owning side.
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

`OrderLine.order` is the owning side because this property directly maps the `order_id` foreign key.

If a managed `OrderLine` is moved from order A to order B by updating the `order` property, JPA has the basis to update the `order_id` column during transaction synchronization.

**The owning side is not necessarily the "parent" entity in the domain.** An order may own its order lines in the domain or aggregate sense, yet with a bidirectional `@OneToMany`/`@ManyToOne` mapping, the JPA owning side of the link is `OrderLine.order` on the many side.

Distinguish carefully:

| "Ownership" by context | Meaning |
|---|---|
| **JPA relationship ownership** | Which side defines the link for writing the FK/join table |
| **Domain/aggregate ownership** | Which object is responsible for enforcing business invariants |
| **Child lifecycle ownership** | Whether cascade, orphan removal, or dependent deletion rules apply |
| **Data/security ownership** | Who has permission to read or update data in the system |

An entity can be the domain owner yet still sit on the inverse side of the JPA mapping.

### 2.2. What Is the Inverse Side?

The **inverse side** provides the ability to traverse a bidirectional relationship in the reverse direction. It **does not define a second SQL link**.

Example:

```java
// On PurchaseOrder: inverse side.
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

The clause `mappedBy = "order"` means: "The list `PurchaseOrder.lines` reflects the same relationship that property **`OrderLine.order`** owns".

Thanks to this, JPA knows:

- The foreign key column resides in the `OrderLine.order` mapping.
- No separate relationship is needed just because `PurchaseOrder` has a `lines` collection.
- `PurchaseOrder.lines` is the inverse side of the link.
- When writing the FK, the owning side determines the persisted relationship.

**Inverse does not mean read-only.** You can still modify the collection in Java, iterate over it, apply cascade on the inverse side, and query through the association. The key point is that **changing the inverse side alone is not sufficient to specify changing the foreign key**.

### 2.3. `mappedBy` Is a Java Name, Not a SQL Name

This is a rule you must remember:

```java
@Entity
public class OrderLine {
    @ManyToOne
    @JoinColumn(name = "order_id") // SQL COLUMN name.
    private PurchaseOrder order;  // Java PROPERTY name.
}
```

When declaring the opposite side:

```java
@OneToMany(mappedBy = "order") // CORRECT: Java property name.
private List<OrderLine> lines;
```

The following forms are semantically wrong:

```java
@OneToMany(mappedBy = "order_id")       // WRONG: SQL column name.
private List<OrderLine> lines;

@OneToMany(mappedBy = "purchase_order") // WRONG: SQL table name.
private List<OrderLine> lines;

@OneToMany(mappedBy = "OrderLine")      // WRONG: class name.
private List<OrderLine> lines;
```

`mappedBy` references **the relationship property on the opposite side**, not the table, column name, primary key name, or class name. That name must match spelling and case exactly. If the owning side renames the `order` field to `purchaseOrder`, the corresponding `mappedBy` declaration must change to `"purchaseOrder"`.

## 3. Complete Example: Bidirectional `@OneToMany` and `@ManyToOne`

This relationship type is best suited to illustrate ownership clearly.

### 3.1. Parent Entity: `PurchaseOrder`

```java
package com.example.persistence;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // Constructor for JPA.
    }

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Invalid order code");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");

        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException(
                "Order line already belongs to another order"
            );
        }

        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachTo(this); // Update the owning side.
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.attachTo(null); // Clear owning-side reference.
        }
    }
}
```

Analysis:

- `@OneToMany` describes **one** order to **many** order lines.
- `mappedBy = "order"` makes the `lines` collection the **inverse** side.
- `CascadeType.ALL` lets multiple lifecycle operations propagate from `PurchaseOrder` to order lines; it does not make `PurchaseOrder` the owning side of the FK.
- `orphanRemoval = true` indicates that when an order line is removed from the lifecycle-owning relationship, JPA can delete the child entity from the database under orphan removal rules; it also does not change FK ownership.
- `addLine` and `removeLine` update **both the collection and the `order` field** to keep the object graph consistent.

`Collections.unmodifiableList` prevents external calling code from directly adding/removing elements and bypassing relationship synchronization methods. That is one way to preserve invariants in this model; JPA can still manipulate the persistent field using field access.

### 3.2. Child Entity: `OrderLine`

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    void attachTo(PurchaseOrder order) {
        this.order = order; // Package-local helper method.
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

**The owning side is `OrderLine.order`**, because:

1. `@ManyToOne` is paired with `@JoinColumn(name = "order_id")`.
2. The `order_id` column sits in the `order_line` table and points to `purchase_order.id`.
3. When the relationship changes, JPA looks at the state of the `order` property on the child entity.

In this example, `optional = false` and `nullable = false` express that an order line must have an order. When creating a new line, `order.addLine(line)` must be called before persisting. When removing a line from an order, `orphanRemoval = true` aligns with the rule "an order line cannot live independently"; if instead of deleting you want to transfer a line to another order, design a dedicated method and review orphan removal behavior before modifying.

### 3.3. Creating and Saving an Order

```java
PurchaseOrder order = new PurchaseOrder("PO-2026-001");

OrderLine first = new OrderLine("BOOK-01", 2);
OrderLine second = new OrderLine("PEN-02", 5);

order.addLine(first);
order.addLine(second);

// Assuming we are inside a transaction and em is a valid EntityManager.
entityManager.persist(order);

// CascadeType.ALL includes PERSIST, so the new OrderLines are also
// persisted; the order property on the owning side already points to
// the corresponding PurchaseOrder.
```

With the conceptual schema:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(id)
);
```

The DDL above omits auto-generated ID syntax because each DB supports `IDENTITY` differently.

After commit, the data might look like this:

**Table `purchase_order`**

| id | order_code |
|---:|---|
| 10 | PO-2026-001 |

**Table `order_line`**

| id | order_id | sku | quantity |
|---:|---:|---|---:|
| 101 | 10 | BOOK-01 | 2 |
| 102 | 10 | PEN-02 | 5 |

Even though Java has both `order.lines` and `line.order`, the database only needs the `order_line.order_id` foreign key. `mappedBy` tells JPA this is **one relationship represented in two directions in Java**.

### 3.4. What Happens If Only the Inverse Side Is Modified?

Unsynchronized example:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 10L);

OrderLine line = new OrderLine("NOTE-03", 1);

// Suppose the entity had a method exposing direct list modification:
order.getInternalLines().add(line);

// Forgot to set line.order = order!
```

At the Java level, `order`'s collection may contain `line`. However, **the owning side `line.order` is still `null`**. JPA lacks accurate owning-side information to write `order_id`.

Depending on cascades, nullable constraints, and entity state, the outcome may be:

- The order line is persisted without a link, resulting in a `NOT NULL`/FK constraint error.
- The link is not updated as the developer intended.
- The running object graph is inconsistent with database data.

Do not rely on provider-specific side effects to automatically "patch up" both sides. The clear approach is calling **`order.addLine(line)`**, where code actively updates both `order.lines` and `line.order`.

### 3.5. Is Modifying Only the Owning Side Enough to Write to the Database?

Suppose there are two managed entities:

```java
OrderLine line = entityManager.find(OrderLine.class, 101L);
PurchaseOrder newOrder =
    entityManager.find(PurchaseOrder.class, 11L);

line.attachTo(newOrder); // Modify the owning side.
```

The owning side changed, so JPA has grounds to update `order_id` to 11 at the appropriate flush/commit time. **However, the two collections in memory** may still fail to reflect the change:

- `oldOrder.lines` may still contain `line`.
- `newOrder.lines` may not yet contain `line`.

That is an **object graph consistency** bug. Therefore, always synchronize both sides when the application uses a bidirectional relationship. This example also uses orphan removal in the model introduced; "moving" a child between two aggregates with orphan removal requires a dedicated rule, not just reassigning a field.

## 4. Why Is `@ManyToOne` Usually the Owning Side?

In a one-to-many relational model:

```text
parent (1) ----------------------------- child (N)
   id                                      parent_id (FK)
```

The foreign key lies on the **many** table. Consequently, in a **bidirectional** `@OneToMany`/`@ManyToOne` mapping:

- `@ManyToOne` is always the owning side of the relationship under JPA rules.
- `@OneToMany(mappedBy = "...")` is the corresponding inverse side.
- `mappedBy` must point to the `@ManyToOne` property on the child entity.
- `@JoinColumn` specifying the FK column typically goes alongside `@ManyToOne`.

Correct example:

```java
// Child.java
@ManyToOne
@JoinColumn(name = "parent_id")
private Parent parent;

// Parent.java
@OneToMany(mappedBy = "parent")
private List<Child> children;
```

Semantically wrong example:

```java
// Parent.java
@OneToMany(mappedBy = "parent_id")
private List<Child> children;
```

`parent_id` is a SQL column name, whereas `mappedBy` requires the Java association name `parent`.

**Do not put `mappedBy` on `@ManyToOne`**. In JPA, the `@ManyToOne` annotation has no `mappedBy` element. This distinguishes it from `@OneToMany`, `@OneToOne`, and `@ManyToMany`.

## 5. Ownership Rules by Relationship Type

| Relationship | Owning side in bidirectional mapping | Inverse side using `mappedBy` | Common DB structure |
|---|---|---|---|
| **`@ManyToOne` ↔ `@OneToMany`** | `@ManyToOne` | `@OneToMany(mappedBy = "...")` | FK on the many-side table |
| **`@OneToOne` ↔ `@OneToOne`** | Side declaring the corresponding FK/join mapping | `@OneToOne(mappedBy = "...")` on the other side | FK with unique constraint or shared PK |
| **`@ManyToMany` ↔ `@ManyToMany`** | Side managing the join table, usually declaring `@JoinTable` | `@ManyToMany(mappedBy = "...")` | Join table with two FKs |
| **Unidirectional relationship** | The sole side having the relationship property | No inverse side; `mappedBy` is not used | FK or join table depending on mapping type |

There is no rule saying "whichever object is declared first owns it" or "the parent entity always owns it". The owning side is determined by the type and configuration of the **association mapping**.

## 6. `@OneToOne`: One Side Manages the Foreign Key

### 6.1. Account and Account Settings Example

Suppose each account has at most one settings record. The `account_settings` table contains foreign key `account_id` referencing `account.id`.

```text
account                         account_settings
+-----------------+             +--------------------------+
| id (PK)         |<------------| account_id (FK, UNIQUE)  |
| username        |             | id (PK)                  |
+-----------------+             | theme                    |
                                +--------------------------+
```

`Account` entity on the inverse side:

```java
@Entity
@Table(name = "account")
public class Account {

    @Id
    @GeneratedValue
    private Long id;

    private String username;

    @OneToOne(mappedBy = "account", cascade = CascadeType.ALL)
    private AccountSettings settings;

    protected Account() {
    }

    public void setSettings(AccountSettings settings) {
        if (this.settings == settings) {
            return;
        }

        AccountSettings old = this.settings;
        this.settings = settings;

        if (old != null) {
            old.attachTo(null);
        }
        if (settings != null) {
            settings.attachTo(this);
        }
    }
}
```

`AccountSettings` entity on the owning side:

```java
@Entity
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    @GeneratedValue
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "account_id", unique = true)
    private Account account;

    @Column(nullable = false)
    private String theme;

    protected AccountSettings() {
    }

    public Account getAccount() {
        return account;
    }

    void attachTo(Account account) {
        this.account = account;
    }
}
```

Meaning:

- `AccountSettings.account` holds FK `account_id`, so it is the **owning side**.
- `Account.settings` has `mappedBy = "account"`, so it is the **inverse side**.
- `unique = true` expresses that one account cannot be linked to multiple settings rows, matching one-to-one intent; ensure the DB schema has the actual constraint.
- `cascade = ALL` on the inverse side can still cascade persist/merge/remove per configuration. It **does not change ownership of `account_id`**.

The `setSettings` method only illustrates synchronizing the link. In systems with orphan removal or complex settings replacement requirements, design how old settings are handled (deleted, detached, transferred) to satisfy FK constraints and lifecycle rules.

### 6.2. Can You Flip the Owner in `@OneToOne`?

You can choose the owning side in a one-to-one model when the schema and constraints permit. If you want the `account` table to hold FK `settings_id`, the `Account` side can be the owning side via `@JoinColumn(name = "settings_id")`, while `AccountSettings` uses `mappedBy` pointing to the property in `Account`.

**Changing ownership in code does not automatically move existing FK columns.** If the application already has data, an appropriate schema migration is needed.

### 6.3. Shared Primary Key and `@MapsId`

A variant of one-to-one uses the same ID for both tables, e.g., `AccountSettings.id` is also an FK to `Account.id`:

```java
@Entity
public class AccountSettings {

    @Id
    private Long id;

    @OneToOne(optional = false)
    @MapsId
    @JoinColumn(name = "id")
    private Account account;

    protected AccountSettings() {
    }
}
```

`@MapsId` indicates the settings identifier is derived from the association with account. This is a **derived identity** mapping, not a new meaning for `mappedBy`. On the `Account` side, you can still declare `@OneToOne(mappedBy = "account")` if bidirectional navigation is desired.

## 7. `@ManyToMany`: The Owning Side Manages the Join Table

### 7.1. Many-to-Many Relationship Structure

Suppose a student enrolls in many courses and a course has many students:

```text
student                 student_course                 course
+----------+       +----------------------+       +----------+
| id (PK)  |<------| student_id (FK)      |       | id (PK)  |
| name     |       | course_id (FK)       |------>| title    |
+----------+       +----------------------+       +----------+
```

Here there is no direct FK in `student` or `course`; the link resides in the **join table** `student_course`.

### 7.2. Choosing the Owning Side

The `Student` entity acts as owner:

```java
@Entity
public class Student {

    @Id
    private Long id;

    private String name;

    @ManyToMany
    @JoinTable(
        name = "student_course",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {
    }

    public void enroll(Course course) {
        if (courses.add(course)) {
            course.registerStudent(this);
        }
    }

    public void withdraw(Course course) {
        if (courses.remove(course)) {
            course.unregisterStudent(this);
        }
    }
}
```

The `Course` entity acts as inverse side:

```java
@Entity
public class Course {

    @Id
    private Long id;

    private String title;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();

    protected Course() {
    }

    void registerStudent(Student student) {
        students.add(student);
    }

    void unregisterStudent(Student student) {
        students.remove(student);
    }
}
```

In this example:

- `Student.courses` is the **owning side**, defining `@JoinTable` and the FK columns.
- `Course.students` is the **inverse side**, with `mappedBy = "courses"` pointing to `Student`'s Java property name.
- When `student.enroll(course)` adds an element on the owning side, JPA can insert a row into `student_course` upon synchronization.
- When `student.withdraw(course)` removes an element on the owning side, JPA can delete the corresponding link in the join table.
- Changing only `course.students` is not the standard way to update the join table.

**Note on `Set` and equality:** When using entities in a `HashSet`, establish an `equals`/`hashCode` policy compatible with ID lifecycles, proxies, and mutable state. The example above focuses on ownership, while `Student`/`Course` equality design must be finalized for production use. Do not arbitrarily build `hashCode` from bidirectional collections, as that can cause infinite loops and hash changes when links change.

### 7.3. Can `Course` Be Chosen as the Owning Side?

Yes. When designing from scratch, you can place `@JoinTable` on `Course.students` and `mappedBy = "students"` on `Student.courses`, as long as the entire mapping consistently uses one owner.

Choose the owning side based on how the application typically creates/deletes links and where helper methods sit most clearly. However, if a schema/migration already exists, ensure the join table name, two FKs, and existing constraints do not change unexpectedly.

### 7.4. Many-to-Many with Additional Data

If the enrollment table also has `enrolled_at`, `grade`, or `status`:

```text
enrollment
+-------------+-------------+-------------+--------+
| student_id  | course_id   | enrolled_at | grade  |
+-------------+-------------+-------------+--------+
```

Then you should generally model `Enrollment` as an **intermediate entity** with two `@ManyToOne` associations:

```java
@Entity
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @ManyToOne(fetch = FetchType.LAZY)
    @MapsId("studentId")
    @JoinColumn(name = "student_id")
    private Student student;

    @ManyToOne(fetch = FetchType.LAZY)
    @MapsId("courseId")
    @JoinColumn(name = "course_id")
    private Course course;

    private java.time.Instant enrolledAt;

    private String grade;

    protected Enrollment() {
    }
}
```

Assume `EnrollmentId` is an `@Embeddable` with two properties `studentId`, `courseId` and appropriate `equals/hashCode`. This is an abbreviated pattern; constructors and domain rules must be added.

`Enrollment` clarifies that an enrollment record has its own attributes and lifecycle rather than just being an edge connecting two entities. The relationship from `Student` or `Course` to `Enrollment` can then be `@OneToMany(mappedBy = "student")` / `@OneToMany(mappedBy = "course")`. The owning side of each link is the respective `@ManyToOne` inside `Enrollment`.

## 8. Unidirectional Relationships: No `mappedBy`

`mappedBy` is only meaningful when **two Java directions represent the same link**. If an entity only holds a one-way reference, `mappedBy` is usually not declared.

### 8.1. Unidirectional `@ManyToOne`

```java
@Entity
public class SupportTicket {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "assignee_id")
    private Employee assignee;

    protected SupportTicket() {
    }
}
```

If `Employee` has no `tickets` collection, this is still a one-to-many relationship at the data level: many tickets can share one assignee. Mapping only permits traversing from ticket to employee. There is no inverse property, so **no `mappedBy` is needed**.

### 8.2. Unidirectional `@OneToOne`

```java
@Entity
public class UserAccount {

    @Id
    private Long id;

    @OneToOne
    @JoinColumn(name = "avatar_id", unique = true)
    private Avatar avatar;

    protected UserAccount() {
    }
}
```

`UserAccount.avatar` is the sole mapped side; `Avatar` needs no property pointing back to `UserAccount`.

### 8.3. Unidirectional `@OneToMany` Can Use a Join Table

```java
@Entity
public class Playlist {

    @Id
    private Long id;

    @OneToMany
    private List<PlaylistEntry> entries = new ArrayList<>();

    protected Playlist() {
    }
}
```

With a **unidirectional** `@OneToMany` and no extra configuration, JPA typically maps it via a default **join table**. This may surprise developers who assume there is always a `playlist_id` FK in the `playlist_entry` table.

You can configure `@JoinColumn` for suitable unidirectional mappings:

```java
@OneToMany
@JoinColumn(name = "playlist_id")
private List<PlaylistEntry> entries;
```

In this unidirectional approach, the collection side defines the link; there is no `mappedBy`. SQL generation, FK update timing, and how the provider synchronizes collections may differ from the bidirectional `@ManyToOne`-owned model. If a child entity has a clear parent concept, a bidirectional mapping with a `@ManyToOne` owner usually expresses the foreign key relationship more cleanly.

### 8.4. Unidirectional Does Not Mean Only Queryable in One Direction in SQL

Even though Java lacks `employee.getTickets()`, the application can still query tickets by assignee via JPQL/Criteria or SQL. Object navigation and SQL join capability are two different concepts.

## 9. `mappedBy` and `@JoinColumn` Are Different

| Annotation/attribute | Where it is written | Meaning |
|---|---|---|
| `@JoinColumn(name = "order_id")` | Owning side of an FK-based relationship | Specifies the FK column and related constraints |
| `@JoinTable(...)` | Owning side of a join-table relationship | Specifies the join table and FK columns |
| `mappedBy = "order"` | Inverse side of a bidirectional relationship | Points to **the Java property name** on the owning side |
| `@Column(name = "sku")` | Basic attribute | Maps a regular data column, does not define an association |
| `@ForeignKey` | Configured inside an appropriate join annotation | Directs FK constraint generation during schema generation |
| `@MapsId` | Association participating in derived identity | Links primary key to another entity's identifier |

In a simple bidirectional relationship, do not declare the same link like this:

```java
// Not a standard bidirectional relationship configuration:
@OneToMany(mappedBy = "order")
@JoinColumn(name = "order_id")
private List<OrderLine> lines;
```

On the inverse side, `mappedBy` already indicates which side defines the FK. Also specifying `@JoinColumn` as if the inverse side owned the FK makes the configuration contradictory. Place `@JoinColumn(name = "order_id")` on `OrderLine.order`.

Similarly, the inverse side `@ManyToMany(mappedBy = "courses")` should not independently define a join table with `@JoinTable` for the same relationship.

## 10. How to Synchronize Both Sides in Business Code

### 10.1. One SQL Link, Two Java References

In the database:

```text
order_line.order_id = 10
```

In a bidirectional object graph:

```java
line.getOrder() == order
order.getLines().contains(line)
```

Both expressions need to agree if the application wants to operate on a consistent object graph. JPA does not guarantee automatically fixing every in-memory collection and reference the moment you change only one side.

For relationships with business constraints, organize relationship mutation methods in **one place with clear responsibility**, such as `order.addLine(line)`.

### 10.2. What Should a Helper Method Do?

A good helper typically:

1. Checks data and invariants.
2. Avoids duplicate additions or falling into mutual setter loops.
3. Updates the reference on the **owning side**.
4. Updates the collection/reference on the **inverse side**.
5. Cleans up the old relationship if transferring ownership.
6. Respects child deletion rules, without arbitrarily nullifying mandatory FKs.

Simple example for a relationship without orphan removal:

```java
public class Team {

    @OneToMany(mappedBy = "team")
    private Set<Member> members = new HashSet<>();

    public void addMember(Member member) {
        if (member.getTeam() == this) {
            members.add(member);
            return;
        }

        Team oldTeam = member.getTeam();
        if (oldTeam != null) {
            oldTeam.members.remove(member);
        }

        member.setTeamInternal(this); // Owning side: Member.team.
        members.add(member);
    }

    public void removeMember(Member member) {
        if (members.remove(member) && member.getTeam() == this) {
            member.setTeamInternal(null);
        }
    }
}
```

`Member` is assumed to have `@ManyToOne Team team`, a getter `getTeam()`, and an internal method `setTeamInternal(Team)`. This is illustrative logic, not a full entity class.

If `Member.team` has `optional = false`/FK NOT NULL, a member cannot be left teamless after commit. In that case, a "remove" operation must correspond to **deleting the member, transferring to a new team, or another appropriate rule**.

### 10.3. Avoid Infinite Mutual Setter Calls

Dangerous pattern:

```java
// Parent
public void addChild(Child child) {
    children.add(child);
    child.setParent(this);
}

// Child
public void setParent(Parent parent) {
    this.parent = parent;
    parent.addChild(this); // Infinite callback if unguarded.
}
```

This can cause non-terminating recursion. Choose one public method as the coordinator and an internal setter that only assigns the field, or use explicit termination guards and old-link checks.

### 10.4. Do Not Derive Relationships from `equals/hashCode`

`Set` collections or `contains/remove` methods can depend on `equals/hashCode`. For entities with DB-generated IDs, identity may be `null` before persist. If `hashCode` changes after an ID is assigned, a `HashSet` may fail to find an already-added element.

Additionally, including bidirectional links in `toString`/`equals`/`hashCode` easily causes infinite loops:

```text
Order.toString()
  -> Order.lines
      -> OrderLine.order
          -> Order.lines
              -> ...
```

Choose an entity equality strategy suited to identity and managed state, and avoid evaluating the entire graph in these methods.

## 11. Ownership Is Not Cascade and Orphan Removal

### 11.1. Cascade Is Lifecycle Operation Propagation

Example:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

Even though this is the **inverse side**, the cascade configuration still applies as defined: persisting `PurchaseOrder` can cascade persist to the `OrderLine`s in the collection.

Yet JPA still looks at `OrderLine.order` on the **owning side** to know which order the FK should point to.

Separate clearly:

- **Owner** answers "Which member manages the link?"
- **Cascade** answers "Which persistence operations propagate to related entities?"
- **Orphan removal** answers "Is the child entity deleted when removed from the lifecycle-owning relationship?"

An inverse property can declare cascade, and an owning property might declare no cascade. Never infer ownership from cascade.

### 11.2. Orphan Removal Does Not Automatically Appear Because of `mappedBy`

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

Here there is **no** orphan removal by default. Removing an order line from the inverse-side list alone does not mean JPA will delete the child row.

If configured as:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

When an order line is removed from the relationship in accordance with entity and persistence context rules, orphan removal can delete the order line from the database. This feature fits when the child belongs to the parent's lifecycle and is not reused independently. It is not the default choice for every relationship.

**Do not move a child treated as an orphan to another parent and assume orphan removal will resolve it cleanly.** The specification has limits and timing nuances for orphan handling; for owner-transfer business flows, choose a suitable mapping/lifecycle model.

### 11.3. `CascadeType.REMOVE` with `@ManyToMany`

Two students can take the same course. Removing a student from a course **should not delete the `Course` entity** because other students may still be enrolled.

Therefore, do not arbitrarily put `CascadeType.REMOVE` or `CascadeType.ALL` on `@ManyToMany` between independent entities. Usually only the join table row needs to be deleted when unlinking.

`orphanRemoval` belongs to JPA-supported relationship types like `@OneToOne` and `@OneToMany`; it is **not an attribute of `@ManyToMany`**.

## 12. Ownership Does Not Determine Fetch and Transactions

### 12.1. Fetching Is a Different Concern

```java
@ManyToOne(fetch = FetchType.LAZY)
private PurchaseOrder order;
```

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

Both annotations configure data retrieval strategies; they **do not** alter the owning/inverse sides.

In JPA, default fetch for `@ManyToOne` and `@OneToOne` is `EAGER`, while `@OneToMany` and `@ManyToMany` default to `LAZY`. However, actual lazy behavior—especially on the inverse side of one-to-one—can depend on the provider, proxies, and bytecode enhancement.

A lazy initialization error when accessing a collection outside the persistence context does not mean `mappedBy` is wrong. That is a lifecycle/fetch issue. Conversely, a fully loaded collection can still be wrong in memory if the application fails to synchronize both sides.

### 12.2. Dirty Checking and SQL Timing

Suppose `OrderLine` is managed:

```java
OrderLine line = entityManager.find(OrderLine.class, 101L);
PurchaseOrder other =
    entityManager.find(PurchaseOrder.class, 11L);

// Transferring an order requires a helper honoring invariants:
line.attachTo(other);
```

If the `order` association is mapped as owner and the data is valid, JPA can detect the change and synchronize SQL resembling:

```sql
UPDATE order_line
SET order_id = 11
WHERE id = 101;
```

Exact SQL may differ due to provider, optimistic locking, batching, cascade, or schema. When a managed entity changes, `flush` can send SQL within the transaction; **commit** confirms the transaction. Rollback can undo database changes.

Merely seeing a modified list in Java does not prove SQL was emitted or committed.

### 12.3. Detached Entities and `merge`

If an entity is detached, relationship changes inside the detached object are not automatically synchronized. `merge` can copy state onto a managed instance, with behavior depending on mapping, cascade, and graph state.

Do not call `merge` and ignore the return value, because the returned instance is the managed one. Synchronizing both sides on a detached graph still matters, yet it is insufficient if code modifies an object not participating in a persistence context.

### 12.4. Bulk JPQL/SQL Can Make the Graph Stale

If a bulk update runs:

```java
entityManager.createQuery(
    "update OrderLine l set l.order = :order where l.id = :id"
)
.setParameter("order", other)
.setParameter("id", 101L)
.executeUpdate();
```

Bulk updates via JPQL do not automatically synchronize all state already loaded in the persistence context the way mutating managed instances does. Existing `OrderLine`s/collections may become stale. Determine a strategy for `refresh`, `clear`, or creating a new persistence context as appropriate; do not mistake this for a `mappedBy` bug.

## 13. Mapping with Field Access vs. Property Access

`mappedBy` points to **the persistent property name mapped by JPA** on the owning side.

With field access:

```java
@Entity
public class Comment {
    @Id
    private Long id;

    @ManyToOne
    @JoinColumn(name = "post_id")
    private BlogPost blogPost; // Attribute name = "blogPost".
}
```

```java
@OneToMany(mappedBy = "blogPost")
private List<Comment> comments;
```

With property access, mappings are placed on getters:

```java
@Entity
@Access(AccessType.PROPERTY)
public class Comment {
    private Long id;
    private BlogPost blogPost;

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @ManyToOne
    @JoinColumn(name = "post_id")
    public BlogPost getBlogPost() {
        return blogPost;
    }

    public void setBlogPost(BlogPost blogPost) {
        this.blogPost = blogPost;
    }
}
```

The inverse side still uses `mappedBy = "blogPost"`. The JavaBeans property name derives from `getBlogPost()`, not the column name `post_id`.

**Avoid mixing annotations** between fields and getters without declaring `@Access` properly. If JPA cannot recognize the owning attribute, an error such as "mappedBy references an unknown target entity property" or a similar mapping error may occur when initializing the persistence unit.

## 14. Typical Mapping Errors

### 14.1. Using a SQL Column Name in `mappedBy`

```java
@OneToMany(mappedBy = "customer_id")
private List<Invoice> invoices;
```

If entity `Invoice` has field `customer` and `@JoinColumn(name = "customer_id")`, fix it to:

```java
@OneToMany(mappedBy = "customer")
private List<Invoice> invoices;
```

### 14.2. Both Sides Thinking They Are Owner

Example:

```java
// Department
@OneToMany
@JoinColumn(name = "department_id")
private List<Employee> employees;

// Employee
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

If both sides are declared as independent owning mappings sharing the `department_id` column, the provider may generate unexpected SQL, hit column configuration conflicts, or treat the two relationships as out of sync.

In the traditional bidirectional model:

```java
// Department: inverse
@OneToMany(mappedBy = "department")
private List<Employee> employees;

// Employee: owner
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

### 14.3. Thinking `mappedBy` Takes the Parent Entity Name

```java
@OneToMany(mappedBy = "Department")
private List<Employee> employees;
```

`Department` is the class/entity type, not `Employee`'s field name `department`. You must use the exact attribute name.

### 14.4. Only Adding to the Inverse Collection

```java
department.getEmployees().add(employee);
```

If `employee.department` is not assigned, the relationship owner still does not reflect the change. Call a helper that synchronizes both sides, such as `department.addEmployee(employee)`.

### 14.5. Only Calling `setDepartment` on the Child

```java
employee.setDepartment(department);
```

If the collection is already loaded, `department.getEmployees()` may not contain the employee until the graph is synchronized/reloaded. The DB may be right per the owning side, while memory is temporarily wrong. You need a helper updating both sides.

### 14.6. Putting `mappedBy` on `@ManyToOne`

`@ManyToOne` has no `mappedBy` attribute; code will not compile if you try passing a non-existent parameter. Use `@JoinColumn` or a valid association configuration on `@ManyToOne`; `mappedBy` belongs on the `@OneToMany` side.

### 14.7. Confusing Cascade with Ownership

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;
```

Cascade does not turn `PurchaseOrder.lines` into the owning side. `OrderLine.order` still manages the FK.

### 14.8. Confusing Inverse with Non-Queryable Properties

`mappedBy` does not prevent JPQL joins from the inverse side:

```java
select o
from PurchaseOrder o
join o.lines line
where line.sku = :sku
```

This is a valid path on the object model if mapped correctly. The "inverse" role only pertains to **link ownership on write**, not restricting query paths.

### 14.9. Renaming the Owner Field Without Updating `mappedBy`

When refactoring `OrderLine.order` to `OrderLine.purchaseOrder`, the string `mappedBy = "order"` is not automatically updated by the Java compiler in all tools. Remember to update it to `mappedBy = "purchaseOrder"`.

### 14.10. Relying on a Default Join Table and Misreading the FK

A unidirectional `@OneToMany` without `mappedBy` can use a default join table. If you want a bidirectional relationship over FK `order_line.order_id`, consistently declare the pair `@OneToMany(mappedBy = "order")` and `@ManyToOne @JoinColumn(...)`.

### 14.11. Deleting a Relationship and Forgetting NOT NULL Constraints

If `@JoinColumn(nullable = false)` and the FK column is `NOT NULL`, setting `child.parent = null` does not yield a committable state unless handled via orphan removal/entity deletion or transferring to an appropriate parent. Nullability rules are separate from `mappedBy`.

### 14.12. Using `@ManyToMany(cascade = ALL)` for Two Independent Entities

Deleting a `Student` should not cascade-delete a `Course` referenced by other students. Manage **join table rows** and the lifecycles of both entities per domain rules; avoid inappropriate cascade removes.

### 14.13. Using Bidirectional Relationships Just for JSON

Adding an inverse `@OneToMany` merely so a serializer can walk from parent to children can create reference cycles, load excessive data, and trigger lazy loading errors. Design DTOs/APIs intentionally; do not use mapping ownership to solve presentation problems.

## 15. How to Analyze a Relationship in a Real Project

When reading an unfamiliar pair of entities, check sequentially:

1. **Java directions:** does only one entity hold a reference/collection, or both?
2. **Mapping type:** `@ManyToOne`, `@OneToMany`, `@OneToOne`, or `@ManyToMany`?
3. **FK/join table location:** which table holds the FK column, is there a join table, are there unique constraints?
4. **Owning attribute:** which field/getter declares `@JoinColumn`/`@JoinTable` or holds the association per relationship-type rules?
5. **Inverse attribute:** does `mappedBy` point to the exact **Java name** of the owning attribute?
6. **Update behavior:** do helper methods synchronize both sides when adding, removing, and changing links?
7. **Child lifecycle:** do cascade, orphan removal, and `NOT NULL` constraints match business rules?
8. **Data reading:** are fetch modes, queries, transactions, and serialization suitable?
9. **Schema migrations:** do actual FK/unique/join table names match the mapping?

Specifically, look at **where `@JoinColumn` sits** when `@ManyToOne` or `@OneToOne` is present, and **where `@JoinTable` sits** when `@ManyToMany` is present. Then locate `mappedBy` on the opposite side. This is a clearer way to read mappings than guessing from "parent" or "child" class names.

## 16. Scenarios and Exercises

### Exercise 1: Finding the Owning Side

```java
class Author {
    @OneToMany(mappedBy = "author")
    List<Book> books;
}

class Book {
    @ManyToOne
    @JoinColumn(name = "author_id")
    Author author;
}
```

**Question:** Which side writes the `author_id` foreign key? What does `mappedBy` reference?

**Answer:** `Book.author` is the owning side and maps FK `author_id`. `Author.books` is the inverse side; `mappedBy = "author"` references the `author` property name on the `Book` entity.

### Exercise 2: Editing Only the Inverse Side

```java
Author author = entityManager.find(Author.class, 5L);
Book book = new Book();

author.getBooks().add(book);
// Did not set book.author.
```

**Question:** Is this a complete way to save the relationship?

**Answer:** No. The owning side `book.author` has not been updated. You need a helper setting `book.author = author` while adding the book to `author.books`. Even with cascade persist, that does not replace assigning the owner.

### Exercise 3: Using `mappedBy` Properly with a Different Column Name

```java
// Employee
@ManyToOne
@JoinColumn(name = "manager_id")
private Manager directManager;
```

**Question:** On `Manager`, what string should `mappedBy` be set to?

**Answer:** `"directManager"`, because that is the Java attribute name on the owner. Do not use `"manager_id"`.

### Exercise 4: Which Table Holds the FK in One-to-One?

A system stores `user_profile.user_id` as an FK pointing to `app_user.id`.

**Question:** If modeling bidirectionally over this FK, where do `@JoinColumn` and `mappedBy` go?

**Answer:** `UserProfile.user` places `@OneToOne @JoinColumn(name = "user_id")` to own the FK. `AppUser.profile` places `@OneToOne(mappedBy = "user")` to declare the inverse side. A unique constraint on `user_id` is needed if the relationship is truly one-to-one.

### Exercise 5: Many-to-Many

```java
class Reader {
    @ManyToMany
    @JoinTable(name = "reader_book")
    Set<Book> books;
}

class Book {
    @ManyToMany(mappedBy = "books")
    Set<Reader> readers;
}
```

**Question:** Is adding a reader to `book.readers` guaranteed to create a `reader_book` row?

**Answer:** You should not rely on that. The owning side is `Reader.books`; add the book to that collection while keeping `Book.readers` synchronized in memory.

### Exercise 6: Identifying a Cascade Misconception

A developer says: "`Order` has `cascade = ALL` on `@OneToMany(mappedBy = "order")`, so `Order` is the owner of the relationship."

**Answer:** No. Cascade and ownership are two independent mechanisms. `OrderLine.order` is the owner of the FK; `Order.lines` remains inverse despite cascade.

### Exercise 7: Join Table with Its Own Metadata

The `student_course` table adds two columns `enrolled_at` and `grade`.

**Question:** Should you keep `@ManyToMany` or create an `Enrollment` entity?

**Answer:** Create `Enrollment` when the link record has its own attributes and lifecycle. `Enrollment.student` and `Enrollment.course` are `@ManyToOne` owners; collections on `Student`/`Course`, if present, use corresponding `mappedBy`.

### Exercise 8: Reading SQL and Deducing Object Mapping

```sql
CREATE TABLE department (
    id BIGINT PRIMARY KEY
);

CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL,
    FOREIGN KEY (department_id) REFERENCES department(id)
);
```

**Prompt:** Propose an appropriate bidirectional mapping.

**Sample Answer:**

```java
// Employee
@ManyToOne(optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;

// Department
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

`Employee.department` owns the relationship; `Department.employees` is inverse. Helper methods must synchronize both sides, and removing an employee must respect the FK NOT NULL constraint.

## 17. Key Takeaways

- **Owning side** is the side JPA uses to manage writing the link to the FK or join table; it is not necessarily the business "parent".
- **`mappedBy` specifies the Java property name on the owning side**, not a SQL column, table name, or entity name.
- For **bidirectional `@OneToMany`/`@ManyToOne`**, `@ManyToOne` is the owning side; `@OneToMany(mappedBy = "...")` is inverse.
- For **`@OneToOne`**, the side mapping the FK is the owner; the opposite side uses `mappedBy` if bidirectional navigation exists.
- For **`@ManyToMany`**, one side manages the join table; the other uses `mappedBy` pointing to the owning collection.
- **Unidirectional relationships do not need `mappedBy`** because there is no inverse property; notably, a unidirectional `@OneToMany` may use a join table by default.
- When updating a **bidirectional** relationship, update **both the owning side and inverse side** via helper methods so the FK is right and the object graph stays consistent.
- **Cascade, orphan removal, fetch, and transactions are separate mechanisms from ownership.** They still must be designed to align with each entity's lifecycle and invariants.

When you see a JPA mapping like `@OneToMany(mappedBy = "order")`, go to the element entity and check **how `order` is declared**. Tracing this path from the Java property to `@JoinColumn` or `@JoinTable` accurately identifies the owning side and predicts which link JPA will update in the database.
