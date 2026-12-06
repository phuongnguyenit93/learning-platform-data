# When Is a Composite Primary Key Needed in JPA?

In relational databases, a **primary key** (PK) uniquely identifies each row of a table. A primary key can consist of a single column, such as `customers.id`, or **multiple columns combined**, such as `order_lines(order_id, line_no)`. The latter is called a **composite primary key**.

Choosing a composite primary key is a decision **about data identity**, not merely a choice of SQL syntax or JPA annotations. A composite key is appropriate when a row only has unique meaning within the scope of a parent object, or when the business relationship itself is identified by a combination of multiple stable components. Conversely, if a row needs its own long-lived identifier, is frequently referenced from many places, or has key components that are prone to change, an auto-generated single key paired with a `UNIQUE` constraint may be simpler.

> The question to ask before choosing an annotation: **"Which attributes make this still the same record, even when other attributes change?"** If the answer necessarily requires a stable combination of multiple columns, consider a composite PK.

This lesson places that decision in an ORM/JPA context: from business rules and database DDL to `@EmbeddedId`, `@IdClass`, `@MapsId`, queries, and lifecycle trade-offs.

## 1. What Is a Composite Primary Key Really?

Suppose an order `order_id = 9001` has three lines:

| order_id | line_no | product_code | quantity |
|---:|---:|---|---:|
| 9001 | 1 | KB-01 | 2 |
| 9001 | 2 | MS-02 | 1 |
| 9001 | 3 | HD-03 | 1 |
| 9002 | 1 | KB-01 | 4 |

`line_no = 1` is not unique across the entire table, because each order can have a line number 1. `order_id = 9001` is not unique either, because one order has multiple lines. However, the pair **`(order_id, line_no)`** identifies an exact row.

```sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, line_no)
);
```

Here:

- `(9001, 1)` and `(9001, 2)` are two different rows.
- `(9001, 1)` and `(9002, 1)` are also two different rows.
- Another row with the exact pair `(9001, 1)` cannot be inserted because it violates the PK.
- In the standard SQL model, every component of a primary key must be non-`NULL`.

A composite PK determines uniqueness **across the entire tuple of values**, without requiring each individual column in the tuple to be unique.

### Distinguishing Primary Keys from Candidate Keys and Unique Constraints

A table can have several ways to uniquely identify a row:

| Concept | Meaning |
|---|---|
| **Primary key** | The key chosen as the main identifier of a row; a table has one PK declaration, which may consist of multiple columns. |
| **Candidate key** | A minimal set of attributes capable of uniquely identifying a row in the data model. |
| **Natural key** | A key based on attributes with business meaning, such as a country code or `(tenant_id, external_code)`. |
| **Surrogate key** | A generated technical key, such as `BIGINT IDENTITY` or a UUID. |
| **UNIQUE constraint** | A constraint preventing duplicates on one or more columns, which can be used alongside a different PK. |
| **Foreign key** | A column or group of columns referencing a referenceable key in another table. |

A composite key can be a natural key or a combination of a parent key and a local component. **A composite key is not synonymous with a natural key**: `(order_id, line_no)` consists of a technical ID of the parent and a line sequence number assigned within the parent's scope.

## 2. When Is a Composite Key a Reasonable Choice?

Several patterns naturally lead to a composite PK.

### 2.1. An Identifier Only Unique Within a Parent's Scope

For example, an `OrderLine` is the 1st, 2nd, or 3rd line **of an order**. If the business treats the line number as a stable local identifier:

```text
Order 9001
├── Line 1  → (9001, 1)
├── Line 2  → (9001, 2)
└── Line 3  → (9001, 3)

Order 9002
└── Line 1  → (9002, 1)
```

The composite PK `(order_id, line_no)` directly describes this identifier. The child object does not need a global ID merely to distinguish lines within the same order.

However, you must also ask: **does `line_no` stay the same when the user changes display order?** If the application automatically renumbers all lines after every drag-and-drop reorder, using `line_no` as the PK makes the identity mutable. In that case, you should have an immutable `line_id` and keep `display_position` as editable data.

### 2.2. A Row Representing a Unique Relationship Between Two Entities

A student may enroll in a course **once**, while needing to store additional attributes such as `enrolled_at` and `status`:

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

Here, the pair `(student_id, course_id)` is the identity of **an enrollment under the rule of only one record per pair**. `Enrollment` can be a separate entity holding the enrollment date, status, and business behavior.

If the business allows a student to **re-enroll multiple times** in the same course, that pair **no longer uniquely identifies** an enrollment. You will need an additional stable component such as `attempt_no` or `enrollment_term_id`, or choose a separate `enrollment_id` with an appropriate unique constraint.

### 2.3. Data Identified Within a Tenant's Scope

In a *multi-tenant* enterprise system, the same business code may repeat across different tenants:

```text
tenant_id   document_code   title
---------   -------------   ----------------
10          INV-0001        Invoice A
20          INV-0001        Invoice B
10          INV-0002        Invoice C
```

If `document_code` only has meaning inside a single tenant, `(tenant_id, document_code)` is a candidate for the PK:

```sql
PRIMARY KEY (tenant_id, document_code)
```

The benefit is that identity and tenant scoping are expressed directly in the key structure. In return, every table referencing that key may need to carry both `tenant_id` and `document_code`.

An alternative design uses `document_id` as the PK and:

```sql
UNIQUE (tenant_id, document_code)
```

This still guarantees uniqueness per tenant while keeping foreign keys simpler. **A composite PK does not automatically enforce tenant authorization**: the application/database still needs access control, tenant filtering, and proper FK design.

### 2.4. Join Tables with Pair-Based Identity

Examples include `user_roles(user_id, role_id)` or `product_categories(product_id, category_id)`. If each pair exists only once and has no significant separate lifecycle, a composite PK over the two FKs is often very natural:

```sql
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL REFERENCES users(id),
    role_id BIGINT NOT NULL REFERENCES roles(id),
    PRIMARY KEY (user_id, role_id)
);
```

In JPA, a pure join table without its own attributes can often be mapped directly via `@ManyToMany` and `@JoinTable`, without necessarily creating a `UserRole` entity. If approval status, grant timestamp, grantor, or a separate lifecycle policy is needed, consider an **association entity** with either a composite key or a single key depending on the identity rules.

### 2.5. Existing Schemas That Already Specify a Composite PK

Many integrated or legacy databases use multi-column keys. If JPA has to work with an existing schema, mapping the composite PK accurately reflects the existing identity without necessarily altering the database.

In this situation, do not replace the PK with a single key just because JPA feels easier to write: changing the key can affect foreign keys, queries, historical data, and integration contracts. A system-level migration assessment should be conducted before making such a decision.

## 3. When Should a Composite Key Not Be Used?

Not every pair of columns requiring uniqueness needs both placed into the PK. Several signs suggest considering a **surrogate key with a UNIQUE constraint**:

- Business components can change: email, username, product code may be editable, or line order may be renumbered.
- A record needs to be referenced by many tables and APIs using a short, stable identifier without dragging multiple columns along.
- You need to distinguish **different occurrences** of the same pair, such as multiple re-enrollments or multiple payment attempts.
- The natural key consists of long strings, many fields, or error-prone values requiring normalization.
- The business has not clearly established which combination is truly an immutable identity.

Example:

```sql
CREATE TABLE subscriptions (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_code VARCHAR(50) NOT NULL,
    plan_code VARCHAR(30) NOT NULL,
    CONSTRAINT uk_subscriptions_tenant_external
        UNIQUE (tenant_id, external_code)
);
```

`id` serves as an independent identifier for the entity. The pair `(tenant_id, external_code)` is still protected by the database against duplicates. Combining a **single PK + multi-column UNIQUE** is a completely valid choice, often suitable when the business key may change while the record needs continuous existence.

## 4. Three Options for the Same Requirement

Suppose each order has multiple lines and `(order_id, line_no)` must not repeat:

| Option | Core DDL | When Appropriate |
|---|---|---|
| **Composite PK** | `PRIMARY KEY (order_id, line_no)` | The key pair is the true, immutable identity. |
| **Single PK + composite UNIQUE** | `id PRIMARY KEY, UNIQUE (order_id, line_no)` | Want an independent ID; still need to prevent two lines with the same number in one order. |
| **Single PK, no composite UNIQUE** | `id PRIMARY KEY` | Only valid if the business truly allows multiple lines with the same `line_no` in one order. |

The first two options are commonly weighed in practice. They are **not equivalent in identity**: an entity with PK `id` remains the same entity when `line_no` changes; an entity with PK `(order_id, line_no)` treats changing a key component as changing identity, which JPA does not treat as a normal entity update operation.

### Example Adding a Technical ID Column

```sql
CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    CONSTRAINT uk_order_lines_order_position UNIQUE (order_id, line_no)
);
```

In this schema, `OrderLine` has an `@Id Long id`, while `orderId`/`lineNo` are attributes backed by a unique constraint. If `line_no` represents a changeable **display position**, this approach is usually convenient.

## 5. JPA Must Represent All Components of the ID

In JPA, an entity must have a proper identifier. For keys spanning multiple columns, there are two common standard mapping approaches:

1. **`@EmbeddedId`**: encapsulates the key components into an `@Embeddable` class; the entity has a single ID attribute of that object type.
2. **`@IdClass`**: the key components are declared directly as `@Id` attributes on the entity; a separate class describes the key structure.

Both approaches represent the **same composite key semantics in the database**, but they affect how the ID is accessed in Java/JPQL.

```mermaid
flowchart TD
    A[PK consists of order_id and line_no] --> B{@EmbeddedId}
    A --> C{@IdClass}
    B --> D[Entity has OrderLineId id]
    C --> E[Entity has orderId and lineNo]
    D --> F[Database PRIMARY KEY order_id, line_no]
    E --> F
```

The following examples use **Jakarta Persistence** (`jakarta.persistence.*`). In older projects, you may encounter the `javax.persistence.*` namespace; choose the namespace corresponding to your application version.

## 6. `@EmbeddedId` Example: Order Line

### 6.1. Table Definition

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(19, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

`order_id` is simultaneously **part of the primary key** and a **foreign key** to `purchase_orders`. `line_no` distinguishes lines within each order.

### 6.2. Encapsulating Both Components in `OrderLineId`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "line_no", nullable = false)
    private Integer lineNo;

    protected OrderLineId() {
        // JPA requires a no-arg constructor.
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = Objects.requireNonNull(orderId);
        this.lineNo = Objects.requireNonNull(lineNo);
    }

    public Long getOrderId() { return orderId; }

    public Integer getLineNo() { return lineNo; }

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

Key characteristics of the key class:

- Annotated with `@Embeddable` because it is an **embedded value** describing the entity's ID, not an entity with its own lifecycle.
- Implements `Serializable` per JPA's composite key type requirements.
- Has a no-arg constructor and components typed compatibly with the SQL mapping.
- `equals` and `hashCode` compare **all key components**. Comparing only `orderId` would confuse multiple lines of the same order as a single ID.
- Strives to keep key values stable. Omitting public setters reduces the risk of mutating the key while the entity is managed.

The example uses modern Java's `instanceof OrderLineId that` pattern matching syntax. For older Java versions, use `instanceof` followed by a cast.

### 6.3. Entity Using `@EmbeddedId`

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(name = "product_code", nullable = false, length = 64)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public OrderLine(
            OrderLineId id, String productCode, int quantity, BigDecimal unitPrice) {
        this.id = id;
        this.productCode = productCode;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public OrderLineId getId() { return id; }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }
}
```

This is an entity because `OrderLine` has a persistent ID (even though that ID is represented by an `OrderLineId` object). Each line is managed individually, can be queried by ID, have its attributes updated, and participate in relationships like any other entity.

### 6.4. Creating, Finding, and Updating

```java
@Transactional
public void addLine(EntityManager em) {
    OrderLineId id = new OrderLineId(9001L, 1);
    OrderLine line = new OrderLine(
        id, "KB-01", 2, new BigDecimal("125000.00"));
    em.persist(line);
}
```

The example above assumes order `id = 9001` already exists in the database and line `(9001, 1)` does not yet exist. If the key collides, the database rejects it at SQL execution or commit time depending on configuration.

```java
@Transactional
public void updateLine(EntityManager em) {
    OrderLineId key = new OrderLineId(9001L, 1);
    OrderLine line = em.find(OrderLine.class, key);

    if (line == null) {
        throw new IllegalArgumentException("Order line not found");
    }

    line.changeQuantity(3);
    // Managed entity is synchronized on flush; do not call persist() again.
}
```

Illustrative SQL:

```sql
SELECT order_id, line_no, product_code, quantity, unit_price
FROM order_lines
WHERE order_id = 9001 AND line_no = 1;

UPDATE order_lines
SET quantity = 3
WHERE order_id = 9001 AND line_no = 1;
```

The provider may add aliases, bind parameters, and additional columns depending on its update strategy. The essence remains **an identity predicate containing both components**.

### 6.5. JPQL and Spring Data JPA Using an Embedded ID

With `@EmbeddedId`, the property path traverses **through the `id` object**:

```java
List<OrderLine> lines = em.createQuery(
    "select l from OrderLine l where l.id.orderId = :orderId",
    OrderLine.class
)
.setParameter("orderId", 9001L)
.getResultList();
```

A Spring Data JPA repository can be defined as:

```java
public interface OrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {

    List<OrderLine> findByIdOrderId(Long orderId);
}
```

Methods accepting the full ID:

```java
OrderLineId id = new OrderLineId(9001L, 1);
Optional<OrderLine> line = repository.findById(id);
```

To use Spring Data in the snippet above, the Spring Data JPA dependency and corresponding imports (`JpaRepository`, `List`, `Optional`) are required. The derived query method name `findByIdOrderId` assumes the attribute on the entity is `id` and the inner component is `orderId`.

## 7. `@IdClass` Example: Same Key, Different Representation

`@IdClass` lets you place key attributes directly on the entity. This is an **alternative** to mapping `OrderLine` with `@EmbeddedId` above, not a configuration to place simultaneously on the same entity.

### 7.1. The ID Descriptor Class

```java
import java.io.Serializable;
import java.util.Objects;

public class OrderLineKey implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long orderId;
    private Integer lineNo;

    public OrderLineKey() {}

    public OrderLineKey(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineKey that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

### 7.2. Entity Declaring Each `@Id` Component

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
@IdClass(OrderLineKey.class)
public class OrderLineWithIdClass {

    @Id
    @Column(name = "order_id")
    private Long orderId;

    @Id
    @Column(name = "line_no")
    private Integer lineNo;

    @Column(name = "product_code", nullable = false, length = 64)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLineWithIdClass() {}
}
```

When key components are basic attributes:

- The property names `orderId` and `lineNo` in `OrderLineKey` must **match the `@Id` property names on the entity**.
- The data types of the ID components must match the entity according to JPA rules.
- `@IdClass` specifies the key descriptor class; it does not itself need `@Entity` or `@Embeddable`.
- The ID class requires instantiability, serializability, and proper equality/hashing.

When an entity uses an `@Id @ManyToOne` association as a key component, the attribute type rules in the ID class have special cases involving the referenced entity's ID type rather than simply taking the association's Java type directly. Hence the example uses scalar IDs first to clarify the principle.

### 7.3. Querying with `@IdClass`

Unlike `@EmbeddedId`, JPQL accesses the key **directly on the entity**:

```java
List<OrderLineWithIdClass> lines = em.createQuery(
    "select l from OrderLineWithIdClass l where l.orderId = :orderId",
    OrderLineWithIdClass.class
)
.setParameter("orderId", 9001L)
.getResultList();
```

When looking up by the full ID:

```java
OrderLineWithIdClass line = em.find(
    OrderLineWithIdClass.class,
    new OrderLineKey(9001L, 1)
);
```

Thus `@EmbeddedId` and `@IdClass` can map the exact same `(order_id, line_no)` column pair, but with different Java structures. In a real application, choose one consistent approach per entity and do not register two different writable entities managing the same table without clear need and control mechanisms.

## 8. Should You Choose `@EmbeddedId` or `@IdClass`?

| Criterion | `@EmbeddedId` | `@IdClass` |
|---|---|---|
| Code organization | Has a single ID object attribute in the entity | `@Id` fields reside directly on the entity |
| Java access | `line.getId().getOrderId()` | `line.getOrderId()` |
| JPQL path | `line.id.orderId` | `line.orderId` |
| ID value used across APIs | A single object representing the entire key | Still has an ID class for calling `find`, but the entity exposes separate fields |
| Domain conciseness | Fits when the key pair makes sense as a value object | Fits when direct access to key parts is desired |
| Mapping a foreign key participating in PK | Easily expressed with `@MapsId` | Can use derived identity, but must follow `@IdClass` rules for associations |

Neither approach has inherently faster SQL solely from the annotation. Performance mainly depends on indexes, queries, schema, number of joins, provider, and data characteristics. Choose based on model clarity and maintainability.

## 9. `@MapsId`: When Part of the Key Is the Parent Entity's ID

In many composite PKs, one component is the foreign key of an association. For instance, `order_lines.order_id` is both part of the PK and references `purchase_orders.id`.

If the entity declares:

```java
@EmbeddedId
private OrderLineId id;
```

and also wants direct access to `PurchaseOrder`:

```java
@ManyToOne(fetch = FetchType.LAZY)
private PurchaseOrder order;
```

you must clearly express that **the `order_id` column is both inside the ID object and used by the association**, avoiding two mappings trying to write the same column. `@MapsId` is the standard JPA mechanism for declaring **derived identity** (identity derived from a parent entity).

### 9.1. Illustrative Mapping with `@MapsId("orderId")`

Minimal parent class definition:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
}
```

Then the `OrderLine` version with the association:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private java.math.BigDecimal unitPrice;

    protected OrderLine() {}

    public OrderLine(
            PurchaseOrder order, Integer lineNo, String productCode,
            java.math.BigDecimal unitPrice) {
        this.order = order;
        this.id = new OrderLineId(order.getId(), lineNo);
        this.productCode = productCode;
        this.quantity = 1;
        this.unitPrice = unitPrice;
    }
}
```

This is an **alternative variant** of the `OrderLine` class in section 6. When presented in the same document, classes sharing a name are independent design examples; do not place both versions in the same package and compile them simultaneously.

The constructor above assumes `PurchaseOrder` provides `getId()` and already has an ID. When parent IDs are database-generated, the persist/flush order or the provider's handling of `@MapsId` must align; do not assume the ID already exists before inserting the parent.

`@MapsId("orderId")` tells the provider that the `orderId` attribute inside `OrderLineId` derives its identity from the `order` association. As a result, the model avoids two independent, conflicting write sources for the `order_id` column. The parent entity must exist or be appropriately persisted before the FK relationship can be validly written.

### 9.2. `@MapsId` on the `Enrollment` Join Table

For `enrollments(student_id, course_id)`, assume `Student` and `Course` entities already exist with `@Id Long id`. The ID class:

```java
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

Mapping the association entity:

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
    private java.time.Instant enrolledAt;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    protected Enrollment() {}

    public Enrollment(Student student, Course course) {
        this.student = student;
        this.course = course;
        this.id = new EnrollmentId(student.getId(), course.getId());
        this.enrolledAt = java.time.Instant.now();
        this.status = "ACTIVE";
    }
}
```

The `Enrollment` example assumes `Student`/`Course` already have IDs and expose `getId()`. Imports for `jakarta.persistence.*`, `Serializable`, and `Objects` are omitted in both snippets to focus on the mapping.

Core points:

- Each `(student_id, course_id)` pair identifies a unique `Enrollment` entity.
- Both associations participate in the PK via `@MapsId`.
- There is no need to create an `enrollment_id` if this pair is truly a stable business identity.
- If re-enrollment across multiple terms is allowed later, the key rule must change or a registration cycle record with its own identity must be created.

### When Is `@ManyToMany` Sufficient?

If the table only holds the pair of FKs and has no attributes or business logic of its own, `@ManyToMany` with `@JoinTable` can be enough to manage the relationship. When `enrolledAt`, `status`, approver, per-relationship permissions, or an enrollment workflow are needed, an association entity like `Enrollment` is clearer. Not every many-to-many table with a composite PK must become a separate JPA entity.

## 10. Key Stability: The Most Important Condition

A primary key design principle is that **identity should remain stable throughout a row's lifecycle**. Changing non-key columns is normal; changing a PK alters how a row is identified and can trigger cascading issues.

For example:

```text
OrderLineId(orderId=9001, lineNo=1)
```

If the application changes `lineNo` to 2, this is not just a position update. It changes the identity from `(9001, 1)` to `(9001, 2)`, may collide with an existing line's key, and requires updating every referencing foreign key.

In JPA, **never mutate key values directly on a managed entity**:

```java
OrderLine line = em.find(
    OrderLine.class, new OrderLineId(9001L, 1));

// Avoid mutating key components inside line.getId().
// If a business change is needed, redesign the identity or create another entity.
```

If line ordering can change, separate them:

```sql
id BIGINT PRIMARY KEY,
order_id BIGINT NOT NULL,
display_position INTEGER NOT NULL
```

and add `UNIQUE(order_id, display_position)` if each position belongs to only one line at a time. Avoid designing a composite PK around **unstable attributes** merely because the pair happens to be unique right now.

### Should Timestamps Be Used in a Composite PK?

Some log tables use `(device_id, recorded_at)` as the PK. This is only valid if the system guarantees **at most one record per device at each timestamp within the storage precision**.

If two measurements can share the same timestamp, retries can occur at the same instant, or clocks have coarse resolution, that pair is not unique enough. You can add `sequence_no`, an event ID, or a separate generated key. Timestamps also face timezone shifts, precision differences, and rounding rules; clearly define identity before making a timestamp part of the PK.

## 11. `NULL`, Uniqueness, and Component Data Types

Every column participating in a primary key must have a value; in principle, `NULL` is disallowed:

```sql
PRIMARY KEY (tenant_id, business_code)
```

Both `tenant_id` and `business_code` must have valid values. With `@EmbeddedId`, the key object should not have missing components at persist time. Whether JPA catches the error before sending SQL depends on the provider, but the database constraint is the final line of defense.

Several habits to consider when choosing key components:

- Prefer **small, stable, easily comparable** value types, such as `BIGINT`, short immutable codes, or a stable sequence number within a parent's scope.
- Avoid user names, unnormalized emails, or long text as keys when they can change.
- For string keys, watch out for collation, case sensitivity, Unicode normalization, and whitespace; two Java values might differ while the database treats them as equal, or vice versa.
- For decimals, pay attention to scale and value normalization; if `BigDecimal` is used as a key component, Java's `equals` may distinguish `1.0` and `1.00` while numeric comparison in the database treats them as equal.
- Never use mutable fields in `hashCode` and then mutate the key object while it is used in a `HashMap`, `HashSet`, or persistence context.

A composite PK `(tenant_id, code)` can be very sensible if `code` is truly an immutable, normalized code unique within the tenant. Without that guarantee, a technical `id` paired with `UNIQUE(tenant_id, code)` usually lowers risk.

## 12. Impact on Relationships and Foreign Keys

If `OrderLine` has PK `(order_id, line_no)` and another table needs to reference **a specific line**, the foreign key generally must include **both components**:

```sql
CREATE TABLE line_adjustments (
    adjustment_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    reason VARCHAR(200) NOT NULL,
    FOREIGN KEY (order_id, line_no)
        REFERENCES order_lines(order_id, line_no)
);
```

Storing only `line_no` is insufficient because multiple orders have line number 1. Storing only `order_id` does not identify a specific line either.

```mermaid
erDiagram
    PURCHASE_ORDERS ||--o{ ORDER_LINES : contains
    ORDER_LINES ||--o{ LINE_ADJUSTMENTS : adjusts
    PURCHASE_ORDERS {
        bigint id PK
    }
    ORDER_LINES {
        bigint order_id PK,FK
        int line_no PK
        string product_code
    }
    LINE_ADJUSTMENTS {
        bigint adjustment_id PK
        bigint order_id FK
        int line_no FK
    }
```

If multiple tables reference `OrderLine`, those two key columns repeat in every child table. With a single PK `order_line_id`, an FK to a line only needs one column. The width and propagation of a composite PK is a factor when choosing a design.

### `@JoinColumns` When Associating to a Composite Key

Example of `LineAdjustment` having its own key and an association to `OrderLine`:

```java
@Entity
@Table(name = "line_adjustments")
public class LineAdjustment {
    @Id
    @Column(name = "adjustment_id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "order_id",
            referencedColumnName = "order_id",
            nullable = false
        ),
        @JoinColumn(
            name = "line_no",
            referencedColumnName = "line_no",
            nullable = false
        )
    })
    private OrderLine orderLine;

    @Column(name = "reason", nullable = false)
    private String reason;
}
```

The example requires importing `jakarta.persistence.*`; `OrderLine` is the `@EmbeddedId` version shown in section 6. `@JoinColumns` lists both FK columns, while `referencedColumnName` points to the target column name, not the Java property name inside `OrderLineId`.

Not every association to an entity with a composite PK strictly requires explicit `@JoinColumns` if the provider can infer them from defaults, but explicit declarations prevent column-name mistakes in complex schemas.

## 13. Indexes and Query Characteristics: Column Order Matters

Primary keys in many databases are backed by a unique index. A composite index has a **column order**, for example:

```sql
PRIMARY KEY (order_id, line_no)
```

In many common B-tree implementations, this index is very useful for:

```sql
WHERE order_id = ?
```

and:

```sql
WHERE order_id = ? AND line_no = ?
```

but is not necessarily as optimal as an `(line_no, ...)` index when queries filter **solely** by:

```sql
WHERE line_no = ?
```

This is commonly referred to as the **leftmost prefix** rule for utilizing multi-column indexes; exact applicability and execution plans depend on the database, statistics, and optimizer. Therefore, choose column order based on FK rules, data distribution, and actual query patterns.

Points to evaluate:

| Concern | Composite PK | Single PK + Composite UNIQUE |
|---|---|---|
| Primary index | Spans multiple columns | Usually a single column |
| Guaranteeing `(order_id, line_no)` uniqueness | Enforced by PK | Enforced by separate UNIQUE |
| FKs from child tables | May require multiple columns | Can reference just `id` |
| Querying all lines of an order | Can leverage PK index starting with `order_id` | Usually needs an `order_id` index or matching composite UNIQUE |
| Storage cost | Multi-column PK, may remove need for a separate ID | Adds an ID column and usually a UNIQUE index |
| Flexibility to change `line_no` | Should not change PK | `line_no` can be updated while still constrained by UNIQUE |

You cannot claim that a composite PK always uses less memory or is always faster: results depend on column widths, number of secondary indexes, how the DBMS stores indexes, number of foreign keys, and workload. For example, some engines embed the primary key into secondary index structures, giving a **wide primary key** a broader ripple effect. Benchmark on a real database when performance is decisive.

## 14. Impact on APIs, DTOs, and Repositories

With a single PK:

```text
GET /order-lines/78231
```

With a composite PK:

```text
GET /orders/9001/lines/2
```

The second route clearly reflects "line 2 belonging to order 9001", fitting well when identity is scoped locally to a parent. Another API might use query parameters:

```text
GET /order-lines?orderId=9001&lineNo=2
```

However, API presentation **does not have to** mirror the database PK. A system can use a technical ID in persistence and still expose `/orders/{orderId}/lines/{lineNo}` if uniqueness and access control are properly enforced.

If you choose a composite PK, decide how it flows across layers:

```java
public record OrderLineKeyDto(Long orderId, Integer lineNo) {}
```

DTOs can clarify payloads; there is no need to pass the entity ID class directly across every service boundary. Repositories accept the ID object, query DTOs/mappers must handle both components, and cache keys or message/event identifiers must stay consistent.

In multi-tenancy, always combine tenant verification from the security context with queries rather than blindly trusting a `tenantId` taken from a URL or client. A composite PK containing a tenant ID helps express data scope, but does not replace authorization.

## 15. Entity Lifecycle and `equals`/`hashCode` Technique

`@EmbeddedId` typically turns the ID object into a **stable value object**. To avoid bugs:

1. Construct the ID only once the required components are known.
2. Do not mutate ID components after persisting or while the entity is managed.
3. Implement `equals`/`hashCode` based on all key components and matching data-type semantics.
4. Avoid comparing entities solely by mutable fields such as name, status, or quantity.

An ID with broken `equals` can cause elusive bugs right inside Java collections:

```java
Set<OrderLineId> keys = new HashSet<>();
keys.add(new OrderLineId(9001L, 1));
keys.add(new OrderLineId(9001L, 2));

System.out.println(keys.size()); // 2
```

If `equals` only compares `orderId`, the snippet above could return `1`, mistaking two distinct lines for one ID.

JPA may use an identity map inside the persistence context to maintain a single managed instance for the same entity type and composite ID. When queries/entities are loaded across different persistence contexts, do not rely on `==` to confirm business identity. For `equals`/`hashCode` on **the entity itself**, proxies and pre-persist ID states also come into play; design them consistently with the chosen identity strategy.

## 16. Composite Keys, Concurrency, and Versioning

A composite PK ensures no two rows share **the same key tuple** in the table; it does not by itself prevent all conflicts when two transactions modify **the same row**.

For instance, two requests simultaneously read `OrderLine(9001, 1)` and change quantity from 2 to 3 or 4. If concurrent updates need to be detected, you can add `@Version` on **the entity**:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

With the database:

```sql
ALTER TABLE order_lines
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

The provider can execute an update filtering on both the ID and the version:

```sql
UPDATE order_lines
SET quantity = ?, version = ?
WHERE order_id = ?
  AND line_no = ?
  AND version = ?;
```

When the updated row count does not match expectations because the version changed, the provider can detect an optimistic locking conflict. **`@Version` is not part of the PK** in this example; it is incremented upon update by the provider while the ID stays stable.

For concurrent writes, you also need to consider transaction isolation, unique constraints, foreign keys, and retry policies. The `PRIMARY KEY(order_id, line_no)` constraint prevents creating the same line twice, whereas checking "line does not exist" with a `SELECT` before insert does not eliminate race conditions; the database constraint handles the final contention case.

## 17. Composite PKs and Auto-Generated Keys

For single-key entities, annotations like `@GeneratedValue(strategy = GenerationType.IDENTITY)` or `SEQUENCE` are commonly used to assign IDs. Because a composite PK has multiple components, **do not expect `@GeneratedValue` to automatically generate the entire key tuple in a portable way**.

For `OrderLineId(orderId, lineNo)`:

- `orderId` usually comes from the parent order.
- `lineNo` can be generated by a local business rule.
- You must ensure two concurrent line-creation requests do not assign duplicate `lineNo` values, such as via locking, a synchronized sequence/counter, or PK constraints with an appropriate retry mechanism.

Taking `MAX(line_no) + 1` and then inserting is usually **unsafe under concurrent requests** without proper serialization or locking. Two transactions can read the same `MAX` and choose the exact same new number.

If assigning `lineNo` is complex, or lines must be created independently before knowing the order, a technical `line_id` may be simpler; `line_no` is then used only for display or as an order-scoped unique key.

### Difference with `@EmbeddedId` Having `@MapsId`

`@MapsId` lets one ID component be derived from a parent association; it **is not synonymous** with automatically generating all remaining components. `lineNo`, `attemptNo`, or `termCode` must still be determined by appropriate logic before writing the entity.

## 18. Schema Changes and Migrations

Once a composite PK is referenced by child tables, changing the number of key components or their data types has a wide blast radius.

For example, a system originally uses:

```sql
PRIMARY KEY (student_id, course_id)
```

Later, students are allowed to retake the same course multiple times. That pair is no longer unique; there are at least two directions:

**Direction A – expand business identity**:

```sql
PRIMARY KEY (student_id, course_id, attempt_no)
```

This makes sense if `attempt_no` is stable and all related systems accept a three-part identifier.

**Direction B – add a technical ID**:

```sql
enrollment_id BIGINT PRIMARY KEY
```

and:

```sql
UNIQUE (student_id, course_id, attempt_no)
```

This is convenient when an enrollment needs to be referenced independently by ID.

In an actual migration, follow a valid sequence:

1. Define the new business rules and how existing records are identified.
2. Check legacy rows for duplicates and relevant `NULL` values.
3. Add or expand key columns, unique constraints, and appropriate indexes.
4. Update all foreign keys, join tables, stored procedures, queries, and integration interfaces using the old key.
5. Update JPA mappings, ID classes, repositories, services, DTOs, and related cache/event flows.
6. Roll out the migration in a backward-compatible order if multiple application versions access the database concurrently during transition.

Changing annotations from `@EmbeddedId` to `@Id Long id` **does not automatically migrate an existing database to the new schema**. In production, manage DDL with controlled migrations (such as Flyway or Liquibase) and verify all affected FKs.

## 19. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| `find` does not locate row even though data exists | ID object is missing/wrong on a component, or mismatched type/unnormalized | Inspect all ID values and `@Column` mappings. |
| Two distinct keys treated as equal in a `Set` | `equals`/`hashCode` on ID class omits a component | Compare all key components completely. |
| Provider reports invalid `@IdClass` mapping | ID class property names or types do not match entity | Align names/types and derived identity rules. |
| Provider reports duplicate column in mapping | Both `@EmbeddedId` and `@ManyToOne` write the FK column | Use `@MapsId` or an intentionally read-only mapping. |
| `persist` fails with duplicate PK | Concurrent requests generate the same key tuple | Let the database enforce uniqueness and design an appropriate duplicate-handling policy. |
| Attempting to change `lineNo` on a managed entity | PK component is used as a mutable display order | Separate position column from identity key or use a single ID. |
| FK cannot reference a specific line | Child table stores only part of the composite PK | Store all FK columns and declare `@JoinColumns`. |
| JPQL query cannot find `orderId` | Using path `l.orderId` with `@EmbeddedId` | Access `l.id.orderId`. |
| Repository `findById` takes wrong type | Repository declares ID type `Long` instead of `OrderLineId` | Declare `JpaRepository<OrderLine, OrderLineId>`. |
| Editing email/code triggers identity conflict | Using mutable natural key as part of PK | Consider a surrogate PK with UNIQUE on the business key. |
| Creating too many redundant indexes | Having a composite PK and adding an identical duplicate index | Review existing indexes and database query plans. |
| Business allows repeating relationship but PK forbids it | `(student_id, course_id)` no longer identifies each enrollment | Add a stable component or introduce `enrollment_id`. |

## 20. Design Exercises: Composite PK or Surrogate PK?

### Scenario A – Cart Line Items

Each cart has at most one line for the same product. Requirement: update quantity without creating another line for the same product.

One option:

```sql
PRIMARY KEY (cart_id, product_id)
```

The key pair describes "this product in this cart". If the app allows multiple product configurations, the same product can appear in multiple lines and this pair is no longer enough. In that case, add `variant_id` or use `cart_line_id` depending on how each line is identified.

### Scenario B – Order Status History

Each status change emits an event. Multiple events can occur within the same second, and events are referenced by external systems.

A dedicated `event_id` is usually more suitable than `(order_id, happened_at)`, unless a mechanism guarantees timestamps are always unique and immutable within an order. `happened_at` is normally just a descriptive attribute indicating when the event occurred.

### Scenario C – User Permissions in a Workspace

Each `(workspace_id, user_id)` has exactly one membership record with `role` and `joined_at`.

A composite PK `(workspace_id, user_id)` is a sensible choice if membership only needs to exist once per pair. If you need historical join/leave records across multiple entries, separate current membership from membership events or assign an ID per join occurrence.

### Scenario D – Per-Tenant Invoice Code

Each tenant has invoice codes `INV-001`, `INV-002`, immutable after issuance. The pair `(tenant_id, invoice_code)` is a meaningful composite key. If an invoice needs a global UUID for partner integration, you can use a UUID as the PK and `UNIQUE(tenant_id, invoice_code)`; both protect tenant-scoped uniqueness if the schema enforces the constraints properly.

### Scenario E – Follower Relationship Between Users

Under the rule that one user can follow another at most once:

```sql
PRIMARY KEY (follower_id, followee_id)
```

is a natural choice for the current-relationship table. If you need to record multiple follow/unfollow events over time, historical records should have their own identity or sequence rather than reusing the pair as the PK for every event.

## 21. Decision Flow Before Declaring a Key

The data-level decision can be outlined as follows:

```mermaid
flowchart TD
    A[Design a table/entity] --> B{Does a single stable column already uniquely identify it?}
    B -->|Yes| C[Prefer single-column PK]
    B -->|No| D{Is there a minimal and stable multi-column combination?}
    D -->|No| E[Add surrogate PK and required business constraints]
    D -->|Yes| F{Is this combination the entity's long-term identity?}
    F -->|No, prone to change| E
    F -->|Yes| G{Do many places need to reference it via a short key?}
    G -->|Yes, significant impact| H[Consider surrogate PK + composite UNIQUE]
    G -->|No or local scope| I[Consider composite PK]
    I --> J[@EmbeddedId or @IdClass in JPA]
    H --> K[Single @Id + @Table uniqueConstraints]
    E --> K
```

Apply these questions:

1. **Is uniqueness real?** Verify against business rules, including future scenarios such as re-enrollment, versioning, and retries.
2. **Is stability real?** If codes, positions, statuses, or timestamps can change, do not use them as identity without assessing the risk.
3. **What is the scope?** Is the key unique system-wide, per tenant, per order, or per parent entity?
4. **Does it need to be referenced elsewhere?** A multi-column PK can complicate foreign keys and APIs.
5. **Does the combination carry domain meaning?** If it is merely a business UNIQUE rule, you can keep a single PK and add a separate constraint.
6. **How will the ORM represent the key?** Once a composite PK is chosen, pick `@EmbeddedId` or `@IdClass`, and `@MapsId` when the key depends on an association's ID.

## 22. Key Takeaways

A multi-column primary key is appropriate when **the value combination itself is the unique, minimal, and stable identity of each record**. Three common categories are **lines with a parent-scoped local ID**, **association entities identified by a pair of relationships**, and **data identified within a tenant's scope**.

In JPA, `@EmbeddedId` encapsulates the key in a value object, `@IdClass` declares `@Id` components directly on the entity, and `@MapsId` links part of a key to the referenced entity's ID. The database remains responsible for enforcing `PRIMARY KEY`, foreign keys, and uniqueness; JPA annotations must reflect the actual schema.

If the business combination **can change**, or if many systems need a single stable ID, **an auto-generated single key combined with a `UNIQUE` constraint on the business columns** is often worth considering. What matters most is choosing the right **data identity** before picking mapping syntax.
