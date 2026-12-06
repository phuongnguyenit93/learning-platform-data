# Testing Identifiers, Composite Keys, and Dependent Lifecycle Relationships

In Hibernate/JPA, many bugs only appear when an entity is bound to a specific identifier, when a primary key spans multiple columns, or when a child entity's lifecycle depends on its parent. A test that merely calls `persist()` and inspects the in-memory object can miss critical flaws: keys generated at the wrong time, two objects with `equals()` inconsistent with the primary key, composite foreign keys pointing to the wrong tenant, cascades not firing as expected, `orphanRemoval` deleting the wrong child, or a transaction rolling back after SQL has executed.

To test properly, identify the **unit of identity**, **ID generation source**, **relationship ownership rules**, **parent/child existence conditions**, and **transaction boundaries**. Tests must check both object state and database rows after flush/commit/rollback, ideally using a fresh persistence context and a production-equivalent DBMS.

This lesson focuses on scenarios involving:

- IDs issued by the database, a sequence, or the application.
- Composite keys with `@EmbeddedId` and `@IdClass`.
- Derived keys from a parent entity via `@MapsId`.
- Composite foreign keys and tenant boundaries.
- `CascadeType`, owning side, `orphanRemoval`, and write/delete ordering.
- Optimistic locking, concurrent updates, and rollbacks.
- Organizing unit/integration tests with JUnit, Spring Data JPA, and Testcontainers.

---

## 1. Start from the Data Model and Invariants

Suppose a purchase order has multiple line items. Each line is identified by the order ID and a line sequence number:

```text
PurchaseOrder
  id
  orderNumber
  status
  version
     |
     +-- OrderLine
           orderId
           lineNumber
           sku
           quantity
```

Model invariants:

1. Each order has a unique `id`.
2. Within the same order, `lineNumber` cannot duplicate.
3. An `OrderLine` always belongs to exactly one `PurchaseOrder`.
4. The `OrderLine` ID is formed from `orderId + lineNumber`.
5. When adding a child, both sides of the Java relationship must stay synchronized.
6. When removing a child from the aggregate, the child is deleted according to the `orphanRemoval` policy.
7. A child pointing to a non-existent parent cannot be created.
8. A failed transaction leaves no partially committed parent/child rows.

These invariants must be verified across multiple layers:

| Layer | What to verify |
| --- | --- |
| Java/domain | Constructors, add/remove child methods, equality |
| ORM mapping | ID strategy, `@MapsId`, owning side, cascade |
| Database | PK, UNIQUE, FK, NOT NULL, CHECK |
| Transaction | Flush, commit, rollback, optimistic locking |
| API/service | Tenant scope, authorization, business errors |
| Operations | Migrations, real DBMS, concurrency |

A good test confirms each invariant at the layer capable of enforcing it. For example, Java validation can raise an early error, yet only a database constraint protects against two concurrent transactions or a non-Hibernate writer.

## 2. Choosing an ID Strategy: Generated, Sequence, or Assigned?

JPA provides common strategies:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
@GeneratedValue(strategy = GenerationType.SEQUENCE)
@GeneratedValue(strategy = GenerationType.TABLE)
@GeneratedValue(strategy = GenerationType.AUTO)
```

Applications can also assign IDs themselves without `@GeneratedValue`.

| Strategy | ID Source | What to test |
| --- | --- | --- |
| `IDENTITY` | DB identity/auto-increment column | INSERT timing, generated key, batching |
| `SEQUENCE` | Database sequence | ID allocation, allocation size, gaps, concurrency |
| `TABLE` | Generator table | Locking/throughput and generator row |
| `AUTO` | Provider selects strategy | Actual strategy chosen by Hibernate/dialect |
| Assigned ID | Application generates ID | Duplicates, format, uniqueness, retries |

Do not write tests assuming a strategy always emits SQL on a specific Java line. ID allocation and INSERT timing can differ across generators, Hibernate versions, and DBMSs.

### 2.1. Testing IDENTITY

Example:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

Test:

```java
@Test
void identityIdIsAvailableAfterFlush() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer = new Customer("An");
        em.persist(customer);
        em.flush();

        assertNotNull(customer.getId());

        Long id = customer.getId();
        tx.commit();

        EntityManager verify = emf.createEntityManager();
        try {
            assertEquals(
                "An",
                verify.find(Customer.class, id).getName()
            );
        } finally {
            verify.close();
        }
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

The main check is that the ID exists after flush and the row is readable after commit. With IDENTITY, Hibernate often must INSERT early to fetch the generated key, yet tests should not treat SQL log ordering as a contract.

### 2.2. Testing SEQUENCE

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "customerSeq"
)
@SequenceGenerator(
    name = "customerSeq",
    sequenceName = "customer_seq",
    allocationSize = 50
)
private Long id;
```

A test can verify:
- ID is assigned after persist per generator/version behavior.
- IDs differ across multiple entities.
- After flush, rows carry the expected IDs.
- Restarting EntityManagerFactory does not cause the generator to reissue used IDs.
- Concurrent transactions never receive the same ID.

Do not assert IDs must be consecutive `1, 2, 3`. Sequence/pooled allocation and rollbacks can leave gaps. **Uniqueness and validity matter more than continuity.**

### 2.3. Testing Assigned IDs

If the application uses UUIDs or business codes:

```java
@Entity
public class ExternalDocument {

    @Id
    private UUID id;

    protected ExternalDocument() {}

    public ExternalDocument(UUID id) {
        this.id = Objects.requireNonNull(id);
    }
}
```

Test:
- Constructor rejects null if the ID is mandatory.
- Two objects using the same ID are blocked by the database.
- Retrying the same request ID does not create a duplicate business record.
- Whether the ID is created before or after the transaction matches the application contract.
- UUID/string normalization is consistent across API, Java, and DB.

## 3. An Allocated ID Does Not Mean the Row Committed

With `SEQUENCE`, Hibernate can fetch the ID before INSERT. With `IDENTITY`, INSERT often executes early to read the generated key. In both cases, the transaction can still roll back.

```text
BEGIN
  allocate ID
  INSERT row
  flush succeeds
ROLLBACK
```

Allocated IDs may never be reused. Tests must distinguish:
- Object has an ID.
- SQL ran.
- Row exists inside the current transaction.
- Row exists after commit in a new transaction.

Do not write tests like:

```java
em.persist(customer);
assertNotNull(customer.getId());
// Concluding customer is durably saved.
```

That only asserts identifier assignment. To prove persistence, flush, commit, and reload through another context/transaction.

## 4. Testing Primary Keys and Unique Constraints in the Database

Suppose `email` must be unique:

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_email UNIQUE (email);
```

A service may check whether an email exists before persisting, yet two transactions can both pass the pre-check and both INSERT. The database constraint is the final safeguard.

Tests should cover two groups:

**Early validation**

```java
assertThrows(
    DuplicateEmailException.class,
    () -> customerService.register("an@example.org")
);
```

**Database integrity**

Create duplicates via two persistence operations or native SQL in a fixture, flush, and confirm a constraint violation per DBMS/exception translation.

After a flush failure, roll back the transaction and close/discard the persistence context. Never keep using an EntityManager that encountered a persistence exception as if it remained healthy.

## 5. What Is a Composite Key?

A composite primary key consists of multiple columns. For example, an enrollment is identified by:

```text
student_id + course_id
```

There is no separate surrogate ID for enrollment; the pair of IDs uniquely identifies one registration relationship.

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

Use composite keys when the components carry natural, stable identifying meaning. Do not choose a composite key merely to save one surrogate ID column; it impacts foreign keys, joins, caches, `equals`/`hashCode`, repository APIs, and index width.

## 6. Two Ways to Map Composite IDs: `@EmbeddedId` and `@IdClass`

| Criterion | `@EmbeddedId` | `@IdClass` |
| --- | --- | --- |
| Where is the key? | Inside an `@Embeddable` object | `@Id` fields sit directly on the entity |
| Accessing ID | `entity.getId().get...()` | `entity.get...()` |
| ID mapping | Centralized in key class | Names and types must match entity attributes |
| Suitable for | Key as a value object | Wanting ID fields directly on entity |
| Risks | Mutable key object | Mismatched name/type mappings easy to get wrong |

Both require correct equality semantics. Do not mix both mapping styles on the same entity.

## 7. Mapping `@EmbeddedId`

Key class:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {

    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {}

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
    }

    public Long getStudentId() { return studentId; }
    public Long getCourseId() { return courseId; }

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

Entity:

```java
@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    protected Enrollment() {}

    public Enrollment(EnrollmentId id, Instant enrolledAt) {
        this.id = Objects.requireNonNull(id);
        this.enrolledAt = Objects.requireNonNull(enrolledAt);
    }

    public EnrollmentId getId() {
        return id;
    }
}
```

Equality test:

```java
@Test
void embeddedIdUsesBothKeyParts() {
    EnrollmentId first = new EnrollmentId(10L, 20L);
    EnrollmentId same = new EnrollmentId(10L, 20L);
    EnrollmentId otherCourse = new EnrollmentId(10L, 21L);

    assertEquals(first, same);
    assertEquals(first.hashCode(), same.hashCode());
    assertNotEquals(first, otherCourse);
}
```

This test requires no database; it checks the value object contract.

### 7.1. `equals()` and `hashCode()` Must Use All Key Components

Bug:

```java
@Override
public boolean equals(Object other) {
    return other instanceof EnrollmentId that
        && Objects.equals(studentId, that.studentId);
}
```

treats enrollments of the same student across two different courses as one ID. Part of the composite key is ignored, causing:
- Sets to drop elements erroneously.
- Maps to overwrite values.
- Cache/entity identity confusion.
- Tests to pass falsely if fixtures lack the same student in multiple courses.

Test each component independently as well as matching pairs.

### 7.2. Key Classes Should Be Immutable Once Used

Mutating an ID field after an entity is managed or placed as a key in a `HashMap`/`HashSet` changes equality/hashCode. This breaks lookups and violates primary key semantics.

Design ID classes without public setters unless necessary. If the ORM needs a no-arg constructor or field access, retain the constructor for persistence while avoiding mutating APIs in the domain.

## 8. Mapping `@IdClass`

Enrollment example:

```java
public class EnrollmentKey implements Serializable {

    private Long studentId;
    private Long courseId;

    public EnrollmentKey() {}

    public EnrollmentKey(Long studentId, Long courseId) {
        this.studentId = studentId;
        this.courseId = courseId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EnrollmentKey that)) return false;
        return Objects.equals(studentId, that.studentId)
            && Objects.equals(courseId, that.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
```

```java
@Entity
@IdClass(EnrollmentKey.class)
@Table(name = "enrollments")
public class Enrollment {

    @Id
    @Column(name = "student_id")
    private Long studentId;

    @Id
    @Column(name = "course_id")
    private Long courseId;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    protected Enrollment() {}
}
```

In `@IdClass`, the names and types of ID attributes in the key class must correspond to the entity's persistent ID attributes per Jakarta Persistence rules. Do not name a key class field `student` if the entity field is `studentId`, or use `Student` in the key class when the entity ID attribute is actually `Long studentId`.

### 8.1. Mapping Errors to Catch Immediately at Bootstrap

- Key class missing no-arg constructor required by provider/spec.
- Missing `equals()`/`hashCode()`.
- Field name/type mismatch with entity.
- An `@Id` component missing `@Column` mapping.
- DB PK order/column names mismatching migration.
- Entity combining `@EmbeddedId` alongside separate `@Id` fields illegally.
- Composite key having a null component at persist time.
- Key field mutated after the entity is persistent.

An integration test booting `EntityManagerFactory` and persisting/reading a real row catches many mapping errors sooner than key-class unit tests alone.

## 9. Testing Composite Keys in Repositories

Spring Data JPA repositories use the entity's ID type:

```java
public interface EnrollmentRepository
        extends JpaRepository<Enrollment, EnrollmentId> {
}
```

Test:

```java
EnrollmentId id = new EnrollmentId(10L, 20L);

Enrollment enrollment = new Enrollment(
    id,
    Instant.parse("2026-01-10T10:00:00Z")
);

repository.saveAndFlush(enrollment);

Enrollment loaded = repository.findById(id).orElseThrow();

assertEquals(id, loaded.getId());
```

With `@IdClass`, the repository ID type is `EnrollmentKey`; accessing the key from the entity differs because ID components live directly on the entity.

Additional tests:
- `findById()` with both components matching.
- Same student, different course.
- Different student, same course.
- Delete by composite key.
- Duplicate pair blocked by database.
- One null component rejected per mapping/constraint.

## 10. Testing Composite Keys Beyond Equality

A key class with valid `equals()` can still fail in production if the database migration declared the wrong PK.

Verify across three layers:

```text
Java EnrollmentId(studentId, courseId)
            |
            v
Hibernate @EmbeddedId / @IdClass
            |
            v
Database PRIMARY KEY(student_id, course_id)
```

Integration tests must prove:
1. Both components are written to the right columns.
2. Reloading reconstructs a key object with exact values.
3. Composite PK prevents duplicate pairs.
4. Foreign keys reference the right column pair/order.
5. Querying by key does not confuse tenants or other entities.

Use `ddl-auto=validate` with Flyway/Liquibase-managed schemas to catch some mapping/schema discrepancies, while still testing constraints with real data.

## 11. Composite Foreign Keys and Tenant Boundaries

A Customer table has key:

```text
(tenant_id, customer_no)
```

Order must reference that exact pair. DDL:

```sql
CREATE TABLE customers (
    tenant_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    PRIMARY KEY (tenant_id, customer_no)
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (tenant_id, customer_no)
        REFERENCES customers(tenant_id, customer_no)
);
```

The composite FK prevents a tenant A order from referencing a tenant B customer solely by matching `customer_no`.

### 11.1. Mapping `@JoinColumns`

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumns({
    @JoinColumn(
        name = "tenant_id",
        referencedColumnName = "tenant_id"
    ),
    @JoinColumn(
        name = "customer_no",
        referencedColumnName = "customer_no"
    )
})
private Customer customer;
```

This mapping pattern applies when the association columns belong to the owning side and are not mapped redundantly with other writable basic attributes. If `tenantId` is also a separate persistent property on `PurchaseOrder`, handle the duplicate column mapping with `insertable=false, updatable=false` on one of the mappings, or pick a single clear column ownership model. Never let two properties both write to the same column.

### 11.2. Testing Tenant Isolation at the Database

Tests should create:
- Tenant 1, Customer#7.
- Tenant 2, Customer#7.
- A tenant 1 Order referencing Tenant 1's Customer#7.
- Attempt inserting a tenant 1 Order referencing the pair `(tenant 2, 7)`.

The database composite FK must reject the mismatched pair. A test only checking `if (customer.tenantId != order.tenantId)` in a service does not prove the DB guards raw SQL or concurrent writes.

## 12. Derived Identity: Child Keys Depending on Parent

An `OrderLine` has composite key `(order_id, line_number)`. `order_id` comes from PurchaseOrder's ID; `line_number` is assigned by the application within the order.

This is **derived identity**: part or all of a dependent entity's identity is derived from its parent.

JPA supports this via `@MapsId`.

Key:

```java
@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Integer lineNumber) {
        this.lineNumber = Objects.requireNonNull(lineNumber);
    }

    public Long getOrderId() { return orderId; }
    public Integer getLineNumber() { return lineNumber; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Child entity:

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

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(
            Integer lineNumber,
            String sku,
            int quantity
    ) {
        this.id = new OrderLineId(lineNumber);
        this.sku = Objects.requireNonNull(sku);
        this.quantity = quantity;
    }

    void attachTo(PurchaseOrder order) {
        this.order = Objects.requireNonNull(order);
    }

    public OrderLineId getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
}
```

Parent:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        line.attachTo(this);
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            // orphanRemoval handles child deletion on flush
        }
    }

    public Long getId() { return id; }
    public List<OrderLine> getLines() { return lines; }
}
```

The snippet focuses on the derived identity relationship; real entities need additional fields, constructors, and imports per schema. `order_id` is mapped via `@MapsId("orderId")`, while `lineNumber` is the application-assigned part of the ID.

### 12.1. Why Use `@MapsId`?

It tells the persistence provider that the `order` association supplies the value for the `orderId` component of the embedded ID. Mapping thereby avoids managing two competing value sources for the same FK/ID column.

Do not map `order_id` simultaneously as a writable scalar property and a writable association without an explicit strategy; when column mappings overlap, configure ownership/`insertable`/`updatable` properly.

## 13. Testing `@MapsId` When Parent Uses a Generated ID

This is the core test for derived identity:

```java
@Test
void childKeyUsesGeneratedParentId() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = new PurchaseOrder();
        order.addLine(new OrderLine(1, "SKU-A", 2));
        order.addLine(new OrderLine(2, "SKU-B", 1));

        em.persist(order);
        em.flush();

        assertNotNull(order.getId());

        for (OrderLine line : order.getLines()) {
            assertEquals(order.getId(), line.getId().getOrderId());
        }

        Long orderId = order.getId();
        tx.commit();

        EntityManager verify = emf.createEntityManager();
        try {
            PurchaseOrder loaded =
                verify.find(PurchaseOrder.class, orderId);

            assertEquals(2, loaded.getLines().size());
            assertEquals(
                orderId,
                loaded.getLines().get(0).getId().getOrderId()
            );
        } finally {
            verify.close();
        }
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

This test confirms:
- The parent is persisted.
- The generated parent ID is populated into the child key.
- The child's composite key holds the exact parent ID.
- The FK/PK are physically saved.
- A fresh persistence context reconstructs the relationship.

With derived identity, do not only assert `line.getOrder() == order` before flush; that is only an in-memory reference, not proof the derived key was saved.

### 13.1. Do Not Put Mutable Keys in a HashSet Before IDs Are Complete

In the example, `orderId` may be null until the parent is persisted. If `OrderLineId.hashCode()` changes after `@MapsId` fills in the parent ID, an `OrderLine` already placed into a `HashSet` under the old hash may become unreachable.

Ways to mitigate:
- Use `List` for children when appropriate.
- Do not mutate keys after an object becomes a key in a hash-based collection.
- Consider assigned parent IDs if the domain permits.
- Design entity equality for generated/derived IDs with explicit lifecycle awareness.

Never arbitrarily hack `equals()` to omit part of a primary key; that produces broken identity semantics.

## 14. `@MapsId` with a Composite-ID Parent

If the parent has an `@EmbeddedId`:

```java
@Embeddable
public class TenantCustomerId implements Serializable {
    private Long tenantId;
    private Long customerNo;
    // constructor, getters, equals, hashCode
}
```

and the child ID includes both parts:

```java
@Embeddable
public class CustomerDocumentId implements Serializable {
    private Long tenantId;
    private Long customerNo;
    private Long documentNo;
    // constructor, getters, equals, hashCode
}
```

Mapping can use:

```java
@EmbeddedId
private CustomerDocumentId id;

@MapsId("customerId")
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumns({
    @JoinColumn(name = "tenant_id", referencedColumnName = "tenant_id"),
    @JoinColumn(name = "customer_no", referencedColumnName = "customer_no")
})
private Customer customer;
```

In this mapping, `CustomerDocumentId` needs an embedded attribute named `customerId` of type `TenantCustomerId`; the string `"customerId"` in `@MapsId` must point directly to that attribute. Nested embedded mappings must configure `@AttributeOverrides`/column names accordingly.

Key points:
- `@MapsId` value is the **attribute name inside the embedded ID**, not the database column name.
- Join columns must match the order and names of referenced columns.
- Composite PK/FK in migrations must match the mappings.
- Test two tenants with the same `customerNo` to catch mixed-up associations.

## 15. Derived Identity Does Not Always Need a Composite PK

If the child has a surrogate ID:

```text
order_lines
  id (PK)
  order_id (FK)
  line_number
  UNIQUE(order_id, line_number)
```

you can keep a simple `id` and add a unique constraint for `(order_id, line_number)`.

Pros:
- Child entity ID does not depend on parent ID.
- Reparenting (if allowed by business rules) is simpler.
- Foreign keys from other tables are shorter.
- Entity equality can be easier to manage with immutable IDs.

Trade-offs:
- Extra surrogate key column.
- Still must enforce uniqueness of line numbers within an order.

Choose derived composite identity when `(parent, local number)` itself is a stable business identity; choose a surrogate ID when the child needs independent identity. Tests should reflect the domain decision, not just one ORM mapping style.

## 16. The Owning Side Determines Which FK Gets Written

Bidirectional mapping:

```java
// Parent
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

// Child
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

`OrderLine.order` is the owning side because it maps the `order_id` FK. `PurchaseOrder.lines` is the inverse side.

Domain methods should update the owning side:

```java
public void addLine(OrderLine line) {
    line.attachTo(this);
    lines.add(line);
}
```

Tests must confirm both:
- Parent collection contains the child.
- Child FK points to the right parent after flush/reload.

If you only add to the inverse collection, the in-memory object graph may look right yet the FK is not written as expected.

## 17. Cascade PERSIST and Parent/Child Save Ordering

`CascadeType.PERSIST` propagates persist operations from parent to child:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

Test:
1. Create a transient parent.
2. Create a transient child.
3. Call `parent.addLine(child)`.
4. Call `em.persist(parent)` only.
5. Flush.
6. Confirm both parent and child rows exist after commit.

Without cascade PERSIST, an unpersisted transient child can cause an unsaved transient association error on flush, depending on mapping/provider. Tests should verify intended behavior rather than adding `CascadeType.ALL` to hide errors.

### 17.1. Cascade Is Not a Foreign Key

JPA/Hibernate cascade governs ORM lifecycle. Database foreign keys protect data integrity in the DB.

- ORM cascade can persist children when the parent is persisted.
- DB FKs do not automatically create children.
- DB `ON DELETE CASCADE` is a database behavior distinct from `CascadeType.REMOVE`.
- Native SQL does not automatically trigger JPA cascades.

Verify both mappings and DDL.

## 18. Distinguishing PERSIST, MERGE, REMOVE, and ALL

| Cascade | Meaning when acting on parent | Required tests |
| --- | --- | --- |
| `PERSIST` | Persist transient children | New parent + new child |
| `MERGE` | Cascade merge state to associated entities | Detached graph |
| `REMOVE` | Cascade remove to children when removing parent | Delete parent |
| `REFRESH` | Refresh children when refreshing parent | DB state changed outside context |
| `DETACH` | Detach children alongside parent | Persistence context lifecycle |
| `ALL` | Includes all cascade types above | Must understand full impact |

Do not use `CascadeType.ALL` by default on every association. On shared references like `Product`, `Customer`, or `Category`, cascade REMOVE can delete an entity shared by many aggregates.

Tests should simulate real parent/child/shared-reference ownership to catch overly broad cascades.

## 19. `orphanRemoval=true`: Child Removed from Aggregate

Mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

When a child is removed from a private-ownership relationship, the provider schedules deletion of the child per orphan-removal semantics at flush.

```java
order.removeLine(line);
em.flush();
```

Tests must:
1. Create parent and two lines, commit.
2. Open a new EntityManager.
3. Remove one line via domain method.
4. Flush/commit.
5. Open another context and confirm the line is deleted.
6. Confirm the remaining line still belongs to the parent.

### 19.1. Orphan Removal Is Not Soft Delete

`orphanRemoval=true` has entity-removal semantics. If the child entity uses Hibernate `@SoftDelete`, the resulting SQL may be a soft delete per the child's mapping. Otherwise, it is normally a physical DELETE. Test against the real Hibernate mapping/DB schema.

Never assume from the word "orphan" that the child is merely marked inactive; verify the child's delete strategy explicitly.

### 19.2. Do Not Reuse a Removed Orphan

JPA orphan removal is meant for privately owned children. Do not remove a child from parent A and immediately attach it to parent B in the same unit of work expecting portable providers to treat it as normal reparenting. If the domain permits transfers, model an explicit move with suitable mapping/cascade rather than relying on `orphanRemoval` to transfer ownership.

## 20. Testing Parent Deletion and Cascade REMOVE

With:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

Test:
- Persist parent and child.
- Commit.
- Remove parent.
- Flush/commit.
- Verify parent and children per cascade rules.
- Verify shared references were not deleted inadvertently.

If parent/child have composite FKs, SQL delete order must respect constraints and ordering. The ORM may emit child deletes before parent delete; database cascades may change SQL shape. Do not assert rigid SQL ordering unless it is a system contract; assert committed state and constraints.

## 21. DB Cascade and ORM Cascade Are Two Separate Paths

DDL:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

can delete children when the parent is DELETEd directly in the database.

`CascadeType.REMOVE` causes Hibernate to issue remove operations for associated entities per ORM mapping.

Important differences:
- Native SQL DELETE can trigger DB cascade without invoking entity callbacks per child.
- Hibernate cascade loads/marks children and fires lifecycle events.
- Soft-deleting a parent via an UPDATE flag does not trigger `ON DELETE CASCADE`.
- DB cascade does not mean Envers receives full child lifecycle events.

Test each path if the system supports both ORM and direct SQL writers.

## 22. Testing NOT NULL and FK When Child Depends on Parent

Schema:

```sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    sku VARCHAR(80) NOT NULL,
    PRIMARY KEY (order_id, line_number),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Test cases:
- Persist child without parent.
- Persist child with transient parent and no cascade PERSIST.
- Persist child with non-existent parent ID via native SQL.
- Set `order_id = null`.
- Delete parent while child still exists without cascade.
- Reassign FK to another parent per domain rules.

Do not only assert Java exceptions in constructors. Flush/DB constraint tests confirm the database enforces invariants even via alternate paths.

## 23. SQL Order Is Not Method Call Order

Example:

```java
em.persist(parent);
em.persist(child);
em.flush();
```

Hibernate manages an ActionQueue and dependency ordering. Final SQL order may not match Java line order, especially with cascades, generated identifiers, secondary tables, and FK dependencies.

Tests should not assume:
- Parent INSERT is always the first SQL statement across every mapping.
- Child DELETE always runs right after one method call.
- Every `persist()` corresponds to an immediate INSERT.

To guarantee a dependency, declare mappings/cascades/FKs properly and test outcomes after flush/commit. Only assert SQL order when the system genuinely depends on it as a contract.

## 24. Flush to Catch Constraint Errors at the Right Boundary

A test:

```java
tx.begin();
em.persist(parent);
em.persist(child);
em.flush();
```

Flushing emits SQL and catches many mapping/constraint errors before the test proceeds. However:
- Deferred constraints may only fail at commit.
- The transaction can still roll back after flush.
- After a persistence exception, roll back and discard the EntityManager.
- Do not assert "flush passed = commit passed."

For non-deferred DB constraints, flush is usually the right place to confirm uniqueness/FK failures occur. Test commit separately when deferred semantics matter.

## 25. Composite Keys and Child Equality in Collections

If `OrderLine` uses `@EmbeddedId`, `equals()`/`hashCode()` on the entity requires care because:
- The ID may be incomplete before persist when using `@MapsId`.
- Proxy subclasses can affect `getClass()` comparisons.
- Lazy associations must not be accessed inside equality.
- Hash codes based on mutable IDs can change during the lifecycle.

One option is using a `List` and managing children by domain identity (`lineNumber`) inside the parent, instead of placing entities with generated/derived IDs into a `HashSet` before the key is finalized.

If using a `Set`, define equality deliberately and test:
- Two transient children.
- Two managed children with the same ID.
- Entity proxy and loaded entity.
- Hash lookups before/after persist.
- Detached/merged instances.

Do not copy a one-size-fits-all `equals()` implementation across every entity; entity identity has different semantics from value object IDs.

## 26. Testing Duplicate Composite Keys and Transaction Rollback

Duplicate pair test example:

```java
@Test
void duplicateEnrollmentKeyIsRejectedByDatabase() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        em.persist(new Enrollment(
            new EnrollmentId(10L, 20L), Instant.now()
        ));
        em.flush();

        em.persist(new Enrollment(
            new EnrollmentId(10L, 20L), Instant.now()
        ));

        assertThrows(RuntimeException.class, em::flush);
        tx.rollback();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

In production-quality tests, catch specific exceptions per Hibernate/Spring/DBMS, and isolate duplicate insertion into its own test. After a flush error, do not continue operating on the same persistence context; roll back and close it.

Duplicates can also be tested via native SQL in a separate transaction to confirm DB constraints, avoiding reliance on ID generator ordering.

## 27. `@MapsId` and Changing Parent

Because the child ID contains `orderId`, changing `OrderLine.order` from Order A to Order B also means **changing the primary key**.

A persistent entity's primary key must not be mutated like an ordinary field. If the domain requires moving a line to another order:
- Delete the old child and create a new child under the new parent.
- Or use a surrogate child ID and update only the FK if reparenting is permitted.
- Or use a new assignment/version model instead of mutating identity.

Tests should confirm behavior when attempting to change parent:
- The application rejects it.
- Or the workflow creates a new entity/deletes the old entity.
- Never allow a managed entity's primary key to change mid-transaction.

## 28. Testing Independent Child Lifecycles vs. Dependent Children

Not every `@OneToMany` relationship has the same ownership model.

| Child type | Can exist independently? | Parent remove | `orphanRemoval` |
| --- | --- | --- | --- |
| `OrderLine` owned exclusively by Order | Usually no | Usually removed with parent | Usually suitable |
| `Comment` shared across contexts | Possibly yes | Should not delete arbitrarily | Usually no |
| `Product` reference | Yes | Never delete Product when Order deletes | No |
| `Membership` entity (`UserRole`) | Membership itself is the relation | Can remove membership | May be suitable |
| `Attachment` record | Depends on retention/file policy | Needs dedicated workflow | Not by default |

Tests must model real use cases, especially shared references and children with independent retention.

## 29. Optimistic Locking on Parent and Child

Entity with:

```java
@Version
private long version;
```

Hibernate uses the version to detect concurrent updates for that entity. If both parent and child have `@Version`, each entity tracks its own version.

Example:
- T1 loads Order version 4.
- T2 loads Order version 4.
- T1 updates and commits version 5.
- T2 updates with version 4.
- T2 hits an optimistic locking failure on flush/commit.

### 29.1. Does Modifying a Collection Always Increment Parent Version?

Do not assume every collection change bumps the parent's version the same way across all mappings/providers. Version behavior depends on collection ownership, dirty state, and mapping semantics. If the domain requires the parent aggregate version to change whenever a child changes, explicitly design and test that mapping/aggregate update.

One option is explicitly updating a parent aggregate version/state field inside domain methods, or choosing an appropriate locking strategy. Do not extrapolate from one isolated test that every child mutation bumps the parent version.

## 30. Testing Concurrent Updates with Two EntityManagers

Pseudo-flow:

```text
T1: load Order#100, version=4
T2: load Order#100, version=4
T1: change status, flush, commit -> version=5
T2: change status, flush/commit -> optimistic lock failure
```

In tests:
- Use two separate EntityManagers/connections.
- Never share the same persistence context across both transactions.
- Synchronize reads before updates with latches/barriers when using threads.
- Verify one transaction succeeds and the other fails.
- Open a fresh context to read the final committed state.

Do not just assert the exception class; inspect the final row/version to prove no lost update occurred.

## 31. Cascade and Rollback Must Be Tested Together

Example:
1. Create parent and two children.
2. Persist parent with cascade PERSIST.
3. Flush so SQL executes.
4. Throw an exception and roll back.
5. Open a new EntityManager.
6. Confirm neither the parent nor either child exists.

Testing rollback only before flush does not prove the database can undo executed SQL.

With `REQUIRES_NEW` or child services using separate transactions, outcomes can differ. Tests must verify the exact propagation contract.

## 32. Transactional Tests in Spring Often Auto-Rollback

`@DataJpaTest` and Spring test transactions normally run each test in a transaction that rolls back after the test by default.

Example:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void savesOrder() {
        PurchaseOrder order = new PurchaseOrder();
        entityManager.persistAndFlush(order);

        assertNotNull(order.getId());
    }
}
```

This test is useful for mappings and flush, but does not prove commit occurred.

When verifying commits:
- Use `TestTransaction.flagForCommit()` and `TestTransaction.end()` where appropriate.
- Or run a test without a test-managed transaction and use `TransactionTemplate`.
- Open a new transaction/persistence context to verify.
- Ensure test data is cleaned up.

Do not disable rollback across the entire test suite just for one test to observe commits.

## 33. `TestEntityManager` vs. a Fresh `EntityManager`

Spring Boot's `TestEntityManager` provides convenient `persist`, `flush`, `clear`, `find`, and `remove` helpers for `@DataJpaTest`.

Example:

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder loaded =
    entityManager.find(PurchaseOrder.class, order.getId());
```

`clear()` detaches entities in the same Persistence Context, ensuring `find` does not simply return the already-managed object.

However, `clear()` **does not commit the transaction** and does not open a new physical connection. To verify transaction visibility or commit/rollback, open another context/transaction.

## 34. Testing Database Constraints Instead of Only Mocking Repositories

A unit test:

```java
when(repository.save(any())).thenReturn(order);
```

cannot verify:
- Real composite primary keys.
- Real FKs.
- Unique constraints.
- Generated key timing.
- SQL ordering.
- Cascade/orphan removal.
- Deferred constraints.
- DB dialect behavior.

Mocking repositories is helpful for service orchestration, yet mapping and relational invariants need DB integration tests.

A valuable repository test runs real Hibernate, real schema, and real transactions.

## 35. Testcontainers with PostgreSQL

If production uses PostgreSQL, a Testcontainers configuration:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class CompositeIdentityIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.jpa.hibernate.ddl-auto", () -> "validate");
        registry.add("spring.flyway.enabled", () -> "true");
    }
}
```

This is a test skeleton; you need imports, JUnit 5/Testcontainers/Spring Boot dependencies, migration files, and the project's entity mappings.

Testcontainers helps verify:
- Composite PK/FK on the exact DBMS.
- Sequence/identity behavior.
- Unique violations and SQLSTATE.
- `ON DELETE` semantics.
- Transaction isolation and locking.
- Migrations compatible with Hibernate `ddl-auto=validate`.

Do not use H2 to conclude PostgreSQL composite indexes, sequence pooling, deferred constraints, or locking behave identically.

## 36. Migrations Are Part of Identity Testing

A valid entity mapping paired with a migration creating the wrong PK is still a production bug.

CI should:
1. Start an empty DB.
2. Run Flyway/Liquibase migrations from scratch.
3. Bootstrap EntityManagerFactory with `ddl-auto=validate`.
4. Persist/read entities with single IDs.
5. Persist/read entities with composite IDs.
6. Check FK/unique constraints.
7. Run cascade/orphanRemoval tests.
8. Run rollback/concurrency tests.
9. Optionally upgrade from an older schema version to verify the migration path.

Do not let Hibernate `create`/`update` generate the schema in tests and conclude production migrations are right; tests must run the exact migration scripts deployed.

## 37. Property-Based Tests for Composite Keys

Composite IDs often have more equality edge cases than one fixed example covers.

You can generate random `(studentId, courseId)` pairs and confirm:

- Two keys with equal components are equal.
- Changing one component makes them unequal.
- `equals()` is reflexive, symmetric, and transitive.
- Equal keys have equal hashCodes.
- HashMap lookups with an equivalent instance succeed.
- Serialization/deserialization (if used by the app) preserves equality.

Pseudocode example with a property-based testing library:

```java
@Property
void equalKeysHaveEqualHashCode(
        @ForAll long studentId,
        @ForAll long courseId
) {
    EnrollmentId a =
        new EnrollmentId(studentId, courseId);
    EnrollmentId b =
        new EnrollmentId(studentId, courseId);

    assertEquals(a, b);
    assertEquals(a.hashCode(), b.hashCode());
}
```

Annotation names and dependencies depend on the chosen library. Property-based tests complement integration tests; they do not replace database constraint tests.

## 38. Testing Lifecycle Ordering and Callbacks

A test observer or JPA lifecycle listener can record:
- `@PrePersist`
- `@PostPersist`
- `@PreRemove`
- `@PostRemove`
- Flush/commit boundaries in the service/test harness.

However, avoid hard-coding internal Hibernate callback ordering beyond the Jakarta Persistence contract or version-specific behavior the application truly relies on.

Questions to verify:
- Does cascade PERSIST emit child SQL before/after parent SQL?
- At which callback is a generated ID present?
- Does `@PreRemove` run for children during ORM cascade REMOVE?
- Does DB `ON DELETE CASCADE` invoke child callbacks? No, because the DB does not call Java lifecycle hooks.
- Does rollback undo external side effects of callbacks? No.

If a listener emits metrics/emails, rollback tests must confirm side effects are not mistaken for committed state.

## 39. Composite Foreign Keys and Preventing Cross-Tenant References

An integration test should:
1. Create Customer `(tenant=1, customerNo=7)`.
2. Create Customer `(tenant=2, customerNo=7)`.
3. Create a tenant 1 Order referencing `(1,7)`.
4. Attempt creating a tenant 1 Order referencing `(2,7)`.
5. Flush.
6. Confirm the DB rejects the FK, or the service rejects earlier while the DB still guards the raw SQL path.

If only a `customer_no` FK exists without `tenant_id`, the DB can permit cross-tenant links when customer numbers collide. Test fixtures with colliding IDs across tenants are ideal for exposing missing composite FK components.

## 40. Dependent Lifecycle When Parent Is Deleted

Choose one explicit policy:
- Child is deleted alongside parent.
- Child is soft-deleted alongside parent.
- Child is kept but no longer accessed through parent.
- Parent cannot be deleted while children exist.
- Child is transferred to another owner before parent deletion.

Tests must prove the chosen policy. For instance, with `orphanRemoval=true`, remove the parent and verify child rows after commit. With DB `ON DELETE RESTRICT`, attempt deleting the parent via native SQL while children exist and confirm the DB blocks it.

Do not assume `CascadeType.REMOVE` and `ON DELETE CASCADE` behave identically for Envers, callbacks, or native SQL.

## 41. Testing Reparenting and Identity Limits

If a child has a surrogate ID and the domain allows changing parents:
- Load child.
- Change owning-side reference.
- Flush/commit.
- Check new FK.
- Check old and new collections after reload.
- Check optimistic locking.

If a child uses a derived `@MapsId`, the parent ID is part of the PK. Reparenting means changing identity, which should usually be modeled as delete/create or prohibited.

Tests must assert the business rule, not just that SQL UPDATE executed.

## 42. Testing Aggregate Operation Ordering

Domain methods should keep both sides of an association consistent:

```java
public void addLine(OrderLine line) {
    Objects.requireNonNull(line);

    if (line.getOrder() != null && line.getOrder() != this) {
        throw new IllegalStateException(
            "Line already belongs to another order"
        );
    }

    line.attachTo(this);
    lines.add(line);
}
```

```java
public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.detachFrom(this);
    }
}
```

Unit tests need no DB to check:
- Does adding the same child twice create duplicates?
- Does removing a child outside the aggregate do nothing?
- Is reparenting allowed?
- Can a removed child be re-added?
- Is line number unique within the parent?

Integration tests then verify mappings persist the exact invariants verified in the domain.

## 43. Testing Duplicate Line Numbers Under Concurrency

A Java check:

```java
if (lines.stream().anyMatch(
        line -> line.getLineNumber() == nextNumber
)) {
    throw new DuplicateLineNumberException();
}
```

is insufficient when two transactions concurrently add the same `lineNumber`.

The database needs:

```sql
PRIMARY KEY (order_id, line_number)
```

or:

```sql
UNIQUE (order_id, line_number)
```

Concurrency test:
1. T1 and T2 read parent state together.
2. Both add line number 3.
3. Both flush/commit.
4. One transaction succeeds; the other hits a constraint/optimistic conflict.
5. The DB contains only one line number 3.

Use two EntityManagers and a synchronization barrier to force the race deliberately. Never run a single-transaction test and conclude concurrency is protected.

## 44. Testing Delete/Restore and Lifecycle State

If child/parent have soft delete or statuses:
- Does soft-deleting the parent hide children per policy?
- Does restoring the parent restore independently deleted children?
- Do unique keys conflict on restore?
- Are child FKs preserved?
- Does Envers audit state per Hibernate lifecycle?
- Do native bulk updates bypass callbacks?

This is a different test matrix from physical delete. Do not assume `orphanRemoval` sets a soft-delete marker unless child mappings support it and integration tests verify it.

## 45. Testing Queries by Composite ID and Association

Queries to test:
- `findById(embeddedId)`.
- Derived query on one component.
- Join via composite FK.
- Pagination/count with composite keys.
- Tenant scope.
- Delete/exists.
- Native SQL queries with all columns.

Example:

```java
List<Enrollment> findByIdStudentId(Long studentId);
```

Spring Data property paths for embedded IDs can depend on naming/entity model; write an explicit query when needed:

```java
@Query("""
    select e
    from Enrollment e
    where e.id.studentId = :studentId
    """)
List<Enrollment> findForStudent(Long studentId);
```

Test both JPQL and raw SQL queries if the application uses both.

## 46. Common Pitfalls and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| ID null after persist | Generator/flush timing or bad mapping | Check ID strategy, flush, and SQL |
| ID exists yet row missing | Transaction rolled back | Verify in a new EntityManager after commit |
| Sequence has gaps | Allocation, rollback, or concurrency | Do not require consecutive IDs |
| Keys for different courses equal | `equals()` omitted a component | Include all PK fields |
| HashSet misses child after persist | Hash code changed when derived ID completed | Avoid mutable keys in hash collections |
| `@IdClass` bootstrap error | Key class name/type mismatch | Match entity attributes and ID class |
| Duplicate composite row written | Missing DB PK/unique migration | Add real constraint and test |
| Composite FK links wrong tenant | Missing tenant column in FK | Use complete composite FK |
| Transient child causes flush error | Missing cascade PERSIST or unpersisted child | Design cascades explicitly |
| Parent collection has child yet FK null | Only inverse side updated | Update owning side |
| Removing child does not delete row | Wrong `orphanRemoval`/owning side | Check mapping and flush |
| Deleting parent leaves children | Missing ORM cascade or DB cascade | Choose one explicit lifecycle policy |
| DB cascade deletes child yet callback skipped | DB handles cascade directly | Do not rely on ORM callbacks for raw DB actions |
| `@MapsId` key not populated | Wrong attribute name or join mapping | Verify `@MapsId` points to exact ID attribute |
| Reparenting causes PK error | Parent ID is part of derived identity | Do not mutate PK; delete/create or use surrogate ID |
| Duplicate line number under concurrency | Java-only check | Composite PK/UNIQUE in DB |
| Test passes yet production fails | H2 differs from DBMS | Testcontainers matching DB |
| Flush passes, commit fails | Deferred constraints/transaction error | Test commit boundary |
| Data missing after test method | Default test transaction rollback | Really commit and verify in new context |
| Optimistic lock misses conflict | Missing `@Version` or native SQL omits version predicate | Add version semantics and concurrency test |
| Callback order test flaky | Relies on non-portable internal ordering | Assert required contract, pin versions |
| `clear()` does not prove commit | Still same transaction | Use new transaction/real commit |
| Child stale in L1 | Persistence Context cached entity | Clear/close and reload |
| Parent version unchanged when child changes | Collection semantics/mapping | Define aggregate version contract |
| Repeated test hits duplicate key | Unisolated fixture data | Transaction cleanup/schema reset/unique test IDs |

## 47. Design Workflow for Testing IDs and Dependent Relationships

**Step 1 — Identify identity.** Is the ID generated, assigned, composite, or derived from parent?

**Step 2 — Check key class.** Constructor, component nullability, `equals`/`hashCode`, immutability.

**Step 3 — Check mapping.** `@EmbeddedId`/`@IdClass`, `@MapsId`, `@JoinColumns`, owning side.

**Step 4 — Check schema.** PK, unique, FK, NOT NULL, composite indexes, and migrations.

**Step 5 — Test basic persistence.** Persist, flush, commit, reload in a new context.

**Step 6 — Test duplicates and invalid references.** Rely on database constraints, not just service pre-checks.

**Step 7 — Test cascades.** PERSIST, MERGE, REMOVE matching ownership.

**Step 8 — Test orphanRemoval.** Remove child, reload, check child state and parent collection.

**Step 9 — Test derived identity.** Parent generated ID populates child key and FK.

**Step 10 — Test transaction failures.** Flush then roll back; confirm no parent/child committed.

**Step 11 — Test concurrency.** Two EntityManagers, unique collisions, and optimistic locking.

**Step 12 — Test tenant isolation.** Same business key in two tenants with composite FK blocking cross-links.

**Step 13 — Test real DBMS.** Testcontainers with production migrations.

**Step 14 — Test non-ORM paths.** Native SQL, DB cascades, and batch operations if supported.

## 48. Scenario Exercises

### Exercise 1 — Generated ID

After `em.persist(customer)`, the ID is non-null. Can you conclude the row committed?

**Answer:** No. The ID may be assigned before or during INSERT; the transaction can still roll back.

### Exercise 2 — Sequence Gaps

A test expects IDs `1, 2, 3`, yet after a rollback the next ID is `52`. Is this a bug?

**Answer:** Not necessarily. Sequence allocation/rollbacks can create gaps. Only require uniqueness and generator correctness.

### Exercise 3 — Composite Equality

Two Enrollments share `studentId` yet have different `courseId`. `equals()` returns true. Where is the bug?

**Answer:** The key class omitted a primary key component in `equals`/`hashCode`.

### Exercise 4 — EmbeddedId

An entity uses `@EmbeddedId`, yet the key class lacks `equals`/`hashCode`. Risk?

**Answer:** Entity identity in Java collections/repositories/caches can break; the composite ID mapping lacks valid value semantics.

### Exercise 5 — IdClass

An entity has `studentId` and `courseId`, yet `EnrollmentKey` uses `student` and `course`. What is the issue?

**Answer:** ID attribute names/types do not match entity mapping; bootstrap/persistence may fail.

### Exercise 6 — Derived Identity

OrderLine ID is `(orderId, lineNumber)`. Parent ID is generated on persist. Which annotation indicates the association provides part of the ID?

**Answer:** `@MapsId("orderId")` on the association to the parent.

### Exercise 7 — Parent ID in HashSet

An OrderLine is put into a HashSet before `orderId` is assigned; `hashCode` uses both ID fields. After persist, lookup fails. Why?

**Answer:** The hash code changed when the derived ID completed, leaving the element in the old bucket.

### Exercise 8 — Owning Side

`order.getLines().add(line)` without setting `line.order`. Why might the FK not be written?

**Answer:** The child's `ManyToOne` is the owning side; the inverse collection does not control the FK.

### Exercise 9 — Cascade PERSIST

Persisting a parent with a transient child, without cascade PERSIST and without persisting the child separately. What happens on flush?

**Answer:** Hibernate may report a transient object/unsaved association error; configure cascade or persist the child.

### Exercise 10 — Orphan Removal

Removing a child from a collection with `orphanRemoval=true` and committing. What must be verified?

**Answer:** The child row is removed per mapping, remaining children still belong to the parent, and the collection reloads accurately.

### Exercise 11 — Shared References

Order has `ManyToOne Product`; deleting parent cascades REMOVE to Product. Risk?

**Answer:** It can delete a Product shared by many orders. Never cascade REMOVE onto shared references casually.

### Exercise 12 — DB Cascade

DB `ON DELETE CASCADE` deletes children when native SQL deletes the parent. Does `@PreRemove` run for each child?

**Answer:** No. Database cascades do not invoke Hibernate's Java lifecycle callbacks.

### Exercise 13 — Composite Tenant FK

Two tenants both have `customerNo=7`. The FK only references `customer_no`. Does it protect the tenant boundary?

**Answer:** No. The FK must include both `tenant_id` and `customer_no`.

### Exercise 14 — Duplicate Line Numbers

Two transactions both add line 3. Both pass the service pre-check. What is the final guard?

**Answer:** Composite PK or UNIQUE `(order_id, line_number)` in the database; one transaction will be rejected.

### Exercise 15 — Reparenting Derived ID

OrderLine ID includes `orderId`. Can a line be moved to another Order via a setter?

**Answer:** Do not change a persistent entity's primary key. Use delete/create or design a surrogate ID if reparenting is a use case.

### Exercise 16 — Flush and Rollback

Parent/child flushed, then the transaction rolls back. Will a new context find the rows?

**Answer:** No if rollback succeeded; SQL executed yet did not commit.

### Exercise 17 — Spring Test Rollback

`@DataJpaTest` `persistAndFlush` passes, yet after the test the DB has no row. Is Hibernate broken?

**Answer:** Not necessarily. Test transactions usually roll back after each test.

### Exercise 18 — Optimistic Lock

Two EntityManagers read the same version; one update commits, the second fails. Which annotation enables this?

**Answer:** `@Version`, combined with a version-checked update predicate.

### Exercise 19 — Parent Version

A child collection changes yet parent version does not increment as expected. Should you assume Hibernate always bumps the parent version?

**Answer:** No. Define the aggregate version contract and test per mapping/version; updating parent state explicitly may be required.

### Exercise 20 — H2 vs. PostgreSQL

Composite FK and sequence tests pass on H2 yet fail on PostgreSQL. Action?

**Answer:** Run integration tests on PostgreSQL Testcontainers with production migrations and real mappings.

## 49. Official References

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): primary keys, composite key classes, `@EmbeddedId`, `@IdClass`, derived identities, `@MapsId`, relationship ownership, cascades, and orphan removal.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/orm/7.2/userguide/html_single/#identifiers): generated identifiers, sequences, identity, and custom generators.
- [Hibernate ORM User Guide — Composite identifiers](https://docs.hibernate.org/orm/7.2/userguide/html_single/#identifiers-composite): composite key mappings and provider-specific considerations.
- [Hibernate ORM User Guide — Associations](https://docs.hibernate.org/orm/7.2/userguide/html_single/#associations): owning/inverse sides, one-to-many, many-to-one, one-to-one, many-to-many.
- [Hibernate ORM User Guide — Cascading](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc-cascade): cascade operations, orphan removal, and lifecycle.
- [Hibernate ORM User Guide — Transactions and concurrency](https://docs.hibernate.org/orm/7.2/userguide/html_single/#transactions): transaction boundaries, optimistic locking, and versioning.
- [Hibernate ORM Javadocs — `MapsId`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/mapsid): mapping derived identity.
- [Jakarta Persistence Javadocs — `EmbeddedId`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/embeddedid): embedded primary key.
- [Jakarta Persistence Javadocs — `IdClass`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/idclass): composite ID class.
- [Jakarta Persistence Javadocs — `Version`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/version): optimistic locking version attribute.
- [Spring Data JPA Reference — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): `save`, `persist`, `merge`, and new-state entity detection.
- [Spring Framework Testing — TestContext transaction management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): transactional tests, rollback, and commit controls.
- [Testcontainers Java — PostgreSQL module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL integration tests.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary key, unique, foreign key, composite constraints, and referential integrity.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot visibility and concurrent transactions.

**Version note:** Examples use modern Jakarta Persistence and Hibernate. Generated ID timing, composite mapping details, SQL ordering, cascade implementation, and TestEntityManager/Spring transaction behavior depend on Hibernate, Spring Data, JDBC driver, and DBMS versions. Composite key classes must satisfy the Jakarta Persistence contract in use; derived-identity mappings must be tested against real schemas. SQL DDL/constraint behavior in examples must be adapted for DBMSs other than PostgreSQL.

## Conclusion

Testing identifiers and dependent relationships must go beyond checking that an object received an ID. For generated IDs, distinguish allocation timing, flush, and commit. For composite IDs, verify all key components, equality, database primary keys, and foreign keys. For derived identities, check that `@MapsId` actually pulls the right ID from the parent and disallow mutating primary keys during the entity lifecycle.

For parent-child relationships, tests must faithfully reflect owning sides, cascades, `orphanRemoval`, shared references, and database constraints. Verify both sides of the object graph after reload, committed state in a fresh transaction, and rollbacks after SQL has flushed. Under concurrency, use multiple EntityManagers/transactions and rely on `@Version` and UNIQUE/FK constraints to prove the database prevents lost updates and invalid links.

Finally, run integration tests against a production-equivalent DBMS with real migrations. A mapping can look right in Java and pass on H2 while still failing on composite FKs, sequences, constraints, or transaction behavior in the deployed database.
