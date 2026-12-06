# Overusing CascadeType.ALL or REMOVE on Shared Relationships

In JPA/Hibernate, cascading allows a lifecycle operation on one entity to propagate to related entities. This mechanism is very useful when one entity truly owns the lifecycle of another, such as `PurchaseOrder` owning its private `OrderLine`s. However, cascading becomes dangerous when applied mechanically to a shared relationship such as `Order -> Product`, `Student -> Course`, `User -> Role`, or `Article -> Category`.

A typical mistake:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses = new HashSet<>();
```

A developer deletes a `Student`, assuming Hibernate will only delete links in the join table, yet `CascadeType.ALL` also includes `REMOVE`. Consequently, the remove operation can propagate to `Course`s shared across many students. The outcome can be accidentally deleting shared data, foreign key errors because the course is still referenced, or deleting a much wider graph than business logic intends.

**Core principle:** Cascading must reflect lifecycle ownership, not merely the fact that two entities are linked. If an entity can exist independently or is referenced by multiple other aggregates, deleting a parent usually must not delete that target.

This lesson distinguishes each cascade type, explains why `ALL` is especially dangerous on `@ManyToOne` and `@ManyToMany`, shows how to design shared associations, clarifies differences between ORM cascade and database `ON DELETE CASCADE`, covers handling join rows and orphan removal, and presents integration tests that catch accidental deletions before deployment.

---

## 1. What Is Cascade?

An association can declare operations propagated from a source entity to a target entity:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

When calling:

```java
entityManager.persist(order);
```

JPA can apply `persist()` to `OrderLine`s in an association configured with cascade `PERSIST`.

Cascade answers the question:

> When a lifecycle operation is performed on entity A, which operations propagate to entity B across this association?

Cascade does **not** answer:
- Who owns the foreign key?
- Can entity B be shared?
- Does deleting A mean deleting B in business terms?
- Does the database have `ON DELETE CASCADE`?
- Is a child removed from the collection deleted?
- Is the association an aggregate boundary?

Those questions must be designed separately.

## 2. Values of CascadeType

Jakarta Persistence defines these cascade operations:

| Cascade type | Propagated operation | Common scenario |
| --- | --- | --- |
| `PERSIST` | `persist()` | Creating a new aggregate with its private child entities |
| `MERGE` | `merge()` | Syncing a detached graph when lifecycles are truly coupled |
| `REMOVE` | `remove()` | Deleting dependent entities owned exclusively by the parent |
| `REFRESH` | `refresh()` | Refreshing a dependent graph along with the parent |
| `DETACH` | `detach()` | Detaching a graph sharing a coupled persistence lifecycle |
| `ALL` | All of the above | Only when every operation has appropriate semantics |

`CascadeType.ALL` is equivalent to enabling `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. Thus, adding `ALL` solely to make a `save()` call more convenient can inadvertently enable target deletion.

### 2.1. ALL Does Not Mean "Save Everything Related"

Common misconception:

> Whenever two entities have an association, use `CascadeType.ALL` so Hibernate manages both automatically.

Correct understanding:

> Only cascade the operations that the source entity genuinely has the authority to perform on the target entity.

An `Order` may reference a `Product`, yet it does not own the lifecycle of `Product`. A `Student` may enroll in a `Course`, yet it does not own the lifecycle of `Course`.

## 3. Shared References Differ from Dependent Children

Distinguish two models:

<escape>
```text
Aggregate with private children:

PurchaseOrder
  |
  +-- OrderLine A
  +-- OrderLine B

OrderLine only has meaning within this Order.
Deleting Order usually means deleting its OrderLines.


Relationship to shared data:

PurchaseOrder A ----+
                    |
PurchaseOrder B ----+---- Product X
                    |
PurchaseOrder C ----+

Product X can be referenced by many Orders.
Deleting one Order must not delete Product X.
```
</escape>

| Characteristic | Dependent child | Shared reference |
| --- | --- | --- |
| Can exist independently? | Usually no | Yes |
| Shared by multiple parents? | Usually no | Can be |
| Parent has authority to delete target? | Usually yes | Usually no |
| `REMOVE` cascade | Can be appropriate | Usually dangerous |
| `orphanRemoval` | Can be appropriate | Usually inappropriate |
| Examples | `OrderLine`, private `OrderAddress` | `Product`, `Role`, `Category`, `Course` |

The association name does not determine ownership. Examine the domain lifecycle: who creates it, who manages it, who has deletion rights, and whether the target is referenced elsewhere.

## 4. Dangerous Example: `@ManyToOne(cascade = ALL)`

An `Order` references a `Product`:

```java
@Entity
class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, cascade = CascadeType.ALL)
    @JoinColumn(name = "product_id")
    private Product product;
}
```

`Product` is shared catalog data:

```java
@Entity
class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
}
```

Putting `ALL` on `PurchaseOrder.product` means removing an `Order` can cascade remove to `Product`. That is wrong if `Product` is also used by another `Order` or another module.

### 4.1. Result Can Be an FK Error or Accidental Deletion

If `Product` is still referenced by Order B, the DB can reject `DELETE` due to an FK constraint. If no other reference exists, Hibernate can delete `Product` even though business logic only asked to delete Order A.

Both outcomes show the mapping grants overly broad deletion power to `Order`.

### 4.2. A Better Mapping

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

Do not declare cascade if `Product` is managed independently. `Order` only holds a reference to `Product`.

If `Order` needs to record a snapshot of product name/price at order time, store snapshot fields in `OrderLine` or an appropriate value object. Do not use cascade to turn the `Product` catalog into a private child of `Order`.

## 5. Dangerous Example: `@ManyToMany(cascade = ALL)`

Student/Course model:

```java
@Entity
class Student {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToMany(cascade = CascadeType.ALL)
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();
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
}
```

A `Course` can be enrolled in by many `Student`s. Deleting a `Student` does not mean deleting the `Course`.

If `REMOVE` cascades to `Course`, Hibernate can attempt to delete the target entity. The database may block it because `student_courses` or another association still references `Course`, or delete the target when no references remain even though `Course` is a catalog resource that should continue existing.

### 5.1. Desired Behavior When Deleting a Student

Typically, when deleting a `Student`:
- The `Student`'s membership rows in `student_courses` are deleted so no association remains.
- `Course` rows remain intact.
- Enrollment/history is kept if separate business requirements exist.

The mapping usually does not need cascade `REMOVE`:

```java
@ManyToMany
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
```

If `PERSIST` or `MERGE` is needed, evaluate it separately. In a system where `Course`s are created/managed by a catalog service, `Student` enrollment usually only links existing `Course`s; the service should resolve `Course` references rather than cascade-persisting them.

## 6. Why Is `REMOVE` Especially Dangerous on Shared Relationships?

`REMOVE` turns deleting a source into a request to delete targets. With shared targets, the source usually lacks visibility into all other consumers.

Examples:
- Deleting a `User` can cascade delete a `Role` used by many other users.
- Deleting an `Article` can cascade delete a `Category` referenced by many other articles.
- Deleting an `Order` can cascade delete a `Product` or `Customer`.
- Deleting a `TeamMembership` should not delete the `User` or `Team`.
- Deleting an `Invoice` should not delete a `Currency` or `TaxRate` reference.

Authority to delete shared entities should belong to the service/aggregate that owns that entity, with dedicated usage checks and policies.

## 7. JPA Portability: REMOVE Cascade Is Only Appropriate on OneToOne/OneToMany

Jakarta Persistence specifies that portable applications should only apply cascade `REMOVE` to `@OneToOne` and `@OneToMany`. Using `REMOVE` cascade on `@ManyToOne` or `@ManyToMany` is not a portable mapping under the specification.

Some Hibernate versions may accept or execute mappings outside the portable range, yet you should not rely on that behavior for multi-provider design or long-term upgrades.

This makes the following configurations especially worth reviewing:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private Product product;
```

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

`ALL` includes `REMOVE`, so it carries the portability and lifecycle risks noted above. Verify against the exact Jakarta Persistence and Hibernate versions of your application.

## 8. Cascade PERSIST on Shared References Can Also Be Wrong

It is not only `REMOVE` that is risky.

Suppose a request sends:

```json
{
  "product": {
    "id": 10,
    "name": "Laptop"
  }
}
```

The service creates an `Order` and attaches a new `Product` object carrying only an ID:

```java
Product product = new Product();
product.setId(10L);

PurchaseOrder order = new PurchaseOrder();
order.setProduct(product);

entityManager.persist(order);
```

If the association has `cascade = PERSIST`, Hibernate may attempt to persist that `Product` object as a new entity. Possible outcomes:
- An existing entity is treated as detached.
- Duplicate primary key.
- `EntityExistsException`/persistence exception.
- A new `Product` gets created if the ID is assigned incorrectly or mapping permits it.
- The request could overwrite/corrupt ownership if the service uses a client-supplied graph unsafely.

### 8.1. Resolve References via the Persistence Context

For an existing shared entity:

```java
Product product =
    entityManager.getReference(Product.class, productId);

PurchaseOrder order = new PurchaseOrder();
order.setProduct(product);

entityManager.persist(order);
```

`getReference()` lets you obtain a managed reference to an entity by ID without loading its full state immediately; accessing the proxy may trigger a SELECT, and a non-existent ID may only be detected later.

If you need to validate existence, status, price, or tenant permissions, query and validate `Product` before creating the `Order`. `getReference()` does not replace authorization or business validation.

### 8.2. Do Not Accept Entire Entity Graphs from Requests and Cascade Persist

APIs should receive IDs/commands, and services should resolve references inside the transaction. This prevents clients from inadvertently submitting graphs with cascade persist/merge to shared catalog entities.

## 9. Cascade MERGE Can Overwrite Shared Entity State

Suppose `Product` is a shared reference. A detached `Order` graph is submitted:

```java
Product detachedProduct = new Product();
detachedProduct.setId(10L);
detachedProduct.setName("Old name from form");

PurchaseOrder detachedOrder = new PurchaseOrder();
detachedOrder.setProduct(detachedProduct);
```

If `Order` has `cascade = MERGE`, calling:

```java
PurchaseOrder managed = entityManager.merge(detachedOrder);
```

can merge `Product`'s state into the managed `Product` via cascade. An old form or client sending missing/stale fields can overwrite shared catalog state.

For shared references, generally:
- Do not cascade `MERGE` to targets.
- Resolve the managed target inside the transaction.
- Attach the reference to the aggregate being updated.
- Update `Product` only through the `Product` service/use case that owns it.

Do not use `merge()` on a client-supplied detached object graph as a generic way to update aggregates without controlling field ownership.

## 10. Cascade REFRESH and DETACH Also Have Scope

`ALL` also includes `REFRESH` and `DETACH`.

- `REFRESH` on the source can refresh a shared target the caller did not intend to refresh, wiping out unflushed changes to that target in the persistence context.
- `DETACH` can detach a target still used by other parts of the use case; subsequent changes no longer undergo dirty checking.
- `MERGE` can propagate state.
- `PERSIST` can attempt to create the target.
- `REMOVE` can delete the target.

Therefore, the question is not only "do we want cascade delete?" You must examine every lifecycle operation that could propagate across the association.

## 11. Comparing Mappings by Ownership

| Mapping | Target usually shared? | What should default cascade REMOVE be? |
| --- | --- | --- |
| `Order -> OrderLine` via `@OneToMany` | No, child belongs exclusively to Order | Can be appropriate |
| `OrderLine -> Product` via `@ManyToOne` | Yes | No |
| `Order -> Customer` via `@ManyToOne` | Yes | No |
| `Student -> Course` via `@ManyToMany` | Yes | No |
| `User -> Role` via `@ManyToMany` | Yes | No |
| `Article -> Category` via `@ManyToOne` | Yes | No |
| `User -> Profile` via private `@OneToOne` | Depends on ownership | Appropriate if profile is truly dependent |
| `Order -> ShippingAddress` private to order | Usually no | Can be appropriate |

This table reflects common domain heuristics, not a substitute for lifecycle analysis. A `@OneToOne` relationship can still point to a shared or independently managed resource; mapping cardinality does not prove ownership by itself.

## 12. Cascade REMOVE and orphanRemoval Are Different Mechanisms

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

- `CascadeType.REMOVE`: when `remove` is called on the parent, removal propagates to children.
- `orphanRemoval=true`: when a child is removed from a private-ownership association, the provider schedules removing the child per orphan-removal semantics.

Both may fit `Order`'s private `OrderLine`s, yet neither is a tool for deleting shared `Product`/`Role`/`Course` entities.

### 12.1. orphanRemoval Does Not Mean "Delete Only the Link"

For a private child, removing it from the collection can delete the child row. If the child needs to exist independently or can move between parents, `orphanRemoval` can destroy data.

For `ManyToMany` shared targets, do not use `orphanRemoval` to model dropping membership; that operation should delete the association row. If membership has its own attributes/lifecycle, turn it into an intermediate entity.

## 13. Deleting Membership Differs from Deleting the Target

In `ManyToMany`:

```text
students
  id

courses
  id

student_courses
  student_id
  course_id
```

When a `Student` drops a `Course`:
- Delete row `(student_id, course_id)` in `student_courses`.
- Keep `students`/`courses` rows intact.

When a `Student` is deleted:
- Delete join rows associated with the `Student`.
- Keep `Course` rows.
- If a `Course` has no students left, that is still a separate decision; the `Course` catalog may need to stay intact.

Cascade `REMOVE` to `Course` is not needed to delete membership.

### 13.1. Database FKs for Join Tables

DDL typically has:

```sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    PRIMARY KEY (student_id, course_id),
    CONSTRAINT fk_student_courses_student
        FOREIGN KEY (student_id) REFERENCES students(id),
    CONSTRAINT fk_student_courses_course
        FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

Deleting a `Student` can delete join rows via ORM or DB FK `ON DELETE CASCADE` on the `student_id` side, depending on design. The `course_id` FK still protects `Course` from being deleted while memberships remain.

DB cascade on the join table only deletes dependent rows in the join table; it does not mean deleting the `Course` entity.

## 14. Database `ON DELETE CASCADE` Is Not the Same as JPA CascadeType.REMOVE

Both mechanisms share the word "cascade" yet operate at two different layers.

| Criterion | JPA `CascadeType.REMOVE` | DB `ON DELETE CASCADE` |
| --- | --- | --- |
| Executed by | ORM/provider | Database |
| Triggered when | JPA `remove()` on source | SQL `DELETE` on parent |
| Needs entity graph loaded? | Not necessarily, provider handles mapping | No |
| Runs entity callbacks per child? | ORM lifecycle may run callbacks | Does not invoke Java callbacks |
| Triggered by native SQL DELETE? | Does not trigger ORM cascade automatically | Yes if FK is declared |
| Envers per-entity audit? | ORM lifecycle can record audit per mapping | DB cascade does not invoke Envers automatically |
| Effect on ORM cache | Provider manages per ORM operation | External/native DB changes can leave cache stale |

Do not add DB `ON DELETE CASCADE` to "patch" a wrong JPA mapping. Decide explicitly which rows the database is allowed to delete and whether the ORM needs lifecycle callbacks/auditing for each entity.

## 15. `CascadeType.REMOVE` on `@ManyToOne`: Concrete Danger Scenario

Example:

```java
@Entity
class OrderLine {

    @ManyToOne(cascade = CascadeType.REMOVE)
    @JoinColumn(name = "product_id")
    private Product product;
}
```

When removing an `OrderLine`, Hibernate can propagate `REMOVE` to `Product`. Yet `Product` may be referenced by many `OrderLine`s.

Scenario:
1. `Product#10` is used by `OrderLine#1` and `OrderLine#2`.
2. Delete `OrderLine#1`.
3. Cascade `REMOVE` attempts to delete `Product#10`.
4. The FK from `OrderLine#2` or another table blocks `DELETE`, or the target gets deleted if no other references exist.

A safer mapping is usually:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

`OrderLine` can be deleted while `Product` stays intact.

## 16. `CascadeType.ALL` on ManyToMany: Does It Act in Both Directions?

Read carefully which side declares the cascade. Cascade propagates from the source entity across that association; it does not mean every entity in the system automatically cascades in both directions.

For example, cascade `ALL` on `Student.courses`:
- Persisting `Student` can persist `Course` targets.
- Merging `Student` can merge `Course` targets.
- Removing `Student` can remove `Course` targets.
- Refresh/Detach can also propagate.

If the `Course` side also declares cascade `ALL` back to `Student`, the graph can create complex cascade traversals, repeated operations, and widespread deletion. Do not configure symmetric `ALL` on shared many-to-many relationships.

## 17. When Can Cascade PERSIST/MERGE Make Sense on a Shared Association?

Not every cascade is always wrong on shared references. For instance, a newly created catalog object within the same use case could be persisted separately first and then attached to the aggregate.

Still, if the target entity has an independent lifecycle:
- `PERSIST` is usually unnecessary if the target already exists and is resolved.
- `MERGE` is usually unnecessary if the target is just a reference.
- `REMOVE` is usually wrong.
- `REFRESH`/`DETACH` require evaluation based on persistence context usage.

A mapping may select a very narrow cascade subset, yet only when semantics are clear and proven by tests. Avoid using `ALL` as a default.

## 18. Modeling Shared Relationships with an Intermediate Entity

If a `ManyToMany` has its own attributes—such as a `Student` enrolling in a `Course` with enrollment date, status, and grade—create an `Enrollment` entity:

```text
Student 1 ---- * Enrollment * ---- 1 Course
```

```java
@Entity
class Enrollment {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Student student;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Course course;

    private Instant enrolledAt;
    private EnrollmentStatus status;
}
```

When deleting a `Student`:
- `Enrollment` rows may be deleted if they belong to the `Student` lifecycle per policy.
- `Course` is not deleted.
- Enrollment history can be retained per retention/audit rules.

Mapping:

```java
@OneToMany(
    mappedBy = "student",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<Enrollment> enrollments = new ArrayList<>();
```

On the `Enrollment` side referencing `Course` without cascade `REMOVE`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private Course course;
```

This is a clearer model when the relationship has its own business lifecycle. `REMOVE`/orphan removal may be needed on `Enrollment` depending on retention, while `Course` stays a shared reference.

## 19. Aggregate Boundary Rules

In domain-driven design, an aggregate root controls the lifecycle of entities belonging to that aggregate. A reference to another aggregate is usually expressed by identity/reference, without granting full lifecycle authority.

Examples:
- `Order` owns `OrderLine`.
- `OrderLine` references `Product`.
- `Enrollment` belongs to the student/course registration workflow yet references `Course`.
- `User` has membership/role assignments; `Role` can be used by multiple users.

Cascade does not define aggregate boundaries by itself, yet cascade mappings should reflect the chosen boundaries.

### 19.1. Deleting an Aggregate Root Does Not Mean Deleting Everything Reachable

An object graph can reach across many references. Using `ALL` on every association can turn a `remove` operation into a traversal deleting a large chunk of the graph.

Distinguish:
- Composition/ownership.
- Association/reference.
- Membership entity.
- Shared lookup/catalog.
- Historical record.
- External resource.

## 20. `merge()` and Client-Supplied DTO/Entity Graphs

A risky pattern:

```java
@Transactional
public void updateOrder(PurchaseOrder requestEntity) {
    entityManager.merge(requestEntity);
}
```

Clients can send:
- A detached `Product` object with an old name/price.
- A `Customer` object missing fields.
- A collection left empty because the UI did not load everything.
- A child omitted from the collection.
- References belonging to another tenant.
- Nested graphs not permitted for update.

If the mapping uses cascade `MERGE`/`ALL`, state can propagate deeply and cause unintended mutations.

### 20.1. Use Command DTOs and Resolve Shared References

Example:

```java
public record UpdateOrderCommand(
    Long orderId,
    Long productId,
    int quantity
) {}
```

Service:

```java
@Transactional
public void updateOrder(UpdateOrderCommand command) {
    PurchaseOrder order =
        entityManager.find(
            PurchaseOrder.class,
            command.orderId()
        );

    Product product =
        entityManager.find(
            Product.class,
            command.productId()
        );

    if (order == null || product == null) {
        throw new EntityNotFoundException();
    }

    order.changeProduct(product);
    order.changeQuantity(command.quantity());
}
```

This is an illustrative skeleton; tenant/authorization/business validation is needed. The shared `Product` is resolved from the DB and attached to the managed `Order`; the client-supplied `Product` object is not merged wholesale.

## 21. Does Deleting a Parent Require Loading the Shared Collection?

If deleting a `Student`:
- ORM mapping does not cascade `REMOVE` to `Course`.
- Join rows must be deleted per mapping or database constraint policy.
- You may need to clear the association before deleting the parent depending on mapping/provider/schema.
- `Course` entities do not need to be deleted.

If the association collection is very large, loading all `Course` entities just to delete memberships can be expensive. You can consider bulk/native deletion or DB FK `ON DELETE CASCADE` on the join table, while managing caches, callbacks, Envers, and the persistence context.

Do not use cascade `REMOVE` on `Course` as a way to avoid deleting join rows.

## 22. Deleting Associations via Collections and the Owning Side

With bidirectional `ManyToMany`, the owning side controls the join table. Modifying only the inverse collection may leave membership unchanged in the DB.

When removing a `Course` from a `Student`:

```java
student.removeCourse(course);
```

the helper should update both the owning collection and inverse collection in memory if both sides are held.

Logical SQL is:

```sql
DELETE FROM student_courses
WHERE student_id = ?
  AND course_id = ?;
```

Not:

```sql
DELETE FROM courses
WHERE id = ?;
```

This is the key distinction between deleting a link and deleting the target.

## 23. Soft Delete on Shared References

If `Product` is soft-deleted:
- Deleting an `Order` should not soft-delete `Product` just because of cascade `ALL`.
- Deleting membership may delete only the join row.
- `Product` soft delete must go through the `Product` lifecycle policy.
- Existing `Order`s may still need to display `Product` snapshots or references.
- Filters may hide `Product` from new queries while historical `Order`s still need to read it.

Soft delete does not make cascade semantics safer. A cascade `REMOVE` to a shared target can set the deleted marker on `Product` and make it disappear for all consumers.

## 24. Envers and Audit History Under Cascade REMOVE

If `REMOVE` cascades to a shared target, Envers can record a delete revision for that target if it is audited and the operation goes through the Hibernate lifecycle. That carries major audit consequences:
- `Product` may receive an invalid business delete revision.
- `Role` may vanish from other users' history.
- Collection memberships may be audited as altered.
- Historical reads may show the target unexpectedly deleted.

DB `ON DELETE CASCADE` or native SQL does not necessarily generate the same Envers per-entity audit events.

Test Envers if the application uses auditing:
1. Create two parents referencing the same target.
2. Commit the revision.
3. Delete one parent.
4. Verify the target has no delete revision if policy keeps the target.
5. Verify membership/association history.
6. Read the historical graph before and after.

## 25. Cascade and Optimistic Locking

Deleting a parent with cascade `REMOVE` can touch many child rows/entities. When version columns are present:
- Hibernate may check versions on each removed entity.
- Concurrent updates can trigger optimistic-lock failures.
- Delete order/lock order can cause deadlocks.
- A large cascade graph lengthens transactions.

Do not use `ALL` on shared graphs to replace explicit delete workflows. For dependent children, assess transaction size, lock behavior, and conflict handling.

## 26. Database Constraints Protect Shared References

For example, `Product` referenced by `OrderLine`:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_product
FOREIGN KEY (product_id)
REFERENCES products(id)
ON DELETE RESTRICT;
```

`RESTRICT`/`NO ACTION` constraints block deleting `Product` while references remain (exact timing depends on DBMS/constraint). This is the last line of defense when facing:
- Another service.
- Native SQL.
- Operational scripts.
- Concurrent transactions.
- Wrong cascade mappings.

Do not drop an FK just so `CascadeType.REMOVE` succeeds. An FK violation can be a signal that the mapping is trying to delete a shared target that should not be deleted.

### 26.1. Unique Keys and Indexes for Join Tables

Join tables should have a PK/UNIQUE `(student_id, course_id)` to prevent duplicate memberships, plus appropriate indexes for lookups from both sides. When deleting a `Student` or `Course`, indexes help the DB locate association rows efficiently.

## 27. `CascadeType.REMOVE` Does Not Replace Business Delete Policies

A delete operation may need to:
- Check status.
- Check for active references.
- Write an audit entry.
- Emit a domain event.
- Clean up association records.
- Anonymize PII.
- Retain invoice/order snapshots.
- Satisfy retention/legal hold rules.

Cascade `REMOVE` only propagates a lifecycle operation; it does not enforce those business rules.

Use an explicit service/use case for deleting shared entities. You can reject deletion if references remain, or soft-delete per policy; do not let an association annotation make business decisions.

## 28. Safe Mappings for Several Common Relationships

### Order -> OrderLine: private dependent child

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Explicit `REMOVE` may fit if deleting `Order` must delete `OrderLine`; `ALL` can sometimes fit if all lifecycle operations share the same boundary. Still, review merge/detach/refresh semantics and test thoroughly.

### OrderLine -> Product: shared catalog reference

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

No `REMOVE`/`ALL` cascade.

### Student -> Course: shared many-to-many

```java
@ManyToMany
@JoinTable(name = "student_courses", ...)
private Set<Course> courses = new HashSet<>();
```

No `REMOVE`/`ALL` cascade; manage only membership rows.

### User -> Role: shared security reference

```java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(name = "user_roles", ...)
private Set<Role> roles = new HashSet<>();
```

Do not cascade `REMOVE` to `Role`. Deleting a `User` must not delete shared permissions. Deleting a `Role` is a separate administrative use case checking all user assignments.

### Article -> Category: shared taxonomy reference

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
private Category category;
```

Deleting an `Article` does not delete `Category`. The `Category` lifecycle is managed by taxonomy/catalog.

## 29. When Can `CascadeType.ALL` Be Reasonable?

`ALL` can be appropriate when:
- The target is genuinely a dependent/private child.
- The target is not shared with other aggregates.
- Every cascade operation aligns with the domain lifecycle.
- Removing the parent must remove the child.
- Merge/refresh/detach propagation also makes sense.
- Reparenting is disallowed or explicitly managed.
- Database constraints and tests reflect the same ownership.

For instance, an `OrderAddress` belonging solely to one `Order` that cannot exist independently may fit cascade `ALL`, depending on mapping and lifecycle. Still, using `ALL` is not mandatory; declaring an explicit subset is usually easier to review.

### 29.1. Use Intentional Cascade Subsets

Instead of:

```java
cascade = CascadeType.ALL
```

you can use:

```java
cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE
}
```

or only:

```java
cascade = CascadeType.PERSIST
```

if those are the operations that actually need propagation. Do not include `REMOVE` merely because other operations need cascading.

## 30. Negative Test: Deleting One Parent Must Not Delete the Shared Target

This is an important integration test.

Scenario:
1. Create Product P.
2. Create Order A referencing P.
3. Create Order B also referencing P.
4. Commit.
5. Delete Order A.
6. Commit.
7. Open a fresh `EntityManager`.
8. Assert Product P still exists.
9. Assert Order B still references P.
10. Assert only Order A's association was removed.

The test can use FK `ON DELETE RESTRICT` as extra protection. If the mapping wrongly cascades `REMOVE`, the test catches the FK error or unintended deletion of `Product`.

## 31. ManyToMany Test: Membership Disappears, Target Remains Intact

```java
@Test
void deletingStudentDoesNotDeleteSharedCourses() {
    Long studentId;
    Long courseId;

    // Arrange: persist Student A, Student B, and Course C.
    // Both students are linked to Course C.
    // Commit transaction.

    // Act: delete Student A and commit.

    // Assert with a fresh EntityManager:
    // - Student A does not exist.
    // - Student B still exists.
    // - Course C still exists.
    // - Student B still has Course C.
    // - No join row remains for Student A.
}
```

This is pseudocode illustrating the test contract; the fixture must create two students sharing the course and use separate transactions/contexts. Do not assert only that `studentA` was deleted.

### 31.1. Query the Join Table Directly via SQL When Needed

You can query:

```sql
SELECT student_id, course_id
FROM student_courses
WHERE course_id = :courseId;
```

After deleting Student A, the result must still contain Student B's membership. This verifies the actual association table and prevents L1 collections from masking bugs.

## 32. Test Catching Cascade REMOVE on ManyToOne

Scenario:
1. Create Product P.
2. Create two `OrderLine`s referencing P.
3. Commit.
4. Delete OrderLine 1.
5. Flush/commit.
6. Assert Product P still exists.
7. Assert OrderLine 2 still exists and its FK still points to P.

If `OrderLine.product` cascades `REMOVE`, the test may:
- Hit an FK constraint violation when deleting P.
- Or delete P if no other references exist.
- Break catalog invariants.

Tests should run on a real DBMS so constraint behavior is verified.

## 33. Test PERSIST/MERGE Does Not Propagate to Shared Targets

In addition to delete tests, verify:
- Creating an `Order` with an existing `Product` does not try to persist a duplicate `Product`.
- Merging a detached `Order` does not accidentally overwrite `Product` name/price.
- `Product` updates go only through the `Product`-owning use case.
- Invalid `Product` IDs are rejected per policy.
- Cross-tenant `Product` IDs cannot be attached to an `Order`.

You can assert `Product`'s version/fields remain unchanged after an `Order` update. If `Product` has `@Version`, confirm the version does not increment when only `Order` changes.

## 34. Test orphanRemoval Only on Dependent Children

If `Order` privately owns `OrderLine`:
1. Create an `Order` with two lines.
2. Remove one line via the helper.
3. Flush/commit.
4. Assert the line was deleted.
5. Assert the remaining line still exists.
6. Assert the `Product` referenced by the line still exists.

This proves `orphanRemoval` deletes the private child without cascade-deleting the shared `Product`.

Do not configure `orphanRemoval` on shared `ManyToMany` targets; membership removal should delete the join row.

## 35. Test Envers and Audit Policies

If `Product`/`Role`/`Course` are audited:
- Deleting a parent must not create a delete revision for the shared target.
- Association membership has proper history if the mapping is audited.
- Target deletion happens only via the target-owning service.
- Native DB cascade has its own audit behavior.
- Historical snapshots remain readable per policy.

Audit tests matter because bad `REMOVE` cascade can produce history that is technically valid yet wrong in business terms.

## 36. Deleting Shared Targets with Reference Checks

If business logic needs to delete a `Product`, that must be a `Product` use case:

```java
@Transactional
public void deleteProduct(Long productId) {
    Product product =
        entityManager.find(Product.class, productId);

    if (product == null) {
        return;
    }

    if (orderLineRepository.existsByProductId(productId)) {
        throw new ProductStillReferencedException(productId);
    }

    entityManager.remove(product);
}
```

This example only illustrates a "do not delete while `OrderLine`s remain" policy. Applications may choose:
- Soft delete.
- Retire/inactive.
- Block if references remain.
- Anonymize.
- Physical deletion after retention.

Do not let deleting `Product` happen as a side effect of deleting an `OrderLine`.

### 36.1. Pre-Checks Must Be Protected by Database/Concurrency Controls

`existsByProductId()` followed by `remove()` can race with another transaction inserting a new reference. An FK remains the final safeguard. Depending on DBMS and policy, locking, transaction isolation, or a state transition before deletion may be needed.

While `Product` is referenced, DB FK `RESTRICT` prevents physical deletion even if the pre-check is raced.

## 37. Cascade and Multi-Tenant/Security Boundaries

Cascade `ALL` on a reference can cross tenant boundaries if an entity graph contains a target ID from another tenant and the ORM permits attaching that reference.

Design:
- Resolve shared targets within tenant/security scope.
- Use composite FKs if schema must guarantee tenant consistency.
- Do not accept arbitrary detached graphs from clients.
- Do not cascade `REMOVE` across shared references.
- Test identical logical IDs across multiple tenants.
- Check bulk/native paths and database row-level security if present.

Cascade is not an authorization mechanism. It does not check whether the caller has permission to delete the target.

## 38. Reviewing Mappings in Code Review

Whenever you see `CascadeType.ALL` or `CascadeType.REMOVE`, ask:
1. Can the target entity be referenced from elsewhere?
2. Can the target entity exist independently?
3. Does deleting the source genuinely require deleting the target?
4. Is the target managed by another module/service?
5. Is the association `ManyToOne`, `ManyToMany`, `OneToMany`, or `OneToOne`?
6. Is `mappedBy` present?
7. Does `orphanRemoval` fit private ownership?
8. Are FK/UNIQUE constraints protecting it?
9. Are Envers/callbacks/caches affected?
10. Is there an integration test proving shared targets remain intact?

If you cannot answer question 3 with an explicit business rule, do not add `REMOVE` cascade.

## 39. Finding Dangerous Cascades in a Repository

You can search quickly:

```shell
rg -n -U "@ManyToOne[\s\S]{0,300}CascadeType\.(ALL|REMOVE)" src
rg -n -U "@ManyToMany[\s\S]{0,300}CascadeType\.(ALL|REMOVE)" src
rg -n "CascadeType\.ALL|CascadeType\.REMOVE" src
```

Multi-line regexes are only hints; annotations can span lines or sit on getters, XML mappings, or generated metadata.

Review each match against association lifecycle. Do not blindly delete every `ALL`: some private dependent relationships may legitimately need cascade remove. Classify shared target vs. owned child.

## 40. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Deleting Order deletes Product | `ManyToOne` cascade `REMOVE`/`ALL` | Remove `REMOVE` cascade on shared reference |
| Deleting Student triggers FK violation on Course | `ManyToMany` cascade `REMOVE` | Delete only membership rows |
| Deleting a user makes Role vanish | `User.roles` cascade `ALL` | Manage `Role` independently |
| Creating Order duplicates Product | Cascade `PERSIST` to detached shared Product | Resolve target via managed reference |
| Updating Order overwrites Product name | Cascade `MERGE` over shared reference | Use command DTO and resolve Product |
| Deleting parent pulls down large graph | `ALL` on multiple shared associations | Design cascade per aggregate boundary |
| DB cascade deletes target unexpectedly | `ON DELETE CASCADE` FK placed on wrong side | Audit DDL and FK direction |
| Collection cleared yet target remains? | Misunderstood membership semantics | Check join-table rows and target table |
| `orphanRemoval` deletes shared entity | Misused `orphanRemoval` on wrong lifecycle | Use only for private dependent children |
| Audit shows wrong delete revision | `REMOVE` cascade to audited shared target | Fix mapping and test Envers |
| Shared target stale in cache | Native/DB cascade bypasses ORM cache | Evict/invalidate cache carefully |
| Non-portable cascade on ManyToMany | `REMOVE` unsuitable for association type | Follow Jakarta Persistence contract |
| `CascadeType.ALL` added to fix save error | Confused cascade with ownership/reference resolution | Pick `PERSIST`/`MERGE` subset or persist separately |
| Deleting Product sometimes works, sometimes fails FK | References sometimes present | Use explicit delete policy and FK |
| Pre-check shows zero references yet DELETE fails | Concurrent transaction added reference | DB constraint, locking/isolation, retry policy |
| Deleting Student loses Enrollment history | Enrollment lifecycle tied wrongly | Intermediate entity and retention policy |
| `merge()` mutates detached target | Overbroad cascade `MERGE` | Resolve managed target, update via owner service |
| Soft delete makes shared target vanish | `REMOVE` cascade triggers soft-delete marker | Do not cascade remove to shared targets |
| Rollback after cascade leaves side effects | Listener sent message/email before commit | Appropriate after-commit/outbox |
| Deleting parent loads thousands of targets | Wrong `REMOVE` cascade mapping | Delete join rows via query/DB policy, keep target |
| Test only asserts parent vanished | Didn't verify whether target stayed intact | Assert shared target and references after reload |

## 41. Process for Choosing Cascades on an Association

**Step 1 — Determine lifecycle.** Is the target entity a private child or a shared reference?

**Step 2 — Determine needed operations.** Do `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, or `DETACH` genuinely need to propagate?

**Step 3 — Do not pick `ALL` out of habit.** Enable only the meaningful subset.

**Step 4 — Check association type.** `REMOVE` cascade is only portable on `OneToOne`/`OneToMany` under Jakarta Persistence.

**Step 5 — Evaluate `orphanRemoval` separately.** Enable only when the child has private ownership and removal from the relation means delete.

**Step 6 — Check shared consumers.** Create a fixture with at least two parents referencing the same target.

**Step 7 — Check DDL.** FK/unique/join-table constraints must protect invariants.

**Step 8 — Test remove.** Delete one parent and verify the shared target remains intact.

**Step 9 — Test persist/merge.** Verify parent operations do not create/overwrite targets unexpectedly.

**Step 10 — Test cache/audit/transaction.** Check Envers, callbacks, soft delete, rollback, and concurrency if used.

**Step 11 — Review bulk/native paths.** DB-level cascades can bypass the ORM lifecycle.

**Step 12 — Document policy.** Document who owns the target and who has permission to delete it.

## 42. Scenario Exercises

### Exercise 1 — `CascadeType.ALL`

`OrderLine.product` is a `ManyToOne` to the `Product` catalog. Should `ALL` be used?

**Answer:** No by default. `Product` is shared; `REMOVE`/`MERGE`/`PERSIST` cascades can propagate lifecycle operations unexpectedly.

### Exercise 2 — Deleting Student

`Student` has a `ManyToMany` to `Course`. Should deleting a `Student` delete the `Course`?

**Answer:** No. Delete membership/join rows; keep `Course`.

### Exercise 3 — FK violation

Deleting an `OrderLine` makes Hibernate try to `DELETE Product`, and the DB reports an FK violation. Likely cause?

**Answer:** `REMOVE`/`ALL` cascade on `OrderLine.product`; `Product` is still referenced elsewhere.

### Exercise 4 — ALL vs. PERSIST

Need to cascade `PERSIST` to a private child. Is `ALL` required?

**Answer:** No. Declare only `CascadeType.PERSIST` if that is the sole operation needing propagation.

### Exercise 5 — Detached Product

A request sends a `Product` object with an existing ID. What can cascade `PERSIST` cause?

**Answer:** The provider may treat the object as detached needing persist, leading to entity-exists/duplicate-key errors. Resolve a managed reference by ID.

### Exercise 6 — Cascade MERGE

A detached `Order` holds an old `Product` name. What can cascade `MERGE` do?

**Answer:** Merge old state into the shared `Product` and unintentionally overwrite catalog state.

### Exercise 7 — `orphanRemoval`

Removing a `Course` from `Student`'s `ManyToMany`. Should `Course` be deleted as an orphan?

**Answer:** No. Delete the membership row; `Course` has an independent lifecycle.

### Exercise 8 — Private child

`Order` privately owns `OrderLine`. When deleting `Order`, can `REMOVE` be cascaded?

**Answer:** Can be appropriate if the child belongs exclusively to `Order` and lifecycle is clearly defined.

### Exercise 9 — JPA portability

Is `REMOVE` cascade on `ManyToMany` portable under Jakarta Persistence?

**Answer:** No. Portable applications should only use cascade `REMOVE` for `OneToOne`/`OneToMany`.

### Exercise 10 — Database cascade

What does DB `ON DELETE CASCADE` on `student_courses.student_id` delete when a `Student` is deleted?

**Answer:** The `Student`'s join-table rows; it does not automatically delete `Course` if the FK from join table to `Course` is configured normally.

### Exercise 11 — Product remains intact

After deleting Order A, Product P is still referenced by Order B. Key assertion?

**Answer:** Product P still exists and Order B still references P properly after reload.

### Exercise 12 — Cascade ALL on User.roles

Deleting a `User` deletes a `Role`. How to fix?

**Answer:** Remove `REMOVE`/`ALL` cascade on the shared `Role`; delete only the user-role membership.

### Exercise 13 — Intermediate entity

`Enrollment` has `enrolledAt` and `status`. Should a plain `ManyToMany` be kept?

**Answer:** An intermediate `Enrollment` entity models membership lifecycle/attributes more clearly; `Course` stays a shared reference.

### Exercise 14 — Soft delete

What can cascade `REMOVE` to a `Product` with `@SoftDelete` cause?

**Answer:** `Product` is marked deleted and disappears from queries even though many orders still need to reference it.

### Exercise 15 — Envers

What audit event can a wrong `REMOVE` cascade on an audited `Product` create?

**Answer:** An invalid business delete revision for `Product`, corrupting the historical graph.

### Exercise 16 — `getReference`

Does calling `getReference(Product.class, id)` immediately check if `Product` exists?

**Answer:** Not necessarily; the proxy may only detect a missing row when initialized. Perform lookup/validation if needed.

### Exercise 17 — Pre-check race

A service checks that `Product` has no references and deletes it; another transaction concurrently inserts an `OrderLine`. Final protection?

**Answer:** FK constraint, locking/isolation, or a controlled retire/disable workflow.

### Exercise 18 — Merge return object

`managed = em.merge(detached)`; which object should subsequent operations use?

**Answer:** The returned managed instance. The input object remains detached.

### Exercise 19 — DB cascade and callbacks

Native SQL deletes a parent, triggering DB `ON DELETE CASCADE`. Does `@PreRemove` on children run?

**Answer:** No. The database does not invoke Java entity lifecycle callbacks.

### Exercise 20 — Testing shared targets

A test deletes a parent and asserts only that the parent no longer exists. What is missing?

**Answer:** Asserting that the shared target still exists, other parents still reference the target, and the deleted parent's join rows are cleaned up properly.

## 43. Official References

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): cascade semantics, association mappings, orphan removal, and portable use of `REMOVE`.
- [Jakarta Persistence API — `CascadeType`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/cascadetype): cascade operations and the meaning of `ALL`.
- [Jakarta Persistence API — `ManyToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/manytoone): many-to-one associations and cascade configuration.
- [Jakarta Persistence API — `ManyToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/manytomany): many-to-many ownership and join-table mapping.
- [Jakarta Persistence API — `OneToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/onetomany): collection relationships, cascade, and orphan removal.
- [Hibernate ORM User Guide — Cascading](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc-cascade): Hibernate lifecycle cascade and orphan removal.
- [Hibernate ORM User Guide — Associations](https://docs.hibernate.org/orm/7.2/userguide/html_single/#associations): owning/inverse sides, many-to-one, one-to-many, and many-to-many.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc): persist, merge, remove, and managed state.
- [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): repository `save` semantics and persist/merge behavior.
- [PostgreSQL Documentation — Foreign Key Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): FK, `ON DELETE` actions, and referential integrity.

**Version note:** Core cascade semantics belong to Jakarta Persistence, whereas SQL ordering, exception timing, soft-delete integration, cache behavior, and Envers effects depend on Hibernate version, mapping, and DBMS. In particular, do not rely on a single provider's behavior for `REMOVE` cascade on non-portable association types. Run integration tests against your real schema, constraints, and deployed version.

## Conclusion

`CascadeType.ALL` is not a default choice for every association. It includes `REMOVE`, `MERGE`, `PERSIST`, `REFRESH`, and `DETACH`; therefore, on relationships to shared `Product`, `Course`, `Role`, `Customer`, or `Category` entities, it can grant one aggregate the power to alter or delete data owned by another aggregate. With bidirectional `ManyToMany`, deleting a parent usually only requires cleaning up membership rows in the join table while keeping target entities intact.

Distinguish dependent children from shared references based on business lifecycle, then declare explicit cascade subsets. `REMOVE` may fit private `OneToOne`/`OneToMany` children; `orphanRemoval` should likewise only be used when the child has private ownership. FK constraints and DB `ON DELETE` are separate mechanisms and do not replace ORM lifecycle or Envers callbacks.

An integration test with at least two parents referencing the same target is a simple way to catch dangerous bugs: delete one parent, commit, open a fresh Persistence Context, and prove the target still exists, the remaining parent stays linked properly, and the deleted parent's associations are cleaned up.
