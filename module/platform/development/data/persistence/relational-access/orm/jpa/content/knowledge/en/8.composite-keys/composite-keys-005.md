# Matching Requirements Between Key Classes and Entity Attributes in JPA

When a table has a **composite primary key**, each row's identity is determined by **multiple columns together**. For example, in an order management system, an order line can be identified by `order_id` and `line_number`: the line sequence number is only meaningful within a single order, whereas the pair of values uniquely identifies a line.

In **Jakarta Persistence (JPA)**, a composite key is represented by a **primary key class**. This class must match the identity mapped by the entity. If names, data types, or declarations between the two sides fail to align, the JPA provider may fail to initialize mappings, fail to construct proper identity, or throw errors when finding and updating entities.

JPA has two main ways to model composite keys:

- **`@IdClass`**: the key components still appear directly as `@Id` attributes on the entity. The separate key class must **match each name and type** of the corresponding key components.
- **`@EmbeddedId`**: the entity holds one attribute representing the **entire composite key**. The key class uses `@Embeddable` and its internal fields correspond to the key columns; it can be combined with `@MapsId` to bind keys to relationships with other entities.

The most important part of this lesson is understanding the word "**match**": matching applies to **Java properties**, **Java types**, **key structure**, and **column mappings**, not merely two classes having the same number of fields.

## 1. Starting from the Composite Primary Key in the Database

Suppose we have table `order_lines`:

```sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    product_code VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT pk_order_lines
        PRIMARY KEY (order_id, line_number)
);
```

Sample rows:

| order_id | line_number | product_code | quantity |
| ---: | ---: | --- | ---: |
| 1001 | 1 | KEYBOARD | 2 |
| 1001 | 2 | MOUSE | 1 |
| 1002 | 1 | MONITOR | 3 |

`line_number = 1` appears in two different orders without violating the primary key. Conversely, inserting another row with both `order_id = 1001` and `line_number = 1` will be rejected by the `PRIMARY KEY` constraint.

Model-wise, identity is not just a single `Long`:

```text
OrderLine identity
    |
    +-- orderId    : Long
    |
    +-- lineNumber : Integer

Valid key = pair (orderId, lineNumber)
Example:    (1001, 1) differs from (1002, 1)
```

JPA needs an identifier value containing **both components** so `EntityManager.find()`, the persistence context, and identity relationships operate consistently.

## 2. Foundational Rules for Composite Key Classes

Whether you choose `@IdClass` or `@EmbeddedId`, a standard JPA key class must satisfy several key requirements:

1. Be an appropriate Java type for representing a composite identifier; declare it **`public`** for convenient access across classes.
2. Have a **no-arg constructor** with visibility matching the JPA contract; declaring a `public` no-arg constructor is portable and straightforward.
3. **Implement `java.io.Serializable`** as required for primary key classes.
4. Implement `equals()` and `hashCode()` using **all key components**, so equal identifier values compare consistently.
5. Each component's type must match the entity's identity mapping and the database data type.
6. Key values used to identify an entity should remain **stable**; avoid arbitrarily mutating key components after an entity is saved and managed.

For entities requiring portability across JPA providers, keeping the key class simple, free of bean/service dependencies, and backed by common value types such as `Long`, `Integer`, or `String` is a safe design.

### 2.1. Why Are equals() and hashCode() Critical?

Two key class instances with the same `orderId` and `lineNumber` must be treated as **the same identifier value**:

```java
OrderLineId first = new OrderLineId(1001L, 1);
OrderLineId second = new OrderLineId(1001L, 1);

System.out.println(first == second);      // false: two distinct objects
System.out.println(first.equals(second)); // true: same key value
```

If the key class retains the default `equals()` and `hashCode()` from `Object`, copies carrying identical data are treated as distinct. That violates the **value equality** requirement for primary key classes and disrupts how the application handles identifiers, `HashSet`, `HashMap`, and the provider's identity resolution.

`hashCode()` must stay consistent with `equals()`: two equal keys must produce the same hash code. A composite primary key that compares only `orderId` while ignoring `lineNumber` is also broken, because multiple lines of one order share the same `orderId`.

## 3. @IdClass: The Key Class Must Match the Entity's @Id Attributes

This most clearly illustrates the rule that "the key class and entity attributes must correspond."

With `@IdClass(OrderLineId.class)`, the entity declares **each key component** using `@Id`. `OrderLineId` contains components with the **exact same Java names and types**.

### 3.1. The OrderLineId Key Class

```java
package com.example.orders;

import java.io.Serializable;
import java.util.Objects;

public class OrderLineId implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long orderId;
    private Integer lineNumber;

    public OrderLineId() {
        // No-arg constructor for JPA.
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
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
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof OrderLineId other)) {
            return false;
        }
        return Objects.equals(orderId, other.orderId)
            && Objects.equals(lineNumber, other.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

`OrderLineId` is a **key value class**, not a standalone entity. It needs no `@Entity` and has no separate table. In this `@IdClass` pattern, the key class also **does not require `@Embeddable`**. Its role is to aggregate the values of the `@Id` attributes declared directly on the entity.

### 3.2. Entity with Matching @Id Attributes

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
@IdClass(OrderLineId.class)
public class OrderLine {
    @Id
    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Id
    @Column(name = "line_number", nullable = false)
    private Integer lineNumber;

    @Column(name = "product_code", nullable = false, length = 50)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(
            Long orderId,
            Integer lineNumber,
            String productCode,
            int quantity) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

Across these two classes, the identity components correspond as follows:

| Key Attribute in Entity | Component in `OrderLineId` | Java Type | Database Column |
| --- | --- | --- | --- |
| `OrderLine.orderId` with `@Id` | `OrderLineId.orderId` | `Long` | `order_id` |
| `OrderLine.lineNumber` with `@Id` | `OrderLineId.lineNumber` | `Integer` | `line_number` |

The correspondence **by Java name** is `orderId ↔ orderId` and `lineNumber ↔ lineNumber`. Column names `order_id` and `line_number` are specified by `@Column`, so **they do not have to match the Java field names**.

Example of a valid key lookup:

```java
OrderLineId key = new OrderLineId(1001L, 2);

OrderLine line = entityManager.find(OrderLine.class, key);

if (line != null) {
    System.out.println(line.getProductCode());
}
```

`find()` accepts an **`OrderLineId` instance**, not `1001L` or `2` separately, because `OrderLine`'s primary key is the pair of values.

### 3.3. Specific Correspondence Rules for @IdClass

For basic key types like `Long` or `Integer`, verify these pairs:

- **Number of key components**: every `@Id` component of the entity must be represented in the key class; the key class must not introduce extra unmatched components.
- **Name**: `orderId` on the entity corresponds to `orderId` in the key class, even when the SQL column is named `order_id`.
- **Java type**: `Long` corresponds to `Long`; do not change the key class field to `String` even if the database can convert strings to numbers.
- **Access type**: if the entity uses field access, mapping metadata resides on fields; if it uses property access, JPA uses getters/setters. The key class representation must follow the rules of the active access type.
- **Identity equality**: `equals()` and `hashCode()` use both components, with semantics compatible with database key values.

Invalid example due to **name mismatch**:

```java
// In OrderLine:
@Id
private Long orderId;

// In the key class — wrong name:
private Long orderID;
```

`orderID` and `orderId` are two different Java names. `@Column(name = "order_id")` on the entity does not fix that mismatch.

Invalid example due to **type mismatch**:

```java
// In OrderLine:
@Id
private Integer lineNumber;

// In OrderLineId — wrong type:
private String lineNumber;
```

Even though `"2"` can be parsed to 2 in Java, matching rules require exact types aligned with the mapped key components.

## 4. @EmbeddedId: Correspondence Through an Embedded Key Attribute

`@EmbeddedId` represents a composite key using one entity attribute typed as an `@Embeddable` class. Unlike `@IdClass`, `orderId` and `lineNumber` **live inside the key object**, rather than being declared as two independent `@Id` fields on the entity.

### 4.1. Defining the Embedded Key Class

```java
package com.example.orders;

import java.io.Serializable;
import java.util.Objects;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class OrderLineKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "line_number", nullable = false)
    private Integer lineNumber;

    public OrderLineKey() {
    }

    public OrderLineKey(Long orderId, Integer lineNumber) {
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
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof OrderLineKey other)) {
            return false;
        }
        return Objects.equals(orderId, other.orderId)
            && Objects.equals(lineNumber, other.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

### 4.2. Entity Using @EmbeddedId

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @EmbeddedId
    private OrderLineKey id;

    @Column(name = "product_code", nullable = false, length = 50)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(
            OrderLineKey id,
            String productCode,
            int quantity) {
        this.id = id;
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public OrderLineKey getId() {
        return id;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

**This is an alternative mapping to the `@IdClass` example**, not two versions of `OrderLine` to register in the same persistence unit simultaneously.

The correspondence is now expressed as:

```text
OrderLine
  id : OrderLineKey       (@EmbeddedId)
       |
       +-- orderId : Long       --> order_lines.order_id
       |
       +-- lineNumber : Integer --> order_lines.line_number

  productCode : String    --> order_lines.product_code
  quantity    : int       --> order_lines.quantity
```

The entity **does not need** to also declare:

```java
@Id
private Long orderId;

@Id
private Integer lineNumber;
```

because the key components already reside inside the `@EmbeddedId` attribute. Mixing `@EmbeddedId` with standalone `@Id` fields in the same entity is normally an invalid mapping for this identity model.

### 4.3. Creating, Persisting, and Finding an Entity with EmbeddedId

```java
OrderLineKey key = new OrderLineKey(1001L, 2);
OrderLine line = new OrderLine(key, "MOUSE", 1);

entityManager.persist(line);

// Later, within an appropriate EntityManager context:
OrderLine found = entityManager.find(
    OrderLine.class,
    new OrderLineKey(1001L, 2)
);
```

To query by a single key component with JPQL:

```java
List<OrderLine> lines = entityManager.createQuery(
        "SELECT l FROM OrderLine l " +
        "WHERE l.id.orderId = :orderId " +
        "ORDER BY l.id.lineNumber",
        OrderLine.class
    )
    .setParameter("orderId", 1001L)
    .getResultList();
```

With `@IdClass`, the corresponding JPQL paths would be `l.orderId` and `l.lineNumber`, because the two key attributes sit directly on the entity.

## 5. Comparison Table: @IdClass and @EmbeddedId

| Aspect | `@IdClass` | `@EmbeddedId` |
| --- | --- | --- |
| Declaration on entity | `@IdClass(Key.class)` on the class, `@Id` on each key component. | `@EmbeddedId` on a single attribute typed as the key class. |
| Location of key components | Directly on the entity with corresponding fields in the key class. | Inside the embedded key object. |
| Name/type requirements | **Names and types** of key class components must match the corresponding `@Id` attributes, except for the association special rule. | Entity has an `@EmbeddedId` attribute of the key class type; attributes inside `@Embeddable` map to key columns. |
| Key class | Does not require `@Embeddable`. | Must be declared as an embeddable type using `@Embeddable`. |
| Column names | Typically declared with `@Column` on the entity's `@Id` fields. | Typically declared with `@Column` in the key class or `@AttributeOverride` at the embed site. |
| JPQL path | `l.orderId`, `l.lineNumber`. | `l.id.orderId`, `l.id.lineNumber`. |
| `EntityManager.find()` | Accepts an instance of the `@IdClass`. | Accepts an instance of the `@Embeddable` class used as `@EmbeddedId`. |
| Association as key component | Has special type-matching rules when `@Id` is placed on an association. | Usually pairs basic key values with `@MapsId` on the association. |

Both models can represent **the exact same primary key in the database**. Choose one based on how your domain accesses identity and structures relationships, and apply it consistently across the entity.

## 6. Special Case: Composite Key Containing an Association to Another Entity

The "exact same name and type" rule for `@IdClass` has one case requiring careful attention: **a key component on the entity is a `@ManyToOne` or `@OneToOne` association**.

Suppose the course enrollment table `enrollments` is identified by the pair:

- `student_id` pointing to the student.
- `course_id` pointing to the course.

Each student may enroll at most once per course.

```sql
CREATE TABLE students (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(id),
    course_id BIGINT NOT NULL REFERENCES courses(id),
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

### 6.1. Referenced Entities

Both entities are illustrated with a single `Long` primary key, assuming records already exist:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "students")
public class Student {
    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Student() {
    }

    public Long getId() {
        return id;
    }
}
```

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {
    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    protected Course() {
    }

    public Long getId() {
        return id;
    }
}
```

Constructors for creating students and courses are omitted to keep focus on relationship mapping and `Enrollment` identity.

### 6.2. @IdClass When @Id Is Placed on @ManyToOne

The `Enrollment` entity can directly use both associations as key components:

```java
import java.time.LocalDate;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "enrollments")
@IdClass(EnrollmentPk.class)
public class Enrollment {
    @Id
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @Id
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private LocalDate enrolledAt;

    protected Enrollment() {
    }

    public Enrollment(
            Student student,
            Course course,
            LocalDate enrolledAt) {
        this.student = student;
        this.course = course;
        this.enrolledAt = enrolledAt;
    }
}
```

**The key class does not use `Student` and `Course` as the types of its two fields.** Because `Student` and `Course` have basic `Long` identifiers, `EnrollmentPk` must use the corresponding ID types:

```java
import java.io.Serializable;
import java.util.Objects;

public class EnrollmentPk implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long student;
    private Long course;

    public EnrollmentPk() {
    }

    public EnrollmentPk(Long student, Long course) {
        this.student = student;
        this.course = course;
    }

    @Override
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof EnrollmentPk other)) {
            return false;
        }
        return Objects.equals(student, other.student)
            && Objects.equals(course, other.course);
    }

    @Override
    public int hashCode() {
        return Objects.hash(student, course);
    }
}
```

Correspondence table:

| `@Id` Component on Enrollment | Type on Entity | Field in EnrollmentPk | Type in Key Class |
| --- | --- | --- | --- |
| `student` | `Student` (`@ManyToOne`) | `student` | `Long`, the primary key type of `Student` |
| `course` | `Course` (`@ManyToOne`) | `course` | `Long`, the primary key type of `Course` |

**Names must still match**: `student ↔ student`, `course ↔ course`. However, **the type of the key class component is the identifier type of the referenced entity**, not the referenced entity type itself.

This is a specific rule for **derived identity** in JPA. If the referenced entity itself has a composite key, the corresponding component in the dependent entity's key class uses the **primary key class type** of the referenced entity per JPA rules, rather than `Long`.

Lookup example:

```java
EnrollmentPk key = new EnrollmentPk(10L, 501L);
Enrollment enrollment = entityManager.find(Enrollment.class, key);
```

Do not rename `student` to `studentId` in `EnrollmentPk` while the `@Id` attribute on the entity is still named `student`; the names will no longer correspond.

### 6.3. Alternative: @EmbeddedId Combined with @MapsId

Still using the `enrollments` table, you can use an embedded key holding two scalar foreign keys:

```java
import java.io.Serializable;
import java.util.Objects;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class EnrollmentId implements Serializable {
    private static final long serialVersionUID = 1L;

    @Column(name = "student_id")
    private Long studentId;

    @Column(name = "course_id")
    private Long courseId;

    public EnrollmentId() {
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
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof EnrollmentId other)) {
            return false;
        }
        return Objects.equals(studentId, other.studentId)
            && Objects.equals(courseId, other.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
```

Corresponding entity:

```java
import java.time.LocalDate;
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;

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

    protected Enrollment() {
    }

    public Enrollment(
            Student student,
            Course course,
            LocalDate enrolledAt) {
        this.student = student;
        this.course = course;
        this.enrolledAt = enrolledAt;
        this.id = new EnrollmentId(student.getId(), course.getId());
    }

    public EnrollmentId getId() {
        return id;
    }
}
```

**This is an alternative `Enrollment` design to the `@IdClass` version in the previous subsection**; do not place both `Enrollment` classes in the same package/persistence unit in one project.

Meaning of `@MapsId`:

- `@MapsId("studentId")` states that the `student` association supplies the identifier for **the `studentId` component** in `EnrollmentId`.
- `@MapsId("courseId")` states that the `course` association supplies the identifier for **the `courseId` component**.
- `@JoinColumn(name = "student_id")` and `@JoinColumn(name = "course_id")` specify the foreign key columns.
- `EnrollmentId` is a key class of two scalar values; it **does not need references to `Student` or `Course`**.

The constructor example assumes `Student` and `Course` already exist and have valid IDs. If a parent's ID has not yet been assigned, do not read `getId()` assuming a value already exists to build the key; design an appropriate persist/flush flow and transaction boundary.

Comparing naming in the two approaches:

| Model | Attribute Names on Entity | Component Names in Key Class |
| --- | --- | --- |
| `@IdClass` with `@Id` associations | `student`, `course` | `student`, `course` (type `Long` matching parent ID) |
| `@EmbeddedId` + `@MapsId` | `id`; associations `student`, `course` | `id.studentId`, `id.courseId`; string in `@MapsId` matches property **inside the embedded key** |

The two approaches use different names because their **mapping rules differ**. You cannot take a key class written for `@IdClass`, swap the annotation to `@EmbeddedId`, and expect it to work without redesigning the entity structure and related property names.

## 7. Field Access and Property Access Affect Correspondence Rules

JPA has two ways to access state:

- **Field access**: JPA reads fields directly; annotations such as `@Id` sit on fields.
- **Property access**: JPA uses JavaBean getters/setters; annotations such as `@Id` sit on getters.

When using `@IdClass`, key component names must correspond to the **persistent properties recognized by JPA**. With property access, the property name is derived from the getter: `getOrderId()` corresponds to property `orderId`, not `getOrderId`.

Explicit property access example:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;

@Entity
@Access(AccessType.PROPERTY)
@IdClass(OrderLineId.class)
public class OrderLine {
    private Long orderId;
    private Integer lineNumber;

    protected OrderLine() {
    }

    @Id
    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    @Id
    public Integer getLineNumber() {
        return lineNumber;
    }

    public void setLineNumber(Integer lineNumber) {
        this.lineNumber = lineNumber;
    }
}
```

`OrderLineId` still needs components `orderId` of type `Long` and `lineNumber` of type `Integer`. Under property access, do not place `@Id` arbitrarily on a backing field expecting the provider to use it without appropriate `@Access` configuration.

With `@EmbeddedId`, the access type of the `@Embeddable` class follows JPA's access rules at the embed site unless `@Access` is configured explicitly. Therefore, place `@Column`, `@AttributeOverride`, and annotations where JPA actually inspects them.

## 8. Java Property Names Need Not Match SQL Column Names

`@IdClass` correspondence requires Java names to match, while database column names can differ:

```java
// Entity
@Id
@Column(name = "line_no")
private Integer lineNumber;
```

```java
// OrderLineId class
private Integer lineNumber;
```

This remains a valid pair because **both Java properties are named `lineNumber`**. The database column `line_no` is determined by the mapping.

Conversely, if the key class uses `lineNo` solely because the database column is `line_no`:

```java
// Wrong with @IdClass if the entity still uses lineNumber:
private Integer lineNo;
```

then the naming rule no longer matches.

With `@EmbeddedId`, field names inside `@Embeddable` form property paths like `id.lineNumber`. You can use `@Column(name = ...)` in the key class or `@AttributeOverride` at the embed site to adjust columns without changing Java structure.

## 9. Type Mismatches and Easily Confused Cases

### 9.1. Long Does Not Automatically Match String

```java
// Entity:
@Id
private Long orderId;

// Mismatched IdClass:
private String orderId;
```

Converting `String` to `Long` in the service layer does not replace the mapping contract. The component type in `@IdClass` must match the corresponding persistent ID attribute.

### 9.2. Do Not Add Non-Key Fields to IdClass

```java
// Entity has @Id on orderId and lineNumber.
// Wrong key class:
public class OrderLineId implements Serializable {
    private Long orderId;
    private Integer lineNumber;
    private String productCode; // Not a key component.
}
```

`productCode` is business data of the order line, not part of `PRIMARY KEY (order_id, line_number)`. It must not be added to `@IdClass` as an identity component. If changing `productCode` does not change row identity, it does not belong in the key.

### 9.3. Do Not Omit Key Components

```java
// Entity:
@Id
private Long orderId;

@Id
private Integer lineNumber;

// Wrong IdClass: missing lineNumber.
public class OrderLineId implements Serializable {
    private Long orderId;
}
```

`orderId` alone cannot distinguish lines 1 and 2 of the same order. The key class must describe the complete identity.

### 9.4. Do Not Put an Entity Association Inside a Basic Key Class

With `@IdClass`, if `@Id` is placed on `Student student` annotated with `@ManyToOne`, the key class uses `Long student` when `Student` has a `Long` ID. A key class holding `Student student` is not a portable way to express derived identity rules for this association.

If you want a model with two scalar foreign keys named `studentId` and `courseId`, choose `@EmbeddedId` + `@MapsId` as in the earlier example, or organize the mapping according to the JPA contract.

### 9.5. Do Not Arbitrarily Mix Composite Keys with @GeneratedValue

`@GeneratedValue` is commonly used for **single primary keys**. JPA does not define a general portable rule for auto-generating an arbitrary component of a composite key across all providers.

In `OrderLine(orderId, lineNumber)`, `lineNumber` is usually determined by business logic within the order; `orderId` comes from an existing order. Do not place `@GeneratedValue(strategy = AUTO)` on one `@Id` component of a composite key assuming every provider and database handles it identically.

If each line needs an independent auto-generated ID, consider a **surrogate key** and add a `UNIQUE(order_id, line_number)` constraint for the business pair. That is a different design, and should be evaluated against the domain's identity goals.

## 10. Key Classes and Stability After Persist

Identifier values should not change once an entity is managed or saved.

Suppose:

```java
OrderLineId id = new OrderLineId(1001L, 1);
OrderLine line = entityManager.find(OrderLine.class, id);
```

If the entity exists, it is identified by the pair `(1001, 1)`. Changing `lineNumber` to 2 on a managed entity is not equivalent to a normal attribute update: it **changes identity**. JPA does not guarantee support for applications modifying the primary key of an existing entity.

Standard design practices:

- Keep key components stable after creating the entity.
- Do not use frequently changing values (such as display names) as key components just because they initially appear unique.
- If a row's identity truly must change, consider a delete/recreate operation or a dedicated business migration workflow considering foreign key constraints.
- For key value objects, avoid public setters when unnecessary. The no-arg constructor for JPA can still exist, while business code constructs full keys via parameterized constructors or factory methods.

`equals()` and `hashCode()` of the key class must rely on the identifying values. Mutating components after placing a key in a `HashMap` or `HashSet` can break lookups because the hash code changes. That is another reason to treat the key class as a **stable value object**.

## 11. Correspondence Between Java Keys and Database Constraints

When JPA mappings declare a composite key, the database still needs matching constraints.

Both the `@IdClass` and `@EmbeddedId` examples above assume:

```sql
PRIMARY KEY (order_id, line_number)
```

If the database table only defines:

```sql
PRIMARY KEY (order_id)
```

then multiple lines for the same order will be rejected by the constraint, even though the Java key class contains both fields.

Conversely, if the database has no primary key or unique constraint at all, external writers could insert rows with duplicate ID pairs, breaking JPA's identity assumptions.

Keep all three layers aligned:

```text
Java entity
   @Id orderId
   @Id lineNumber
        |
        v
Java key class (IdClass)
   Long orderId
   Integer lineNumber
        |
        v
Database table
   PRIMARY KEY (order_id, line_number)
```

For `Enrollment`, beyond the composite primary key, the database also needs proper foreign keys to `students(id)` and `courses(id)`. `@MapsId` or `@JoinColumn` expresses the relationship in JPA; database constraints ensure referential integrity across all write paths, including those outside JPA.

## 12. Common Key Class Configuration Mistakes

| Symptom | Possible Cause | Correction |
| --- | --- | --- |
| Provider fails at startup complaining about `@IdClass`. | Missing component in key class, or mismatched Java name or type. | Compare each `@Id` attribute against the corresponding key class field/property. |
| Provider fails to recognize the entity's primary key. | Missing `@Id`, wrong access type, or mixed `@EmbeddedId`/`@Id` mappings. | Pick one key model and place annotations on the active access target. |
| `find()` fails to locate entity despite knowing part of the ID. | Passed a single value or constructed a key missing a component. | Construct the key class with **all key values**. |
| Two keys with identical data return false from `equals()`. | Key class lacks `equals()`/`hashCode()` or implements them incorrectly. | Compare all identity components rather than relying on reference identity. |
| Key containing `@ManyToOne` reports type mismatch. | IdClass uses the association object type instead of the referenced entity's key type. | Keep the association name but use the referenced entity's PK type per derived identity rules. |
| `@MapsId("student")` fails when embedded key defines `studentId`. | `@MapsId` string does not match the property name inside the embedded key. | Change to `@MapsId("studentId")`. |
| Persisting dependent association fails without a valid ID. | Parent entity has not been persisted/assigned an ID; composite ID constructed too early. | Establish parent lifecycle and derived identity creation within the transaction. |
| SQL insert/update violates constraints. | Java mapping and database schema disagree, or key data collides. | Inspect column names, primary/foreign keys, actual data, and migrations. |
| JPA behaves differently after switching providers. | Used non-portable mechanisms for partial key generation or relationships inside keys. | Use `@IdClass`/`@EmbeddedId`/`@MapsId` following standard JPA rules. |

## 13. Practice: Choosing the Right Mapping for the Model

### Scenario A — Two Key Components Are Scalar Values

Table `order_lines` has `order_id` and `line_number`, both scalar key values. You can use:

- `@IdClass` if you want direct access to `line.orderId` and `line.lineNumber`.
- `@EmbeddedId` if you want to pass an `OrderLineKey` object as a complete value object.

Either way, `order_id` must align with `Long` and `line_number` with `Integer` in Java, and database constraints must cover both columns.

### Scenario B — Key Depends on Parent Entity Identity

Table `enrollments` is identified by `(student_id, course_id)`:

- With `@IdClass` and `@Id @ManyToOne Student student`, the key class uses field `student` of type **`Long`** if `Student` has a `Long` primary key.
- With `@EmbeddedId`, the key class can hold `studentId` and `courseId` of type `Long`, using `@MapsId("studentId")` and `@MapsId("courseId")` on the associations.

Core point: **correspondence looks different between the two mappings, yet both must describe the same database row primary key**.

### Scenario C — Composite Key Changing Frequently

If `lineNumber` changes when reordering order lines, using it as a primary key component makes identity unstable and referencing relationships complex. One option is:

```sql
CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    product_code VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT uq_order_line_position
        UNIQUE (order_id, line_number)
);
```

Here JPA can use `@Id @GeneratedValue` for `id` while preserving the business constraint on `(order_id, line_number)`. This is **no longer a composite primary key** under the initial model, yet may fit better when line positions change often.

There is no single universal choice; clearly separate **long-term entity identity** from a **unique business constraint**.

## 14. Self-Check Questions

**1. With `@IdClass`, why do entity `orderId` and key class `orderID` not match?**

Because Java identifiers are case-sensitive. Key class component names must match the entity's identity attribute names. SQL names can vary independently via `@Column`.

**2. If an entity has two `@Id` attributes of type `Long` and `Integer`, can the key class change both to `String`?**

Not under scalar key attribute matching rules. The key class must declare types matching each `@Id`.

**3. Does `@IdClass` require the key class to carry `@Embeddable`?**

No. `@IdClass` references a separate primary key class; that class must fulfill the primary key class contract, including `Serializable`, a no-arg constructor, and `equals()`/`hashCode()`.

**4. Does an entity using `@EmbeddedId private OrderLineKey id;` also need `@Id private Long orderId;`?**

No. `orderId` is already a component inside `OrderLineKey`. Adding a standalone `@Id` mixes two identity models.

**5. With `@Id @ManyToOne Student student` and `Student.id` of type `Long`, what type is the `student` component in the IdClass?**

Normally `Long`, the basic identifier type of `Student`. Its name is `student` to match the association attribute on the entity.

**6. With an embedded key containing `studentId`, what should the argument to `@MapsId(...)` be?**

`@MapsId("studentId")`, because the string argument points to the **property name inside the embedded key**, not necessarily the association name.

**7. Should you update `lineNumber` on an already-persisted entity if it is part of the primary key?**

No. Primary keys should remain stable; mutating the identifier of a managed entity is not guaranteed by JPA to behave like an ordinary data update.

**8. Can you omit the `PRIMARY KEY` constraint in the database because JPA already uses `@EmbeddedId`?**

No. JPA mappings describe identity at the object layer; database constraints are still required to protect table uniqueness and integrity, including against external writers.

## 15. Core Takeaways

**Correspondence between key classes and entity attributes is the foundation of JPA composite keys.** With `@IdClass`, key class components must match the entity's `@Id` attributes in **both name and type**, except for the special rule when an `@Id` component is an association: in that case, the key class uses the **identifier type of the referenced entity**.

With `@EmbeddedId`, the entity holds one embedded key attribute while the key components live inside the `@Embeddable`. When a key depends on an association, `@MapsId` binds the association to the component name inside the embedded key.

In both models, the key class needs a no-arg constructor, `Serializable`, and consistent `equals()` and `hashCode()`; key components must stay stable once the entity is persisted. Above all, **Java mappings must match the exact set of columns the database uses as its primary key**. Checking all three layers—entity, key class, and SQL constraints—makes saving, finding, comparing, and associating composite-key entities clear and reliable.
