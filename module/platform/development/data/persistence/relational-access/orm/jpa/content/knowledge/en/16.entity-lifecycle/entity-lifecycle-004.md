# Marking an Entity for Deletion with remove

In JPA/Hibernate, deleting a data row does not begin by writing a direct SQL `DELETE` statement. At the object layer, an application can call **`EntityManager.remove(entity)`** to indicate that a **managed entity** needs to be deleted from the persistence store.

The key lies in the word **marking**: calling `remove()` transitions the entity to the *removed* state in the persistence context; the SQL delete statement is typically synchronized to the database at **flush** time, and only when the **transaction commits successfully** is the deletion durably confirmed. On rollback, changes in the database are not committed. Along with this, relationships to other entities, foreign keys, cascades, optimistic locking, and business rules can determine whether a delete command is valid or rejected.

This lesson focuses on the entity lifecycle and how to use `remove()` in the right context: from a simple record to entities with relationships, from Java SE applications to Spring Data JPA, and from *hard delete* to cases where physical deletion should not be performed.

## 1. What Does EntityManager.remove() Actually Do?

The core method:

~~~java
entityManager.remove(entity);
~~~

The argument must be an **entity instance**, not a primary key value. Normally, this entity must currently be managed within the current persistence context.

Typical processing flow:

~~~text
Entity exists in the database
            |
            | em.find(...) or JPA query
            v
      MANAGED ENTITY
            |
            | em.remove(entity)
            v
       REMOVED STATE
            |
            | flush (explicit or at commit)
            v
      SQL DELETE is executed
            |
            | transaction commit succeeds
            v
   Record durably deleted in DB
~~~

Distinguish four points in time clearly:

1. **Find entity:** `find()` or a query brings the entity into the persistence context in the managed state.
2. **Call `remove()`:** JPA records the deletion intent and moves the entity to the removed state.
3. **Flush:** the provider synchronizes necessary operations with the database, typically issuing a `DELETE` statement and potentially raising constraint errors.
4. **Commit:** the transaction is confirmed. Before commit, an executed SQL DELETE can still be rolled back.

Do not write documentation or APIs assuming that **`remove()` immediately deletes data permanently**. SQL execution timing depends on the provider, flush mode, transaction, and pending operations.

### 1.1. Simple Example

Suppose the `notes` table has `id` and `content`. We want to delete the note with ID 15:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Note note = em.find(Note.class, 15L);

    if (note != null) {
        em.remove(note);
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

The code above shows basic usage in a Java SE application with a `RESOURCE_LOCAL` transaction:

- `em.find(Note.class, 15L)` looks up by primary key and returns a managed entity or `null`.
- `em.remove(note)` requests deletion of the managed entity.
- `tx.commit()` completes the transaction successfully while causing pending changes to flush per provider rules.
- If an error occurs, the transaction is rolled back; the `EntityManager` is closed in `finally`.

If the entity is not found, this example treats the delete operation as a **no-op**. Another API might choose to return a "not found" error, which is a business decision rather than a mandatory requirement of `remove()`.

## 2. A Complete Entity for Illustration

Defining `Note`:

~~~java
package com.example.notes;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "notes")
public class Note {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 1000)
    private String content;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private Long version;

    protected Note() {
        // Constructor for JPA
    }

    public Note(String content, Instant createdAt) {
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Content cannot be blank");
        }
        this.content = content;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getContent() {
        return content;
    }

    public void changeContent(String content) {
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Content cannot be blank");
        }
        this.content = content;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

A corresponding PostgreSQL schema:

~~~sql
CREATE TABLE notes (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    content VARCHAR(1000) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL
);
~~~

In the example, `@Version` helps the provider detect certain update/delete conflicts when multiple transactions affect the same record. Initializing `version` for new records and updating it across changes are handled by the JPA provider when the entity is persisted properly.

### 2.1. Creating First, Then Deleting in Another Transaction

Creating the note:

~~~java
Long noteId;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Note note = new Note(
        "Learning entity lifecycle",
        Instant.now()
    );

    em.persist(note);
    em.flush(); // Ensure data/ID is synchronized in transaction.

    noteId = note.getId();
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em.close();
}
~~~

In a real application, the `noteId` variable and error flow must be designed so the value is only used if the transaction commits successfully. The pattern above illustrates retrieving the key after synchronizing INSERT.

Deleting in another transaction:

~~~java
EntityManager deleteEm = emf.createEntityManager();
EntityTransaction deleteTx = deleteEm.getTransaction();

try {
    deleteTx.begin();

    Note managed = deleteEm.find(Note.class, noteId);
    if (managed != null) {
        deleteEm.remove(managed);
    }

    deleteTx.commit();
} catch (RuntimeException ex) {
    if (deleteTx.isActive()) deleteTx.rollback();
    throw ex;
} finally {
    deleteEm.close();
}
~~~

Point to remember: in the delete transaction, we load **a managed `Note` in `deleteEm`'s context**. The `note` object from the earlier creation transaction must not be assumed to be managed in the new context.

## 3. Removed Is a State in the JPA Lifecycle

The basic JPA entity lifecycle has these states:

| State | Meaning | Common Entry Points |
|---|---|---|
| **New / transient** | Newly created object, not yet managed by a persistence context | `new Note(...)` |
| **Managed** | Entity tracked by a context; changes can be synchronized | `persist()`, `find()`, query, `merge()` result |
| **Detached** | Previously managed entity, no longer in the context under consideration | `detach()`, `clear()`, `close()` |
| **Removed** | Entity marked for deletion in the context | `remove()` on a managed entity |

Conceptual diagram:

~~~text
          new Note(...)
                |
                | persist
                v
              MANAGED
              /     \
     detach /        \ remove
            v         v
        DETACHED    REMOVED
            |          |
            | merge    | flush -> DELETE
            v          | commit -> confirms deletion
         MANAGED       v
        (returned    DB no longer has row
         instance)
~~~

This illustrates object states and transactions; the database does not store a column with value "REMOVED" just because JPA put the entity in the removed state.

### 3.1. Removed Does Not Mean the Java Object Is Destroyed

~~~java
Note note = em.find(Note.class, 15L);
em.remove(note);

// The note variable still references a Java object.
System.out.println(note.getId());
~~~

Calling `remove()` does not delete the Java object from the heap, does not set the `note` variable to `null`, and does not automatically sever references from other objects. It changes how the persistence context treats this instance.

That is why you should not use the existence of a Java object in a variable, collection, or DTO to conclude that the record still exists in the database.

### 3.2. Is a Removed Entity Still Managed?

At the JPA lifecycle model level, **removed** is a distinct state from normal **managed**: the entity is tracked by the context for executing deletion, but it is no longer an active entity for normal ongoing modifications.

Do not rely on `contains()`, `find()`, or attribute modifications on a removed entity to recover it. It is best to treat `remove()` as an intentional state transition and finish the unit of work with commit/rollback.

### 3.3. After Rollback, Does the Object Automatically "Revert"?

Suppose:

~~~java
tx.begin();

Note note = em.find(Note.class, 15L);
em.remove(note);

tx.rollback();
~~~

Rollback ensures the uncommitted DELETE operation does not become a durable change in the database. However, **rollback is not an "undo" button for the Java object graph**. Entity state and validity to continue working after rollback depend on scope/context and provider; with an application-managed `EntityManager`, close the context after an error and open a new unit of work.

If you need to verify the record still exists after rollback, look it up again using a new `EntityManager` and appropriate transaction.

## 4. Only Call remove() on Managed Entities

A common mistake is fetching an object in transaction A, holding it in a controller, then bringing it into transaction B and calling `remove()` directly.

**Incorrect** example:

~~~java
EntityManager em1 = emf.createEntityManager();
Note detached = em1.find(Note.class, 15L);
em1.close(); // Loaded object becomes detached.

EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

try {
    tx2.begin();

    em2.remove(detached); // Wrong: detached does not belong to em2.

    tx2.commit();
} finally {
    if (tx2.isActive()) tx2.rollback();
    em2.close();
}
~~~

JPA does not require `remove()` to accept detached entities; the provider can throw `IllegalArgumentException` immediately or at synchronization time. Do not rely on an object having a valid ID as sufficient to delete it.

**Rule:** load or obtain a managed instance from the **exact persistence context** that will execute the delete.

### 4.1. Recommended Approach: Find Again and Remove

~~~java
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

try {
    tx2.begin();

    Note managed = em2.find(Note.class, detached.getId());

    if (managed != null) {
        em2.remove(managed);
    }

    tx2.commit();
} catch (RuntimeException ex) {
    if (tx2.isActive()) tx2.rollback();
    throw ex;
} finally {
    em2.close();
}
~~~

Benefits:

- Clearly separates the ID from the Java object in the previous transaction.
- Allows checking whether the record still exists.
- Allows validating business conditions, state, and caller permissions before deletion.
- The object passed to `remove()` is guaranteed to be managed if `find()` returned a valid instance.

### 4.2. Can You Merge and Then Remove?

Technically, in suitable situations:

~~~java
Note managedCopy = em.merge(detached);
em.remove(managedCopy);
~~~

`merge()` returns a managed instance, and you call remove on the **returned instance**, not the detached input object.

However, this is usually **not the preferred option for delete-by-ID** because:

- `merge()` has **state-copying** semantics from detached object to managed object.
- It can trigger cascade merge or unrelated changes before deletion.
- If the detached data is stale, its fields are untrustworthy as conditions for deletion.
- When the entity has already been deleted or has a version conflict, merge can exhibit case- and provider-dependent behavior/exceptions.
- Delete-by-ID is usually clearer when done via `find()` followed by checking conditions before `remove()`.

If a service receives a "delete Note ID 15" request, **pass the ID into the service, not a detached entity from the HTTP request**.

### 4.3. getReference() and remove()

If you know the ID and want to avoid loading all columns, you can sometimes obtain a reference:

~~~java
Note reference = em.getReference(Note.class, 15L);
em.remove(reference);
~~~

This can be suitable when only deleting by ID without inspecting attributes, but understand:

- The provider may still need to query to process `remove()`, callbacks, version, or associations.
- `getReference()` does not guarantee the record actually exists prior to the operation.
- For a non-existent ID, `EntityNotFoundException` or errors at flush/commit may occur depending on provider behavior.
- Deleting via reference does not replace validating business rules/authorization.
- If relationships/cascades exist, generated SQL can be more complex than expected.

In business cases involving state checks or needing a clear 404 response, `find()` is usually easier to reason about.

## 5. When Is the SQL DELETE Actually Issued?

JPA uses a *write-behind* model: the application works with managed entities and the persistence context accumulates changes to synchronize to the database when appropriate.

~~~java
tx.begin();

Note note = em.find(Note.class, 15L);
em.remove(note);

// Do not assume DELETE has already run here.

em.flush();
// Relevant pending changes are synchronized to the database.
// DELETE may be executed at flush time.

tx.commit();
// Transaction is confirmed successfully.
~~~

Distinction:

| Operation | Goal | Guaranteed committed? |
|---|---|---|
| `em.remove(note)` | Mark entity for deletion | No |
| `em.flush()` | Request synchronizing pending state with SQL | No |
| `tx.commit()` | Confirm transaction, flushing as needed | Yes, if commit succeeds |
| `tx.rollback()` | Cancel uncommitted transaction changes | No |
| `em.clear()` | Unmanage entities in context | Not a DB delete operation |

Flush can occur via explicit `flush()`, before certain queries depending on flush mode, or during commit. Do not assert that a SQL DELETE always runs **at the exact `remove()` line** or always waits until the exact `commit()` line.

### 5.1. Flush Can Detect Errors Before Commit

Suppose `Note` is referenced by another table with a `NOT NULL` foreign key and no dependent deletion policy. At `em.flush()`, the database may reject DELETE due to an FK violation.

~~~java
try {
    em.remove(note);
    em.flush(); // May encounter PersistenceException/constraint violation.
} catch (RuntimeException ex) {
    // Mark for rollback; do not continue as if the transaction were still valid.
    throw ex;
}
~~~

Errors can surface at flush **or** commit, depending on SQL ordering and the provider. Therefore an API must not report "deleted successfully" before the transaction actually commits.

### 5.2. What Does a SELECT After remove Reflect?

Because the entity is marked removed in the context, JPA has specific rules when looking up this identity again; you should not use calling `find()` or querying in the same context as proof that data has been permanently deleted.

To verify after commit:

~~~java
EntityManager verifyEm = emf.createEntityManager();
try {
    Note stillThere = verifyEm.find(Note.class, 15L);

    System.out.println(stillThere == null);
} finally {
    verifyEm.close();
}
~~~

The example assumes the delete transaction committed successfully, uses a new context, targets the same database, and has appropriate read conditions. Cache state, database replication, or transaction isolation must also be considered in complex systems.

## 6. remove() with New, Detached, and Removed Entities

Distinguish by input state:

| Argument State | Expectation for `remove()` |
|---|---|
| Managed | Marks entity for deletion; primary API behavior |
| New / transient | Remove command on the new entity itself is normally ignored; cascade REMOVE if appropriately declared may still be processed |
| Detached | Invalid as a managed entity; may receive `IllegalArgumentException` at operation or flush time |
| Removed | Already marked for deletion; do not call repeatedly expecting new effects |
| Not an entity object | Invalid argument; cannot pass `Long id` instead of an entity instance |

Example:

~~~java
Note newNote = new Note("Not persisted", Instant.now());

// This is not how to 'delete from DB' an unsaved object.
// No need to call remove just to discard a transient object.
~~~

If never `persist()`ed, the object has no corresponding record to delete. To "cancel creation" in code, simply do not persist it and let the object be garbage-collected once unreferenced.

For an already removed entity, do not keep editing fields hoping dirty checking will re-save changes as an active entity. To create a new record, you may need a new entity with a new identity and explicit business flow; do not use `remove()` and then arbitrarily re-`persist()` the same instance as an "undo" operation.

## 7. CascadeType.REMOVE: Deletion Can Propagate to Related Entities

An entity often has relationships with other entities. When deleting a parent entity, a major question is **whether child entities should be deleted along with it**.

JPA supports cascading:

~~~java
@OneToMany(
    mappedBy = "project",
    cascade = CascadeType.REMOVE
)
private List<ProjectTask> tasks;
~~~

`CascadeType.REMOVE` means when `remove()` is applied to a managed `Project`, the remove operation can be **propagated to related `ProjectTask` entities** according to JPA rules.

`CascadeType.ALL` includes `REMOVE`, so it can also cause deletion of related entities.

### 7.1. Example: Project Owning the Lifecycle of Task

Suppose a `Project` contains `Task`s, and every `Task` must belong to that `Project`. When a `Project` is permanently deleted, business rules allow deleting all `Task`s.

`Project` entity:

~~~java
package com.example.projects;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "projects")
public class Project {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @OneToMany(
        mappedBy = "project",
        cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
        orphanRemoval = true
    )
    private List<ProjectTask> tasks = new ArrayList<>();

    protected Project() {}

    public Project(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public void addTask(ProjectTask task) {
        Objects.requireNonNull(task);
        tasks.add(task);
        task.assignProject(this);
    }

    public void removeTask(ProjectTask task) {
        if (tasks.remove(task)) {
            task.assignProject(null);
        }
    }
}
~~~

`Task` entity:

~~~java
package com.example.projects;

import jakarta.persistence.*;

@Entity
@Table(name = "project_tasks")
public class ProjectTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id", nullable = false)
    private Project project;

    protected ProjectTask() {}

    public ProjectTask(String title) {
        this.title = title;
    }

    void assignProject(Project project) {
        this.project = project;
    }
}
~~~

This model illustrates **Task depending on Project's lifecycle**. Note that `project_id` is non-nullable in the schema, so `removeTask()` is only valid when `orphanRemoval = true` causes the provider to delete a `Task` no longer belonging to `Project`; removing `orphanRemoval` and merely setting `Project = null` could violate NOT NULL on flush.

In designs with task history, auditing, or archived-only projects, you may not want to delete all Tasks. Cascade must reflect **true business lifecycles**, not be a default on every `@OneToMany`.

### 7.2. remove(Project) vs. removeTask(task) Are Two Different Operations

~~~java
Project project = em.find(Project.class, projectId);

// Deletes both Project and Tasks via cascade remove.
em.remove(project);
~~~

Contrast with:

~~~java
Project project = em.find(Project.class, projectId);
ProjectTask task = ...; // A Task belonging to project, managed in context.

project.removeTask(task);
// With orphanRemoval = true, the detached Task can be marked for deletion.
// Project still exists.
~~~

Comparison table:

| Operation | Affected Entities |
|---|---|
| `em.remove(project)` | Deletes Project; cascade remove may delete Tasks |
| `project.removeTask(task)` with `orphanRemoval = true` | Deletes the Task removed from the relationship; Project remains |
| Only setting `task.project = null` when DB FK is NOT NULL | May violate constraint; must choose proper rule |
| `em.remove(task)` | Deletes specific Task; must synchronize object graph if Project's list is held |

When bidirectional entities remain in use within the same transaction, helper methods should maintain both sides in memory. If deleting a Task directly with `em.remove(task)`, an initialized `Project.tasks` collection may still hold the reference until code updates the object graph or the context is refreshed.

## 8. When NOT to Cascade REMOVE

This is a dangerous mistake in many models.

Suppose `Student` and `Course` have a many-to-many relationship:

~~~text
Student A ---- Course Java
Student B ---- Course Java
~~~

If Student A is deleted, Course Java still needs to exist because Student B is taking it. Do not configure:

~~~java
// Wrong if Course is shared and has an independent lifecycle:
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
~~~

`ALL` includes `REMOVE`, which can make the provider attempt to delete `Course` when deleting `Student`. That deletes a resource used by multiple entities, not just the link.

A more appropriate mapping:

~~~java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
~~~

To withdraw a student from a course:

~~~java
student.getCourses().remove(course);
~~~

This example assumes the getter permits modifying the collection and operates on the **owning side**. In production code, use a helper like `student.withdrawFrom(course)` to keep a bidirectional object graph consistent.

**Deleting a join-table link** is not **deleting the Course**. If you only want to withdraw from a course, collection/association operations are more appropriate than `em.remove(course)`.

### 8.1. ManyToOne Relationships Usually Do Not Cascade REMOVE to the Parent

For example, each `PurchaseOrder` belongs to one `Customer`:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Deleting a `PurchaseOrder` does not mean deleting the `Customer`. Other orders may reference the same `Customer`.

Do not place `cascade = CascadeType.REMOVE` on `ManyToOne` just for "convenience", because operations from child entities could propagate back to shared parent entities. Lifecycle ownership and business rules must be evaluated on both sides.

### 8.2. One-to-One Still Requires Checking Lifecycles

With `Account` and `AccountProfile`, if the profile is completely dependent on `Account`, `cascade = REMOVE` may make sense. However, if the profile has independent history to retain or is a record kept for data compliance policies, deleting `Account` does not necessarily physically delete the profile.

**1:1 multiplicity does not automatically imply cascade REMOVE.** Deletion rules must be based on actual dependency/lifecycle.

## 9. How Does Orphan Removal Differ from CascadeType.REMOVE?

Both can lead to deleting child entities, but their triggers differ:

| Mechanism | When It Activates | Typical Use Case |
|---|---|---|
| `cascade = CascadeType.REMOVE` | When parent has `remove()` called and the operation propagates to children | Deleting a Project deletes Tasks belonging to the Project |
| `orphanRemoval = true` | When a child is removed from an owning parent relationship per appropriate mapping | Removing a Task from a Project when the Task is no longer kept |
| `@ManyToMany` has no orphanRemoval | Does not apply semantics of "delete entity on the other side when unlinking" | Student withdrawing from Course only deletes join table row |
| Foreign key `ON DELETE CASCADE` | When DB deletes the referenced row, DB automatically deletes dependent rows | Enforcing referential integrity in SQL, not JPA cascade |

Example:

~~~java
Project managedProject = em.find(Project.class, projectId);

// Remove a Task from collection with orphanRemoval = true:
managedProject.removeTask(task);
~~~

If `Task` is designed as an exclusively owned component of `Project`, deleting `Task` when it no longer belongs to `Project` can be right. If `Task` is shared across multiple Projects, that model may not fit; do not use orphanRemoval to delete independent objects.

There is no `orphanRemoval` attribute on `@ManyToMany` in JPA. With many-to-many, removing an element from the owning-side collection primarily modifies the join table.

## 10. Foreign Key Constraints and Deletion Ordering

Final SQL DELETEs must still obey database constraints.

Example:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

If Customer 10 still has Order 100, the statement:

~~~sql
DELETE FROM customers WHERE id = 10;
~~~

can be rejected by the database due to the foreign key, unless the schema has a corresponding `ON DELETE` policy or child rows are already handled.

JPA `remove(customer)` **does not make foreign key constraints disappear**. A business policy must be chosen:

1. **Disallow deleting Customer while Orders exist:** return a meaningful error.
2. **Archive/soft delete Customer:** preserve keys and history, restrict subsequent operations.
3. **Allow deleting dependent data too:** only if business and retention policies permit; configure cascades/order/constraints properly.
4. **Anonymize personal data per policy:** does not mean deleting Orders, and must explicitly design which fields can change.

### 10.1. DELETE Ordering Is Determined by ORM and DB

When multiple entities have FK relationships, the provider may need to delete child records before deleting the parent. JPA cascade defines propagation semantics, while SQL is issued as coordinated by the provider/DBMS to satisfy constraints.

Do not write code expecting that the order of `remove(a)` and `remove(b)` calls always maps 1:1 to final SQL ordering. Integrity constraint errors can appear at flush/commit when the database checks related constraints.

### 10.2. Database ON DELETE CASCADE Is Not CascadeType.REMOVE

DDL:

~~~sql
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(id) ON DELETE CASCADE
);
~~~

If the database deletes an `orders` row, the database can automatically delete related `order_items` rows. This is a **database FK mechanism**.

Conversely:

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderItem> items;
~~~

is a **JPA mechanism** propagating the remove command to `OrderItem` entities.

Important differences:

- DB cascade can execute deletions without invoking each child's JPA callbacks.
- JPA cascade can cause the provider to load/manage dependent entities to perform deletions and corresponding callbacks.
- Combining both requires clearly understanding flush, the persistence context, callbacks, and provider cache state.
- DB cascade only fires along declared FK relationships; it does not mean every Java-side association is deleted accordingly.

Do not choose cascade based solely on "fewer SQL statements"; also consider auditing, domain events, and data lifecycles.

## 11. `@PreRemove` and `@PostRemove`

JPA has lifecycle callbacks to execute lifecycle-related logic:

~~~java
import jakarta.persistence.*;

@Entity
public class Document {

    @Id
    private Long id;

    private String title;

    @PreRemove
    void beforeRemove() {
        // Appropriate local checks/tasks before deletion.
    }

    @PostRemove
    void afterRemove() {
        // Callback after deletion operation in the persistence layer.
    }
}
~~~

General meaning:

- `@PreRemove` is invoked before the entity is deleted in the JPA workflow.
- `@PostRemove` is invoked after the entity deletion operation has been performed in the persistence layer, potentially at flush time; **it does not mean the transaction committed successfully**.
- Callbacks can live on the entity or on a configured entity listener.

### 11.1. Do Not Send Emails Directly in Delete Callbacks

If `@PostRemove` sends a "document deleted" email, yet the transaction ultimately rolls back, the sent email cannot be rolled back with the database. This is a mismatch between an external side effect and the transaction.

For business workflows needing post-commit notifications:

- The service determines the deletion outcome.
- Write an event/outbox record in the same DB transaction if delivery guarantees are required.
- A worker processes the outbox after commit, supporting retry/idempotency.
- Or use framework-appropriate post-commit events, while understanding guarantee and error-handling mechanisms.

Do not use lifecycle callbacks as an arbitrary place to query/modify batches of entities via `EntityManager`, creating hidden dependencies and potentially violating callback restrictions/semantics. Keep callbacks short and focused.

### 11.2. Callbacks Do Not Run for All Deletion Methods

JPQL bulk DELETE or direct native SQL can bypass JPA-managed entity lifecycle callbacks and cascades. Therefore, if auditing is mandatory, do not rely exclusively on `@PreRemove/@PostRemove` when the application also uses bulk SQL or external writers outside the ORM.

## 12. Bulk DELETE Differs from EntityManager.remove()

JPA supports deleting multiple rows via JPQL:

~~~java
int count = em.createQuery(
        """
        DELETE FROM Note n
        WHERE n.createdAt < :cutoff
        """
    )
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Benefit: can delete many rows in one bulk database statement without loading each entity first. However, its semantics **differ** from calling `remove()` on each managed entity.

| Characteristic | `em.remove(entity)` | JPQL bulk `DELETE` |
|---|---|---|
| Input | Managed entity instance | Query condition |
| Must load entity? | Usually yes, or managed/reference | No need to load each entity |
| Updates entity state in context | Yes | Bulk operates directly on DB |
| JPA lifecycle callbacks | Applied per JPA removal mechanism | Does not invoke callbacks for each deleted entity |
| JPA cascade remove | Yes if mapping matches | Does not automatically JPA-cascade per entity |
| Automatic optimistic locking via `@Version` | Can check version in entity operation | Bulk DELETE does not carry the same entity removal version mechanism |
| Persistence context | Tracks removed entity | Existing managed entities may become stale |
| Suitable for | Deleting a few entities with domain/lifecycle rules | Intentional mass cleanup with explicit constraint handling |

### 12.1. Bulk DELETE and Stale Persistence Context

~~~java
Note note = em.find(Note.class, 15L);

int deleted = em.createQuery(
        "DELETE FROM Note n WHERE n.id = :id"
    )
    .setParameter("id", 15L)
    .executeUpdate();

// The note variable may still be treated by the persistence context as managed
// with its state from before the bulk DELETE.
~~~

Bulk operations do not go through each managed object's entity lifecycle, so the context may fail to reflect the database after the delete command.

A common strategy after bulk DML is managing pending changes and then `clear()`ing/creating a new context, while understanding:

- `clear()` detaches all entities and can discard unflushed changes.
- `flush()` before a bulk operation may be needed to ensure pending DML synchronizes in the proper order.
- Old references still exist in the Java object graph, yet are no longer trustworthy data after bulk execution.
- DB foreign key cascades and auditing must be considered separately.

If a Spring Data JPA project uses a repository delete query with `@Modifying`, options exist for flushing/clearing the context; usage must fit the transaction and entire unit of work.

### 12.2. Bulk DELETE Is Not Always Safer

Mass deletion can create large locks, long transactions, index/replication impact, and constraint violations. If FK constraints exist, SQL DELETE must still satisfy them or DB cascade policies. Do not use bulk delete just to dodge cascades or entity business rules.

## 13. Deleting in Spring Data JPA

In Spring Boot/Spring Data JPA, you can write a service with a transaction:

~~~java
package com.example.notes;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NoteService {

    private final NoteRepository notes;

    public NoteService(NoteRepository notes) {
        this.notes = notes;
    }

    @Transactional
    public void deleteById(Long id) {
        Note note = notes.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Note not found: " + id
                )
            );

        notes.delete(note);
    }
}
~~~

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface NoteRepository extends JpaRepository<Note, Long> {
}
~~~

Meaning:

1. The service opens/joins a transaction via Spring's mechanism.
2. `findById()` normally fetches a managed `Note` in the transaction's persistence context.
3. `delete(note)` requests deleting the entity via the corresponding repository/provider mechanism.
4. Transaction commit completes synchronization of changes, or rolls back if an error occurs.

Do not mix manual `em.getTransaction().begin()` with Spring-managed transactions. Specific repository methods like `deleteById()` can vary in "not found" policy, queries, and detached handling depending on Spring Data JPA version; when business logic must inspect state before deleting, `findById()` followed by `delete(note)` exposes logic more clearly.

### 13.1. Using EntityManager Directly in Spring

~~~java
@Service
public class NoteDeletionService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void delete(Long id) {
        Note note = em.find(Note.class, id);

        if (note == null) {
            throw new IllegalArgumentException("Note not found");
        }

        em.remove(note);
    }
}
~~~

Spring can inject an `EntityManager` proxy bound to the current transaction. Do not hold an application-managed `EntityManager` shared across HTTP requests. Inside the transactional service, `em.find()` and `em.remove()` operate in the appropriate context.

### 13.2. Why You Should Not Delete in a Controller

If a controller receives a deserialized JSON entity, this object is not a managed entity from a persistence context. Passing it directly to `remove()` easily causes detached errors or ID/authorization confusion.

API design should accept keys:

~~~text
DELETE /notes/15
        |
        v
Controller receives id = 15
        |
        v
@Transactional service
        |
        +-- check access permissions
        +-- em.find(Note.class, 15)
        +-- check business state
        +-- em.remove(note)
        +-- commit
        |
        v
Response based on transaction outcome
~~~

API rules when an ID does not exist may be 404 or an idempotent no-op without error, depending on the application contract; do not let incidental repository details dictate the public contract.

### 13.3. Self-Invocation and `@Transactional`

In standard Spring proxy setups, calling a `@Transactional` method from another method **on the same instance** may bypass the proxy, causing the annotation not to apply as expected.

If a transaction is an essential precondition for deletion, place the boundary on a public service method called through the appropriate Spring-managed bean/transaction proxy. This is a transaction wiring issue, not a difference in JPA `remove()` semantics.

## 14. Soft Delete: When Business Rules Forbid Physical Deletion

Much data should not disappear merely because of a "delete" action in the UI:

- Paid orders must be kept for reconciliation.
- Invoices/vouchers have separate cancellation or adjustment workflows.
- Accounts with interaction history must preserve referential integrity.
- Records requiring auditing, compliance, recovery, or retention policies.

A common choice is **soft delete**: updating a status flag to mark inactive instead of SQL DELETE.

~~~java
@Entity
@Table(name = "documents")
public class Document {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    protected Document() {}

    public boolean isDeleted() {
        return deletedAt != null;
    }

    public void markDeleted(Instant when) {
        if (deletedAt == null) {
            deletedAt = when;
        }
    }
}
~~~

Service:

~~~java
@Transactional
public void archiveDocument(Long id) {
    Document document = em.find(Document.class, id);
    if (document == null) {
        throw new IllegalArgumentException("Document does not exist");
    }

    document.markDeleted(Instant.now());
    // Dirty checking -> UPDATE deleted_at = ...
    // Do not call em.remove(document).
}
~~~

With this approach:

- The entity stays in the DB, keeping its PK and FKs.
- Data no longer appears in business queries that actively filter `deleted_at IS NULL`.
- Can retain timestamp/actor metadata if business rules require.
- Unique constraints must be handled: for example, can a soft-deleted code be reused?

### 14.1. Soft Delete Is Not a Syntax Change to `remove()`

In standard JPA mapping, `em.remove()` represents removing an entity from persistence. If you want behavior like "remove that actually runs UPDATE deleted_at", some Hibernate versions offer provider-specific mechanisms like `@SQLDelete` or dedicated soft-delete support.

They are **not fully portable across JPA**, and have implications for cascades, filters/queries, associations, second-level cache, and lifecycle callbacks. The clearest domain approach is defining an `archive()/markDeleted()` method and updating state rather than calling `remove()`.

If an organization still chooses to override delete operations with Hibernate-specific features, consult the exact version's documentation and consistently design all read, count, FK lookup, collection, and restore paths.

### 14.2. Deleting Personal Data: Soft Delete May Not Be Enough

Setting `deleted_at` does not equal erasing or anonymizing personal data under data protection policies. The application may need separate workflows for retention limits, access restriction, anonymization, or actual erasure. Specific requirements must be determined by applicable laws and policies.

## 15. Concurrency: What Happens When Two Users Edit and Delete?

Suppose two transactions both read `Note` ID 15 at version 3:

~~~text
Transaction A                  Transaction B
----------------------------------------------------
SELECT Note 15, version = 3
                               SELECT Note 15, version = 3
                               UPDATE content, version = 4
                               COMMIT
em.remove(note version 3)
DELETE with version check
=> Possible OptimisticLockException
~~~

When an entity has `@Version`, the JPA provider uses optimistic locking to detect operations based on stale state/version. Deletion can fail instead of silently deleting a record just updated by another transaction.

**The identity map only guarantees a single instance within one context**; it does not resolve conflicts between two separate transactions.

### 15.1. Choosing a Policy When Encountering OptimisticLockException

An application strategy:

1. Roll back the failed transaction.
2. Open a new transaction/persistence context to read the latest state.
3. Notify the user that data changed, or perform a bounded retry if business rules permit.
4. If retrying, re-check permissions, state, and deletion preconditions; do not assume the old request is still valid.
5. Do not continue using an `EntityManager` in a failed transaction state as if nothing happened.

Do not automatically retry every delete command in all cases. A permanent deletion may require re-confirmation once another user has edited the entity.

### 15.2. Pessimistic Locking

When tight coordination of updates/deletes is required, you can use:

~~~java
Note managed = em.find(
    Note.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

if (managed != null) {
    em.remove(managed);
}
~~~

This lock usually requires an active transaction and is implemented via DBMS/provider locking mechanisms. It can increase contention, deadlocks, or lock timeouts. Do not enable heavy locking on every delete operation without need.

### 15.3. Bulk DELETE Bypasses Part of Entity Removal Protections

A JPQL `DELETE FROM Note n WHERE n.id = :id` does not automatically apply the same optimistic version check and lifecycle callbacks as `remove(managedNote)`. If strong conflict detection is required, use versioned entity removal or write DML with explicit version predicates and check affected row counts under a consistent strategy.

## 16. Protecting Delete Operations at the Business Layer

Before calling `remove()`, the service often needs to verify multiple conditions:

~~~java
@Transactional
public void deleteDraftOrder(Long orderId, Long actorId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order does not exist");
    }

    authorization.requireCanDelete(actorId, order);

    if (!order.isDraft()) {
        throw new IllegalStateException(
            "Only orders in DRAFT state can be deleted"
        );
    }

    em.remove(order);
}
~~~

The example assumes `authorization` and a `PurchaseOrder` entity with `isDraft()`. The goal is separating rules clearly:

- **JPA knows how to delete an entity.**
- **The domain service decides whether the entity may be deleted.**
- **Database constraints enforce data rules even if code is called improperly.**

When conditions can change concurrently, design `@Version`, locking, or appropriate SQL predicates; checking `order.isDraft()` and calling `remove()` does not alone prevent every race condition.

### 16.1. Idempotency of HTTP DELETE

In HTTP, DELETE is designed to be idempotent in intended effect: calling delete on the same resource multiple times should not produce uncontrolled side effects.

However, the response when the entity is already gone can vary by API contract:

- Return 204 for successful deletion and possibly repeated deletions if the system treats "already absent" as the desired state.
- Return 404 if the API needs to inform the caller the resource does not exist.
- Return 409 if business rules forbid deletion due to state or references.

These choices do not change the fact that `EntityManager.find()` returns `null` when the PK does not exist. Also watch events/audits on request retries: do not emit "successfully deleted" events twice for a single action if the system requires once-only effects.

## 17. Testing remove Behavior Properly

For database operations, tests should distinguish:

- Whether `remove()` was called on a managed entity.
- Whether the delete transaction committed.
- Whether the record is gone in a **new context**.
- Whether related entities that should be preserved remain intact.
- Whether rollback keeps DB data as expected.

### 17.1. Testing Deleting a Note

JUnit pseudocode assuming `EntityManagerFactory` and a helper to create a `Note`:

~~~java
@Test
void removeNoteDeletesItsRowAfterCommit() {
    Long id = createCommittedNote("Delete me");

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Note note = em.find(Note.class, id);
        assertNotNull(note);

        em.remove(note);
        tx.commit();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        assertNull(verify.find(Note.class, id));
    } finally {
        verify.close();
    }
}
~~~

This is an illustrative test structure, not a complete class with imports/setup/teardown. The test uses a **new `EntityManager`** when verifying after commit to avoid interference from state in the old context.

### 17.2. Testing Rollback

~~~java
@Test
void rollbackKeepsRowInDatabase() {
    Long id = createCommittedNote("Keep me");

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Note note = em.find(Note.class, id);
        assertNotNull(note);

        em.remove(note);
        em.flush();

        tx.rollback();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        assertNotNull(verify.find(Note.class, id));
    } finally {
        verify.close();
    }
}
~~~

The goal is confirming that **uncommitted delete statements are undone in the DB**. Using a new context also avoids confusion with objects marked removed in the rolled-back transaction.

### 17.3. Testing Relationships

For Project–Task:

- Delete Project -> verify Project is gone and lifecycle-dependent Tasks are deleted per policy.
- Delete one Task -> Project remains.
- For Student–Course -> withdrawing from a course only removes the join-table row; both entities remain.
- For Customer–Order -> deleting a Customer with Orders must follow policy: block, archive, or handle dependent data appropriately.
- Do not assert only against in-memory collections; check actual committed data with a new context.

### 17.4. Testing FK Errors and Version Conflicts

A useful test creates two independent transactions modifying/deleting the same `@Version`ed entity to observe conflict detection at flush/commit. Order transactions properly and avoid sharing one `EntityManager` across two threads.

Constraint tests should also verify that deleting a parent is rejected when children still reference it and the policy disallows cascading. Do not let test auto-DDL create a schema lacking FKs compared to production.

## 18. Common Mistakes

### Mistake 1: Calling remove() with an ID

~~~java
em.remove(15L); // Wrong: argument must be an entity instance.
~~~

Correct way:

~~~java
Note managed = em.find(Note.class, 15L);
if (managed != null) {
    em.remove(managed);
}
~~~

### Mistake 2: Calling remove() on a Detached Entity

~~~java
Note detached = previousEntityManager.find(Note.class, 15L);
previousEntityManager.close();

currentEntityManager.remove(detached); // Not currently managed.
~~~

Reload the entity by ID in the current context or use an intentionally designed detached handling strategy.

### Mistake 3: Thinking remove() Immediately Means Committed DELETE

~~~java
em.remove(managedNote);
sendDeletionSuccessEmail(); // Potentially too early.
~~~

The transaction can still roll back due to FK errors, optimistic locking, or other failures. Send notifications after commit or use an outbox.

### Mistake 4: Using CascadeType.ALL on Every Relationship

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Tag> tags;
~~~

Deleting an entity can propagate to shared Tags. Only cascade REMOVE when the other entity truly belongs to this entity's lifecycle.

### Mistake 5: Using remove() to Unlink an Association

~~~java
em.remove(course); // Wrong if you only want a student to drop a course.
~~~

Edit the owning collection or delete the join entity `Enrollment` if Enrollment is modeled separately.

### Mistake 6: Calling clear() to "Finish Deletion"

`clear()` only detaches entities; it does not commit or execute row deletions in the database. If pending deletions have not flushed when clear is called, understand those changes may no longer synchronize as desired.

### Mistake 7: Using Bulk DELETE and Continuing to Trust Loaded Managed Entities

JPQL bulk DML can bypass the persistence context. After bulk delete, the context may retain entities already deleted in the DB. Use flush/clear or a new context according to transaction rules.

### Mistake 8: Relying on FK Cascade as If It Triggers JPA Callbacks

Database `ON DELETE CASCADE` can delete child rows without running JPA `@PreRemove/@PostRemove` for each child. If auditing is required, design an appropriate mechanism at the right layer.

### Mistake 9: Always Hard-Deleting Historical Data

Orders, vouchers, or data needed for reconciliation should often not be physically deleted. Analyze archive/void states, retention laws, and business constraints before calling `remove()`.

### Mistake 10: Deleting an Entity Updated by Another Transaction Without Concurrency Handling

With `@Version`, `OptimisticLockException` signals a conflict that must be handled. Do not "turn off version for deletes" just to eliminate the error when business rules require protecting data.

## 19. Practical Workflow for Delete Operations

A clear workflow in a service:

1. **Determine delete type:** hard delete, soft delete, archive/void, or unlink only?
2. **Open an appropriate transaction:** using `EntityTransaction` in Java SE or `@Transactional` in Spring.
3. **Find the managed entity:** `em.find(Entity.class, id)`; handle `null` intentionally.
4. **Check permissions and business rules:** status, ownership, historical constraints.
5. **Review relationships:** `CascadeType.REMOVE`, `orphanRemoval`, FKs, shared entities, DB `ON DELETE`.
6. **Call `em.remove(managedEntity)`** if it is genuinely a hard delete of the entity.
7. **Flush if early error detection is needed:** understand flush is not commit.
8. **Commit or roll back:** do not report durable success before commit.
9. **Handle post-commit side effects:** events, emails, outbox, cache invalidation per architecture.
10. **Verify result via a new unit of work** when testing or verifying post-commit state.

### Action Selection Table

| Business Goal | Typically Appropriate JPA/Domain Operation |
|---|---|
| Delete a Note no longer needed | `find()` -> `remove()` in transaction |
| Delete a Project and all dependent Tasks | `remove(project)` + lifecycle-appropriate cascade |
| Remove a Task from a Project when Task is not kept | `orphanRemoval = true` with proper helper |
| Student withdraws from a Course | Remove association in join table, **do not remove Course** |
| Delete an Enrollment entity | `remove(enrollment)`; keep Student/Course |
| Cancel a paid order | Transition status / potentially create refund workflow or keep history, do not default to hard delete |
| Clean up large volumes of old log rows | Consider bulk DELETE with clear transaction, FK, and cache management |
| Delete by ID received from API | Service checks permissions, `find()` managed then `remove()` |
| Delete while keeping audit trail | Design soft delete/archive or compatible audit flow |

## 20. Applied Exercises

### Exercise 1 — Managed and Detached

Given:

~~~java
EntityManager em1 = emf.createEntityManager();
Note n = em1.find(Note.class, 10L);
em1.close();

EntityManager em2 = emf.createEntityManager();
em2.remove(n);
~~~

Question: Why might this operation fail? Rewrite it as a safe transaction using ID and a managed instance.

**Hint:** `n` is detached after `em1.close()`; `em2` does not manage that object.

### Exercise 2 — Flush and Rollback

A transaction executes `find()`, `remove()`, `flush()`, and then `rollback()`. Does the record still exist afterward if it had been committed beforehand?

**Hint:** SQL DELETE may have run at flush, yet it was not committed; rollback reverts uncommitted database changes.

### Exercise 3 — Cascade on Many-to-Many

User A and User B both have Role `ADMIN`. A developer puts `@ManyToMany(cascade = ALL)` on `User.roles`, then deletes User A.

Analyze why this is dangerous and fix the mapping to delete User A without deleting Role `ADMIN`.

### Exercise 4 — Parent/Child

A `Project` has three `Task`s and `@OneToMany(cascade = REMOVE, orphanRemoval = true)`. Distinguish:

- `em.remove(project)`;
- `project.removeTask(task1)`;
- `em.remove(task1)` without synchronizing Project's collection.

Which objects does each operation affect, and what must be watched in the in-memory object graph?

### Exercise 5 — Deleting a Customer with Orders

Table `orders.customer_id` is a `NOT NULL` FK to `customers.id`. There is no `ON DELETE CASCADE`. If `remove(customer)` is called, what can happen at flush/commit?

Propose three valid policies depending on business rules: block deletion, archive/soft delete, or handle dependents when truly permitted.

### Exercise 6 — Bulk DELETE

Code loads Note 10 with `find()` and then runs JPQL `DELETE FROM Note n WHERE n.id = 10`. Afterward, it continues using the previous `Note` object.

Explain the stale persistence context issue and how to manage transaction/clear or use a new context.

### Exercise 7 — Optimistic Locking

Two transactions both read `Note` version 3. One edits content and commits version 4; the other tries to delete using the version 3 instance. When can `OptimisticLockException` arise? How should the service handle it?

### Exercise 8 — Soft Delete

Design a `Document` entity with `deletedAt` and a `markDeleted()` method. Write a soft-delete service and a query returning only Documents with `deletedAt IS NULL`. Explain why calling `em.remove(document)` is not equivalent to `markDeleted()` in standard JPA.

## 21. Key Takeaways

- **`EntityManager.remove(entity)` marks a managed entity for deletion.**
- **Removed is a lifecycle state**, not a command that nulls a Java variable or always deletes from the DB immediately.
- **Flush executes SQL synchronization; commit confirms the transaction.** Errors can appear at flush or commit.
- **Pass only managed entities.** For detached entities, usually `find()` again by ID in the current context before calling `remove()`.
- Do not habitually call `persist()` or `merge()` to "save" a `remove()` operation; only use them when semantics genuinely require.
- **CascadeType.REMOVE** can delete related entities; avoid using it with shared objects or independent lifecycles.
- **Orphan removal** and **removing many-to-many links** behave differently from deleting endpoint entities.
- Database FK, UNIQUE, NOT NULL, and ON DELETE rules still determine whether DELETE is valid.
- `@PreRemove/@PostRemove` are JPA callbacks, not proof a transaction committed; bulk DML and DB cascades may not fire corresponding callbacks.
- **JPQL bulk DELETE** can be faster for mass deletion, yet bypasses entity lifecycle/cascades and can leave the persistence context stale.
- For data needing auditing or history, consider **soft delete/archive/void** instead of hard delete.
- Use `@Version`, transactions, and appropriate locking when deleting entities that others may update concurrently.
- In Spring, place `@Transactional` boundaries on services and do not directly delete objects received from requests as if they were managed entities.

**Core principle:** `remove()` is an action within the **JPA unit of work**, not merely shorthand for SQL DELETE. A proper delete operation selects the right object and state, maintains transaction boundaries, handles dependent relationships, and only confirms success after the database has committed.
