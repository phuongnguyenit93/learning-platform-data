# Modifying Only the Non-Owning Side of an Association and Expecting Foreign Keys to Update

In a JPA/Hibernate bidirectional relationship, two objects can reference each other in Java, yet **only one side owns writing the relationship to the database**. With the common `@OneToMany(mappedBy = "order")` and `@ManyToOne` mapping, the child's `@ManyToOne` side is usually the owning side because it maps the foreign key column. The `order.lines` collection is the inverse side: it enables navigation from parent to children, but by itself does not determine the `order_id` value persisted.

A frequent mistake:

```java
order.getLines().add(line);
```

Seeing `line` inside `order`'s collection, a developer expects Hibernate to update `order_lines.order_id` automatically. Yet if `line.getOrder()` still points to the old parent or remains `null`, the owning side has not changed. Hibernate may skip the required `UPDATE`, or INSERT the child with an incorrect FK that the database rejects.

The reverse direction also needs care: calling only `line.setOrder(order)` may update the foreign key, while the `order.getLines()` collection sitting in the Persistence Context still does not reflect the change. Therefore, for bidirectional relationships, domain methods should update both Java sides simultaneously; the owning side is what determines the relationship persisted to the DB.

This lesson explains how to identify owning vs. inverse sides for `@OneToMany`, `@ManyToOne`, `@OneToOne`, `@ManyToMany`, and join-table variants; how to write helper methods; the differences between ownership, cascade, and `orphanRemoval`; the impact of `merge`, flush, and the persistence context; and how to write tests proving the foreign key actually changed.

---

## 1. Distinguishing Object References from Database Relationships

Suppose the schema is:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
);
```

In the database, the relationship is represented by a value:

```text
order_lines.order_id -> purchase_orders.id
```

In Java, it can be represented bidirectionally:

```text
PurchaseOrder.lines  ----> OrderLine
PurchaseOrder        <---- OrderLine.order
```

Two Java references do not automatically translate into two SQL commands. Hibernate inspects the mapping to determine which property writes the FK or join table.

Three states must be separated:

1. **Java object graph:** which objects fields and collections currently point to in memory.
2. **Persistence Context:** what state Hibernate is tracking for managed entities.
3. **Database state:** what values the FK/join-table rows actually hold after SQL executes and the transaction commits.

An object graph that looks right does not prove the database relationship changed. Conversely, a changed database relationship does not guarantee every already-managed collection is immediately synchronized.

## 2. What Is the Owning Side?

The **owning side** is the side of an association mapping that JPA uses to determine relationship changes to persist to the database. Depending on the relationship type, this side usually declares `@JoinColumn` or `@JoinTable`.

The **inverse side** is the side that points back to the owning side via `mappedBy`. It provides navigation in the object model, but does not own updating the FK/join table.

Bidirectional one-to-many example:

```java
// Parent
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();

// Child
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

Here:
- `OrderLine.order` is the owning side.
- `PurchaseOrder.lines` is the inverse side.
- `mappedBy = "order"` points to the **Java attribute name** `order` on `OrderLine`.
- `mappedBy` is not the SQL column name `order_id`.

When changing an `OrderLine`'s parent, `OrderLine.order` must be updated so Hibernate knows to write the new `order_id`.

### 2.1. Rule of Thumb

For common bidirectional mappings:

| Association | Typical owning side | Inverse side |
| --- | --- | --- |
| `@ManyToOne` / `@OneToMany` | `@ManyToOne` | `@OneToMany(mappedBy=...)` |
| `@OneToOne` | Side declaring FK `@JoinColumn` | Side with `mappedBy` |
| `@ManyToMany` | Side declaring `@JoinTable` or without `mappedBy` | Side with `mappedBy` |

This rule applies to these specific mappings. Do not conclude that every `@OneToMany` is an inverse side: a unidirectional `@OneToMany` can own the relationship via `@JoinColumn` or `@JoinTable`. A later section covers this exception explicitly.

## 3. Classic Mistake: Adding the Child Only to the Inverse Collection

Mapping:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    public PurchaseOrder getOrder() {
        return order;
    }

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

Buggy code:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
OrderLine line = em.find(OrderLine.class, lineId);

order.getLines().add(line);

em.flush();
```

If `line.order` still points to another parent, Hibernate sees that the owning side has not changed. The inverse collection changed in Java, yet the FK in `order_lines` still follows `line.order`.

If a new child has `order == null`, adding it to the inverse collection does not populate `order_id`. Depending on schema/mapping, the INSERT may send `NULL` and be rejected by `NOT NULL`/FK constraints.

### 3.1. What Actually Happens?

Suppose initially:

```text
Order A (id=10)
Order B (id=20)

Line X (id=100, order_id=10)
```

Code only runs:

```java
orderB.getLines().add(lineX);
```

The object graph looks like:

```text
Order A.lines: [Line X]  // may still hold X if not removed
Order B.lines: [Line X]
Line X.order: Order A
```

The mapping still indicates `Line X.order = Order A`, so the FK stays `10`.

Even if the code also removes `Line X` from collection A without changing `Line X.order`, the owning side still points to A. The collection does not write the FK on behalf of the child.

## 4. Updating Only the Owning Side Can Leave the Object Graph Inconsistent

The following updates the FK:

```java
line.setOrder(orderB);
em.flush();
```

Because `line.order` is the owning side, Hibernate can emit:

```sql
UPDATE order_lines
SET order_id = 20
WHERE id = 100;
```

However, if `orderA.lines` and `orderB.lines` were loaded earlier in the same Persistence Context:
- `orderA.lines` may still contain `line`.
- `orderB.lines` may not contain `line` yet.
- `line.order` points to `orderB`.

The database may be right after flush, while both Java collections are stale.

That is why both sides should be updated via a domain business method. **The owning side drives SQL; the helper method keeps the object graph consistent.**

## 5. Helper Methods for Bidirectional `@OneToMany` / `@ManyToOne`

Parent:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");

        PurchaseOrder currentOrder = line.getOrder();

        if (currentOrder != null && currentOrder != this) {
            throw new IllegalStateException(
                "Line already belongs to another order"
            );
        }

        if (!lines.contains(line)) {
            lines.add(line);
        }

        line.assignOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.assignOrder(null);
        }
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public Long getId() {
        return id;
    }
}
```

Child:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    private String sku;

    protected OrderLine() {}

    public OrderLine(String sku) {
        this.sku = Objects.requireNonNull(sku);
    }

    PurchaseOrder getOrder() {
        return order;
    }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() {
        return id;
    }
}
```

Key points:
- `addLine()` adds to the collection and sets the owning side.
- `removeLine()` removes from the collection and clears the in-memory reference.
- The owning side's setter/assign method should have restricted visibility so code outside the aggregate cannot arbitrarily desynchronize the two sides.
- `getLines()` prevents callers from mutating the collection directly.
- `orphanRemoval=true` can delete the child when removed from the owning relationship; this is separate semantics, not a requirement for FK updates to work.

The example requires imports and other constructors/fields per application. When using `orphanRemoval`, test removal and reparenting rules separately; do not treat the helper above as a child-transfer API between parents if the mapping considers a child an orphan immediately upon removal from the old parent.

## 6. Why Should Helpers Live on the Entity/Aggregate?

If every service has to remember two lines:

```java
order.getLines().add(line);
line.setOrder(order);
```

sooner or later a call site will update only one side.

Encapsulating it in:

```java
order.addLine(line);
```

helps:
- Keep both Java sides synchronized.
- Place validation in the right spot.
- Prevent duplicate additions.
- Enforce which parent a child belongs to.
- Centralize orphan/removal handling.
- Reduce bugs when multiple use cases manipulate the same association.

If the project uses domain services rather than entity methods, the service still needs a single operation responsible for updating both sides. What matters is enforcing the invariant at one controllable point.

## 7. `mappedBy` Does Not Mean the Parent Collection Writes Foreign Keys

Look at:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

`mappedBy = "order"` states that the relationship is mapped by the `order` attribute on the child. Hibernate uses that mapping metadata to know the collection is inverse.

`mappedBy` does not point to another column for Hibernate to infer updates when the collection changes. It links the two Java attributes of a bidirectional association.

If the child field is renamed:

```java
private PurchaseOrder purchaseOrder;
```

you must update:

```java
@OneToMany(mappedBy = "purchaseOrder")
```

If `mappedBy = "order"` remains, metadata bootstrap can fail because that attribute does not exist.

### 7.1. `mappedBy` Is Not `@JoinColumn`

Misconception:

```java
@OneToMany(mappedBy = "order_id")
```

when `order_id` is only the database column name.

Correct per the example mapping:

```java
@OneToMany(mappedBy = "order")
```

because `order` is the persistent attribute on the child.

## 8. Unidirectional `@OneToMany` Is an Important Exception

Without `mappedBy`:

```java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @OneToMany
    @JoinColumn(name = "order_id")
    private List<OrderLine> lines = new ArrayList<>();
}
```

In this unidirectional mapping, the association is declared on the parent and `@JoinColumn` specifies the FK in the child table. The parent-side collection owns the association per the mapping.

Therefore, the rule "ManyToOne is always the owning side" only applies to standard bidirectional relationships with `mappedBy` on `@OneToMany`. When `mappedBy` is absent, read the actual mapping.

### 8.1. SQL Can Differ from Bidirectional Mapping

With some Hibernate unidirectional one-to-many FK mappings, the provider may:
- Insert child rows.
- Then issue `UPDATE` to assign the FK.
- Or use a different SQL shape depending on mapping/provider version.

Do not write brittle tests asserting exact internal `UPDATE` counts unless that is a required contract. Verify that the final FK is correct and the collection round-trips properly.

### 8.2. When to Choose Unidirectional?

If the domain does not need to navigate from child to parent in the object model, a unidirectional mapping can be simpler. If the child always needs to know its parent and many use cases traverse both ways, bidirectional mapping is usually more natural.

Do not add bidirectional relationships just because "the ORM needs them"; it adds responsibility for keeping state consistent.

## 9. `@OneToOne`: Which Side Owns?

Account and profile example:

```java
@Entity
class UserAccount {

    @Id
    @GeneratedValue
    private Long id;

    @OneToOne(mappedBy = "account", cascade = CascadeType.PERSIST)
    private UserProfile profile;

    public void setProfile(UserProfile profile) {
        this.profile = profile;
        if (profile != null) {
            profile.setAccount(this);
        }
    }
}
```

```java
@Entity
class UserProfile {

    @Id
    @GeneratedValue
    private Long id;

    @OneToOne
    @JoinColumn(name = "account_id", unique = true)
    private UserAccount account;

    void setAccount(UserAccount account) {
        this.account = account;
    }
}
```

`UserProfile.account` owns the FK `account_id`. `UserAccount.profile` is the inverse side because of `mappedBy = "account"`.

If you only do:

```java
account.setProfile(profile);
```

without setting `profile.account`, the FK may not be updated.

### 9.1. Only a Unique Constraint Guarantees One-to-One in the Database

The `@OneToOne` annotation describes cardinality for the ORM. The database also needs a unique constraint/index on the FK to prevent multiple profiles from referencing the same account:

```sql
ALTER TABLE user_profiles
ADD CONSTRAINT uk_user_profiles_account UNIQUE (account_id);
```

Test mappings and constraints separately. A Java association can be declared one-to-one while DB data violates it if the schema lacks uniqueness.

## 10. `@ManyToMany`: Join Table Managed by the Owning Side

Student and Course example:

```java
@Entity
class Student {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    public void enroll(Course course) {
        courses.add(course);
        course.addStudentInternal(this);
    }
}
```

```java
@Entity
class Course {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();

    void addStudentInternal(Student student) {
        students.add(student);
    }
}
```

Here:
- `Student.courses` is the owning side because it declares `@JoinTable`.
- `Course.students` is the inverse side because of `mappedBy = "courses"`.
- Mutating the owning collection controls rows in `student_courses`.
- Adding `Student` only to `course.students` does not instruct Hibernate to insert join-table rows.

Helpers should live in a domain service or clear aggregate boundary when both entities do not share ownership. Avoid letting two entities call each other recursively or exposing mutable collections.

### 10.1. Do Not Cascade REMOVE to Shared Many-to-Many Targets

`Student` and `Course` usually have independent lifecycles. Deleting a `Student` should typically delete only membership rows, not delete a `Course` shared by many students.

Do not apply `CascadeType.REMOVE`/`ALL` mechanically on many-to-many relationships.

## 11. `@JoinTable` and `@JoinColumn` Show Where Links Are Stored

Two common mapping styles:

**Foreign key on the child table:**

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

**Separate join table:**

```java
@ManyToMany
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses;
```

When modifying an association, ask:
1. Which table holds the FK?
2. Which join table stores membership?
3. Which property declares the mapping that owns that column?
4. Is `mappedBy` present?
5. Is the method mutating the right owning property?

This is the fastest way to diagnose "the collection changed, yet SQL did not."

## 12. Cascade Does Not Determine the Owning Side

A mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

does not make `lines` the owning side. Cascade answers **which lifecycle operations propagate**; ownership answers **which side writes the association**.

| Mechanism | Question answered |
| --- | --- |
| Owning side | Which property determines FK/join-table updates? |
| `CascadeType.PERSIST` | Does persisting the parent propagate persist to children? |
| `CascadeType.MERGE` | Does merging the parent propagate merge to children? |
| `CascadeType.REMOVE` | Does removing the parent propagate remove to children? |
| `orphanRemoval` | Is a child detached from private ownership removed? |
| Database FK | Does the DB permit referencing a non-existent parent? |

Adding `CascadeType.ALL` does not fix updating only the inverse side. If the owning field retains its old value, cascade does not infer an intent to change the FK.

## 13. `CascadeType.PERSIST`: Child Is Saved, Yet the FK Must Still Be Set

Suppose a new parent and new child:

```java
PurchaseOrder order = new PurchaseOrder();
OrderLine line = new OrderLine("SKU-A");

order.getLines().add(line); // inverse side only
em.persist(order);
em.flush();
```

`cascade = PERSIST` may cause Hibernate to persist the child. Yet if the child's owning field `order` is unset, cascade does not replace updating the association owner.

With a `NOT NULL` FK, flush can fail. If the FK is nullable, the child may be saved with `order_id = NULL`, leaving data that does not represent the intended relationship.

The right way is calling the helper:

```java
order.addLine(line);
em.persist(order);
em.flush();
```

Tests must verify the actual FK after reload, not just `order.getLines().contains(line)`.

## 14. `CascadeType.MERGE`: Merging a Detached Graph Does Not Fix Every Inconsistency

`merge()` copies state from a detached object into a managed instance and **returns that managed instance**:

```java
PurchaseOrder managed = em.merge(detachedOrder);
```

The passed-in object does not automatically become managed. Therefore, code should continue working with `managed`.

If the detached graph has:
```text
detachedOrder.lines contains line
line.order still points to old order
```

then the graph was already inconsistent before merge. Cascade MERGE is not a business rule that guesses which side reflects the true intent. Owning-side mapping still governs which association state is synchronized.

### 14.1. Testing Merge in Both Directions

A detached-graph test should:
1. Load parent and child.
2. Detach/close the `EntityManager`.
3. Change the association via the domain helper on the detached graph.
4. Open a new transaction and call `merge`.
5. Use the object returned by `merge`.
6. Flush/commit.
7. Reload with a fresh `EntityManager`.
8. Assert the FK and both sides' collections.

Do not assert only on the detached object graph after `merge`; that does not prove the database changed.

## 15. `orphanRemoval` Is a Lifecycle Rule, Not an Alternative Way to Write the Owning Side

Mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

If a child is removed from the collection, `orphanRemoval=true` can schedule the child for removal on flush. However, it does not mean arbitrary changes to the inverse collection will be interpreted as FK reassignment.

Distinguish:
- **Deleting a child from an aggregate:** may be orphan removal.
- **Moving a child to another parent:** an association/ownership change requiring an appropriate workflow.
- **Changing the owning reference:** determines the new FK.
- **Cascade REMOVE:** propagates removal when the parent is removed.

### 15.1. Special Caution When Reparenting with orphanRemoval

If a child is removed from the old parent in an association with orphan removal, the provider may treat it as an orphan to delete. Do not assume that subsequently adding the child to a new parent turns the operation into a safe move.

If the domain needs to move children:
- Consider not using `orphanRemoval` on that association.
- Create a move command with explicit semantics.
- Use a surrogate child ID if identity must be independent.
- Test the exact Hibernate version and transaction behavior.
- If moves are disallowed, reject them right in the domain layer.

## 16. `mappedBy` and Field Access vs. Property Access

Hibernate reads mappings from persistent attributes. With field access:

```java
@Access(AccessType.FIELD)
@Entity
class OrderLine {
    @ManyToOne
    private PurchaseOrder order;
}
```

`mappedBy = "order"` references the persistent field `order`.

With property access, annotations sit on getters and property names follow JavaBeans conventions. Do not mix access strategies arbitrarily between IDs and association mappings; doing so can prevent the provider from recognizing attributes as expected.

When renaming fields/getters:
- Update `mappedBy`.
- Update JPQL paths.
- Update entity graphs.
- Update criteria queries.
- Update tests/reflection code.

SQL column names can stay unchanged even when Java property names change, yet `mappedBy` must still point to the right property.

## 17. `insertable=false, updatable=false` Does Not Turn a Field into the Owning Side

Some mappings share a column:

```java
@Column(name = "order_id", insertable = false, updatable = false)
private Long orderId;

@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

Here, the scalar `orderId` is a read-only view of the same column; the `order` association controls writing the FK.

If code only runs:

```java
line.setOrderId(newOrderId);
```

no FK UPDATE happens because that column mapping is neither insertable nor updatable.

Update the association:

```java
line.setOrder(newOrder);
```

and ensure overlapping column mappings match the design. Do not allow two writable attributes to write to the same column.

## 18. `@MapsId`: Association Supplies Part of the Primary Key

For a dependent entity with a derived key:

```java
@EmbeddedId
private OrderLineId id;

@MapsId("orderId")
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

The `order` association is both the owning side of the FK and the source of the `orderId` component in the embedded ID.

If only the inverse collection is changed:
- `OrderLine.order` has not changed.
- The FK has not changed.
- The derived ID may not be synchronized to the new parent.

With `@MapsId`, changing the parent can also mean changing the primary key. A persistent entity's primary key should not be mutated like an ordinary property. If the domain permits moving, consider delete/create or a surrogate ID; do not simply set the reference and expect Hibernate to relocate the row.

## 19. `@OneToMany` with `@JoinColumn`: Determine Owner from Actual Mapping

Example:

```java
@OneToMany
@JoinColumn(name = "department_id")
private List<Employee> employees;
```

There is no `mappedBy`. The association is declared on the parent and `@JoinColumn` specifies the FK in the `employee` table. This is not the bidirectional `mappedBy` case where the child `@ManyToOne` is the owner.

If converting to bidirectional:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
```

and:

```java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

then the child association becomes the owner.

This is why you should not memorize "OneToMany is always inverse" without reading the specific mapping annotations.

## 20. Inspecting SQL Emitted When Changing Associations

With bidirectional `OrderLine.order` as owner, when moving `Line#100` from `Order#10` to `Order#20`, the logical expected SQL is:

```sql
UPDATE order_lines
SET order_id = 20
WHERE id = 100;
```

Actual SQL may include a version predicate:

```sql
UPDATE order_lines
SET order_id = ?, version = ?
WHERE id = ? AND version = ?;
```

If only the inverse collection was modified, there is usually no corresponding FK UPDATE.

Do not assert exact full SQL strings unnecessarily; aliases, placeholders, version columns, and statement ordering can vary. Assert:
- The final FK is right.
- No duplicate child is created.
- The old parent no longer has the child.
- The new parent has the child.
- Constraints remain intact.

## 21. Basic Test: Helper Method Writes the Right FK

An integration test should use a real transaction:

```java
@Test
void addingLineThroughHelperPersistsOwningSide() {
    Long orderId;
    Long lineId;

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = new PurchaseOrder();
        OrderLine line = new OrderLine("SKU-A");

        order.addLine(line);
        em.persist(order);
        em.flush();

        orderId = order.getId();
        lineId = line.getId();

        tx.commit();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        OrderLine loadedLine = verify.find(OrderLine.class, lineId);
        PurchaseOrder loadedOrder =
            verify.find(PurchaseOrder.class, orderId);

        assertEquals(orderId, loadedLine.getOrder().getId());
        assertTrue(
            loadedOrder.getLines().stream()
                .anyMatch(line -> line.getId().equals(lineId))
        );
    } finally {
        verify.close();
    }
}
```

The fixture needs matching ID strategy, schema, and imports. Verifying in a fresh `EntityManager` avoids checking only references already sitting in memory.

## 22. Test Proving Modifying Only the Inverse Side Does Not Change the FK

You can create two orders and one line belonging to Order A, then commit. Afterward, in a new transaction:

```java
PurchaseOrder orderA = em.find(PurchaseOrder.class, orderAId);
PurchaseOrder orderB = em.find(PurchaseOrder.class, orderBId);
OrderLine line = em.find(OrderLine.class, lineId);

orderA.getLines().remove(line);
orderB.getLines().add(line);

// Intentionally leave line.order (owning side) unchanged.
em.flush();
```

Then verify via native SQL or a fresh context that `order_lines.order_id` is still `orderAId`.

This test is meant to demonstrate the bug. In production code, collection getters should ideally be read-only; tests can use a fixture that intentionally exposes the collection or a dedicated wrong method to demonstrate behavior. Do not put bad mutable APIs into the domain just for testing.

### 22.1. Do Not Conclude from a Single `find()` in the Same Persistence Context

If an entity/collection was already loaded, `find()` can return the same managed instance. Use `clear()` when you only need to force a reload within the same transaction, or better yet, close the context and open a fresh transaction/context when verifying committed state.

## 23. Test Changing Only the Owning Side Leaves the Old Collection Stale

Another test can call only:

```java
line.setOrder(orderB);
em.flush();
```

After flush:
- The DB FK may have switched to Order B.
- `orderA.getLines()` in memory may still contain `line`.
- `orderB.getLines()` may not contain `line` yet.

After `em.clear()`/a fresh `EntityManager`, collections will load according to the new FK (assuming mappings/filters do not change).

This test demonstrates two distinct invariants:
1. Owning-side writes are right.
2. Bidirectional object graphs stay synchronized.

Production code should preserve both via helper methods rather than relying only on the DB eventually being right.

## 24. Testing Moving a Child Between Two Parents

If the association does not use `orphanRemoval` and the domain permits reparenting:

```java
public void moveLineTo(
        OrderLine line,
        PurchaseOrder target
) {
    PurchaseOrder previous = line.getOrder();

    if (previous != null) {
        previous.removeReferenceOnly(line);
    }

    target.addReferenceOnly(line);
    line.assignOrder(target);
}
```

This is only a sketch; internal helpers must avoid unintended orphan semantics and manage both aggregates within an appropriate transaction boundary.

Test:
1. Create Order A, Order B, and Line X belonging to A.
2. Commit.
3. Load all three in a fresh context.
4. Call the move operation.
5. Flush/commit.
6. Reload.
7. Assert the FK points to B.
8. Assert A no longer has X.
9. Assert B has X.
10. Assert no duplicate rows exist.

If the child ID includes `orderId` via `@MapsId`, do not use a simple FK `UPDATE` workflow because changing the parent can change the primary key.

## 25. Testing `@ManyToMany` Join-Table Ownership

Suppose `Student.courses` is the owner. Test:
1. Persist `Student` and `Course`.
2. Call `student.enroll(course)` updating both collections.
3. Flush/commit.
4. Query `student_courses`.
5. Reload both `Student` and `Course`.
6. Assert both sides contain the other object.

Then write a deliberate negative test: mutate only the inverse `course.students` collection. The join table should not be expected to change.

Do not assert only `course.getStudents().contains(student)` in the same context where the collection was mutated; that checks in-memory state, not database membership.

## 26. Testing `@OneToOne` Owning Side and Unique Constraints

With `UserProfile.account` as owner:
- Setting `account.profile` while skipping `profile.account`: the FK is not written as desired.
- Setting `profile.account` without syncing `account.profile`: the FK may be right yet the object graph is stale.
- Using a helper syncs both.
- Creating two profiles for the same account: the unique constraint must reject it.
- Deleting a profile per policy: inspect FK/row state.

Test the unique constraint against the database, because Java validation alone cannot prevent two concurrent transactions.

## 27. Flush, Commit, and Transaction Rollback

Association updates usually send SQL on flush:
- explicit `em.flush()`.
- auto-flush before relevant queries.
- flush on transaction commit.

However, flush is not commit. If:
1. `line.setOrder(orderB)`.
2. `em.flush()` emits the FK UPDATE.
3. Code throws an exception.
4. The transaction rolls back.

then the committed database state can still be Order A.

Tests must distinguish:
- SQL update was emitted.
- FK changed within the current transaction.
- Transaction committed successfully.
- Another transaction sees the new FK.

Do not inspect a single SQL log line and conclude the association was durably updated.

## 28. How Do `clear()` and a Fresh EntityManager Differ?

`em.clear()`:
- Detaches all managed entities in the current Persistence Context.
- Forces subsequent accesses to reload if the transaction/context is still active.
- Does not commit the transaction.
- Does not create a new connection or transaction.

Fresh `EntityManager`:
- Has a new Persistence Context.
- When combined with a new transaction, is suitable for verifying committed state.
- Avoids confusion from stale L1 cache.

For association tests, prefer committing the transaction and then opening a fresh `EntityManager` to verify FKs and collections.

## 29. Bulk JPQL/Native SQL Does Not Synchronize the Object Graph Automatically

Example:

```java
em.createQuery("""
    update OrderLine l
    set l.order = :newOrder
    where l.id = :lineId
    """)
    .setParameter("newOrder", orderB)
    .setParameter("lineId", lineId)
    .executeUpdate();
```

Bulk DML takes the query execution path and does not update individual managed entities sitting in the Persistence Context via standard dirty checking.

If `line`, `orderA`, or `orderB` are already managed:
- Fields/collections can become stale.
- Entity callbacks do not run like per-entity mutations.
- Envers does not necessarily record per-row history like managed updates.
- Appropriate `clear`/refresh is needed after bulk operations.
- Native SQL also requires maintaining FK, tenant, version, and cache semantics manually.

When possible, use managed entities and helper methods for ordinary association updates. Use bulk DML when there is a clear reason and manage state afterward.

## 30. Association Updates with Optimistic Locking

If the child has:

```java
@Version
private long version;
```

Hibernate can emit an `UPDATE` with a version predicate. If another transaction has modified the child, moving the parent can hit an optimistic locking failure.

Concurrency test:
1. T1 and T2 both load Line X at version 4.
2. T1 moves X to Order B and commits, incrementing version.
3. T2 moves X to Order C with the old version.
4. T2 flushes/commits and receives an optimistic locking conflict.
5. Reload in a fresh context and confirm X still belongs to B.

If only the parent has `@Version`, do not assume child FK updates automatically check the parent version. Versioning protects the versioned entity per mapping; test aggregate concurrency contracts separately.

## 31. Database Constraints Are the Final Safeguard

Even a right association mapping needs right DDL:
- FKs ensure targets exist.
- `NOT NULL` when the association is required.
- `UNIQUE` for one-to-one.
- Composite FKs for tenant-aware references.
- Join-table composite/unique keys to prevent duplicate membership.
- Indexes on FKs for joins and deletes suited to workload.

Join-table example:

```sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

Hibernate annotations do not replace migrations/constraints. Raw SQL or other applications may write to the same database; DB constraints must protect invariants independently of the ORM.

## 32. Nullable vs. Non-Nullable FK Cases

If `order_id NOT NULL`, the child cannot exist independently. Tests should verify:
- Persisting a child missing a parent is rejected.
- Clearing the association is disallowed if the domain requires a parent.
- `optional=false` and `nullable=false` match business/schema semantics.
- Reparenting occurs inside a valid transaction.

If the FK is nullable:
- `line.order = null` can be a valid state.
- However, the domain must define whether a child can genuinely become an orphan.
- `orphanRemoval` may delete the child instead of leaving the FK `null`.
- Queries/reports must handle rows without parents.

`optional=false` is a mapping-level requirement; database `NOT NULL` is DB-level enforcement. Align both when a relationship is mandatory.

## 33. Composite FKs and Multi-Tenant Relationships

Suppose `Customer` has PK `(tenant_id, customer_no)`. `Order` references it using both columns. If code changes only an inverse `order.customer` property or changes only a read-only `customerNo` scalar, the composite FK can stay old or become inconsistent.

Mapping:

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

The owning association is `order.customer`. When switching customers, replace that association; do not mutate only one component of a composite FK.

Test two tenants sharing the same `customer_no` to prove the DB prevents cross-tenant references. If `tenant_id` is also mapped as a scalar field on `Order`, avoid two writable mappings controlling the same column; use `insertable=false, updatable=false` for the read-only view or maintain one clear mapping owner.

## 34. Why Do Queries Return Different Results After Modifying an Association?

Possible causes:
- Only the inverse collection changed in memory.
- The owning side changed yet the inverse collection is stale.
- The entity was already loaded in the L1 cache.
- The query ran before auto-flush per flush mode/configuration.
- Bulk/native SQL altered the DB without synchronizing managed state.
- The transaction rolled back.
- Reading from a replica or different datasource.
- A filter/tenant/soft-delete predicate hides the target.

When debugging, check in order:
1. Read the mapping and identify the owner.
2. Inspect the owning property's value before flush.
3. Call flush and inspect SQL/exceptions.
4. Query the FK via SQL in the same transaction to see the state inside the DB transaction.
5. Commit.
6. Open a fresh `EntityManager` and reload both sides.
7. Confirm datasource/schema/tenant.

Do not start by adding cascade or calling `refresh()` randomly; those operations do not fix association ownership mistakes.

## 35. A Set of Helper Methods Should Define Clear Invariants

An aggregate can expose:

```java
public void addLine(OrderLine line) { ... }

public void removeLine(OrderLine line) { ... }

public boolean containsLine(OrderLine line) { ... }
```

Invariants should define:
- Can a child belong to multiple parents?
- Is reparenting allowed?
- Can an already-persistent child change parents?
- Is removing from the collection a physical delete, soft delete, or detach?
- Is the FK nullable or mandatory?
- Is `orphanRemoval` enabled?
- Do parent and child share a lifecycle?
- Are there version/tenant constraints?

Method names should reflect business semantics. `removeLine()` might mean "cancel line" rather than "set FK to null." If deactivate/soft-delete is needed, provide a dedicated method with clear semantics.

## 36. Do Not Let Mutable Collections Break Invariants

If a getter returns a mutable collection:

```java
public List<OrderLine> getLines() {
    return lines;
}
```

any caller can do:

```java
order.getLines().add(line);
order.getLines().clear();
order.getLines().remove(line);
```

and bypass the helper. For bidirectional associations, this is a common source of bugs.

You can return a read-only view:

```java
public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}
```

or use DTOs/read-only accessors. Hibernate still manages the internal collection field per mapping.

Do not replace the collection field directly with a new collection instance arbitrarily once the entity is managed; Hibernate uses persistent collection wrappers to track changes.

## 37. Test State Both Before and After Reload

A good set of assertions for bidirectional relationships:

```java
assertSame(orderB, line.getOrder());
assertTrue(orderB.getLines().contains(line));
assertFalse(orderA.getLines().contains(line));
```

These are in-memory assertions immediately after the helper.

After commit, reload in a fresh context and assert again:

```java
assertEquals(orderBId, reloadedLine.getOrder().getId());
assertTrue(
    reloadedOrderB.getLines().stream()
        .anyMatch(x -> x.getId().equals(lineId))
);
assertFalse(
    reloadedOrderA.getLines().stream()
        .anyMatch(x -> x.getId().equals(lineId))
);
```

These two sets of checks answer two different questions:
- Does the helper keep the object graph consistent?
- Does the ORM persist the association accurately to the database?

## 38. Common Pitfalls and How to Fix Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| Child appears in parent collection yet FK does not change | Only inverse side modified | Update owning property |
| New child fails `NOT NULL` on flush | `ManyToOne` owning field still `null` | Set child parent via helper before persist |
| FK changes yet old collection still holds child | Only owning side modified | Sync both sides |
| New parent does not see child in memory | Inverse collection not updated | Helper updates parent collection |
| Added `CascadeType.ALL` yet FK stays old | Cascade does not determine ownership | Update association owner |
| `mappedBy` bootstrap error | Points to column name or wrong field | Use persistent attribute name |
| `@OneToOne` FK unchanged | Only inverse property modified | Set owning side having `@JoinColumn` |
| `@ManyToMany` inserts no join row | Only inverse collection modified | Update owning-side collection |
| `@OneToMany` without `mappedBy` assumed inverse | Overlooked `@JoinColumn`/`@JoinTable` mapping | Read full association mapping |
| `orphanRemoval` deletes child during move | Child treated as orphan on old parent | Design dedicated move or change lifecycle mapping |
| `merge()` does not update as expected | Inconsistent detached graph or ignored return value | Sync graph, use managed result |
| `clear()` does not commit transaction | Confused detach with commit | Commit and open new transaction |
| Native UPDATE right yet entities stale | Bulk SQL bypasses Persistence Context | Clear/refresh per transaction boundary |
| Wrong-tenant FK | Composite FK missing tenant component | Use composite FK and test cross-tenant |
| Duplicate many-to-many rows | Join table lacks PK/UNIQUE | Add `(owner_id, target_id)` constraint |
| `find()` still returns old association | L1/L2 cache or transaction snapshot | Fresh context, inspect cache/datasource |
| UPDATE does not run right after setter | Hibernate defers until flush | Flush at appropriate test point |
| FK update rolled back | Transaction failed after flush | Verify committed state after rollback |
| Parent remove does not delete child | Cascade/remove policy mismatch | Clarify ORM cascade vs. DB FK action |
| DB cascade deletes child yet callback skips | Database cascades outside ORM | Do not rely on Java lifecycle callbacks |
| `@MapsId` child changing parent errors | Parent ID is part of primary key | Do not mutate persistent identity |

## 39. Diagnostic Process for "Updated Collection Yet FK Did Not Change"

**Step 1 — Identify the column storing the link.** Does the FK live on the child table or is the association in a join table?

**Step 2 — Read annotations.** Is `mappedBy` present? Which property holds `@JoinColumn`/`@JoinTable`?

**Step 3 — Identify the owning side.** Which property actually controls the FK/join table?

**Step 4 — Inspect the owning property's value.** Does the child point to the intended parent?

**Step 5 — Inspect helpers.** Do add/remove methods synchronize both Java sides?

**Step 6 — Separate cascade.** Cascade only propagates lifecycle operations; do not use it to replace ownership.

**Step 7 — Flush.** Confirm whether Hibernate emits SQL or raises a constraint/optimistic-lock exception.

**Step 8 — Inspect the DB transaction.** Query the FK/join table using an appropriate connection.

**Step 9 — Commit and reload.** Use a fresh `EntityManager` to confirm the committed relationship.

**Step 10 — Check edge cases.** Orphan removal, reparenting, composite FKs, soft delete, tenant, and caches.

## 40. Scenario Exercises

### Exercise 1 — `mappedBy`

`PurchaseOrder.lines` declares `mappedBy = "order"`. Which field controls `order_id`?

**Answer:** `OrderLine.order`, the `@ManyToOne` owning side.

### Exercise 2 — Mutating only the collection

Code executes `orderB.getLines().add(line)` while `line.getOrder()` is still `orderA`. Where will the FK point after flush?

**Answer:** According to the owning side `line.order`, still `orderA`; the inverse collection does not change the FK on its own.

### Exercise 3 — Mutating only the child reference

`line.setOrder(orderB)` flushed successfully. Why might `orderA.getLines()` still contain `line`?

**Answer:** The inverse collection already loaded in the Persistence Context was not synchronized by a helper.

### Exercise 4 — Cascade ALL

Does adding `CascadeType.ALL` to the parent collection fix updating only the inverse side?

**Answer:** No. Cascade controls lifecycle propagation, not property ownership.

### Exercise 5 — New child

The parent has `cascade=PERSIST`; a new child is added to the inverse collection while the child's parent remains `null`. Is the FK guaranteed to be populated?

**Answer:** No. Cascade can persist the child yet does not infer the owning reference; the FK may be `null` and rejected by constraints.

### Exercise 6 — `mappedBy` value

The database column is `order_id`, and the child property is `purchaseOrder`. What should `mappedBy` be?

**Answer:** `purchaseOrder`, the persistent Java attribute name.

### Exercise 7 — OneToOne

`UserAccount.profile` uses `mappedBy="account"`, and `UserProfile.account` uses `@JoinColumn`. Which side is the owner?

**Answer:** `UserProfile.account`.

### Exercise 8 — ManyToMany

`Course.students` uses `mappedBy="courses"`, and `Student.courses` declares `@JoinTable`. Which side writes membership?

**Answer:** `Student.courses`.

### Exercise 9 — Unidirectional OneToMany

`@OneToMany` has no `mappedBy` and declares `@JoinColumn` on the parent. Can it be called an inverse side like in a bidirectional mapping?

**Answer:** No. The parent collection owns the association in this unidirectional mapping.

### Exercise 10 — Orphan removal

Removing a child from a collection with `orphanRemoval=true`. Is this a safe way to move a child to another parent?

**Answer:** Not by default. The child may be treated as an orphan and removed; a dedicated move workflow/mapping is needed.

### Exercise 11 — Merge

`em.merge(detachedOrder)` returns which object for continued manipulation?

**Answer:** The returned managed object; the passed-in object remains detached.

### Exercise 12 — Read-only scalar FK

`orderId` is mapped `insertable=false, updatable=false`, while the `order` association writes the same column. Does setting `orderId` update the FK?

**Answer:** No. The owning association mapping controls writes.

### Exercise 13 — Flush

`line.setOrder(orderB); em.flush();` followed by rollback. Does the FK change durably?

**Answer:** No if rollback succeeds; flush is not commit.

### Exercise 14 — Clear

Does calling `em.clear()` after an association UPDATE equate to committing?

**Answer:** No. It only detaches managed entities.

### Exercise 15 — Native SQL

JDBC updates `order_id`, yet the Java collection still shows old data. Why?

**Answer:** Native/JDBC updates do not synchronize the Persistence Context; clear/refresh/reload per transaction boundary.

### Exercise 16 — Composite FK

`Order` references `Customer` by `(tenant_id, customer_no)`. Is changing only the `customerNo` scalar enough?

**Answer:** No. Update the owning association and keep both components consistent.

### Exercise 17 — Shared many-to-many

Should deleting a `Student` cascade `REMOVE` to `Course`?

**Answer:** Usually no; delete only membership rows, as `Course` has an independent lifecycle.

### Exercise 18 — FK NOT NULL

A child has no parent and the FK is `NOT NULL`. Where does the error usually surface?

**Answer:** When INSERT/UPDATE executes, typically at flush or commit depending on timing/constraint semantics.

### Exercise 19 — Version

Two transactions concurrently move the same child to two different parents. How does `@Version` help?

**Answer:** It can detect stale updates on the child if the child is versioned and updated through the ORM; test with two real transactions.

### Exercise 20 — Proper verification

After a helper runs, which assertion proves the DB relationship is right?

**Answer:** Commit and open a fresh `EntityManager`, reload the child/parents, and verify FKs/collections; you can also inspect the FK via direct SQL.

## 41. Official References

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): owning side, inverse side, bidirectional relationships, `mappedBy`, join columns, join tables, cascade, and orphan removal.
- [Jakarta Persistence API — `OneToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/onetomany): `mappedBy`, cascade, and orphan-removal contract.
- [Jakarta Persistence API — `ManyToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/manytoone): many-to-one mapping and optionality.
- [Jakarta Persistence API — `OneToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/onetoone): owning/inverse mapping for one-to-one.
- [Jakarta Persistence API — `ManyToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/manytomany): join table and `mappedBy`.
- [Jakarta Persistence API — `JoinColumn`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/joincolumn): FK column mapping.
- [Jakarta Persistence API — `JoinTable`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/jointable): association join-table mapping.
- [Jakarta Persistence API — `MapsId`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/mapsid): derived identity from an association.
- [Hibernate ORM User Guide — Associations](https://docs.hibernate.org/orm/7.2/userguide/html_single/#associations): Hibernate relationship mappings and association management.
- [Hibernate ORM User Guide — Cascading](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc-cascade): lifecycle cascade and orphan removal.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc): managed entities, dirty checking, and persistence context behavior.
- [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): `save`, `persist`, and `merge` integration.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): foreign keys, unique constraints, and referential integrity.

**Version note:** Association ownership and `mappedBy` are Jakarta Persistence contracts, while SQL shape, collection synchronization details, flush timing, and certain edge cases depend on Hibernate version, mapping access strategy, and DBMS. SQL examples use illustrative table/column names. Verify with integration tests against your exact Hibernate version, migrations, and target database.

## Conclusion

When a bidirectional relationship uses `@OneToMany(mappedBy = "order")` paired with `@ManyToOne`, the collection on the parent is the inverse side while the `OrderLine.order` reference is the owning side. Adding or removing a child solely from the collection is not enough to change `order_id`; modifying only the child reference can write the FK right while leaving the Java collection on the parent stale. A helper method should update both sides, while Hibernate relies on the owning side to synchronize the relationship to the database.

Do not use cascade as a way to fix ownership. `CascadeType` determines which lifecycle operations propagate; `orphanRemoval` determines handling of children removed from an owning relationship; FK and unique constraints protect data in the database. Also, always read the actual mapping: a unidirectional `@OneToMany` with `@JoinColumn` differs from a bidirectional mapping using `mappedBy`.

When verifying bugs, flush, commit, and reload using a fresh Persistence Context; check the FK or join-table rows rather than looking only at the object graph in memory. That discipline catches inverse-side updates, stale collections, cascade assumptions, and cross-tenant association bugs early.
