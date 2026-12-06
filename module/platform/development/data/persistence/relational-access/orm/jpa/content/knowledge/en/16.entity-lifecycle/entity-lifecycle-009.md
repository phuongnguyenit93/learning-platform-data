# Handling Deleted or Non-Existent Entities in the Database

In **Jakarta Persistence (JPA)**, a Java object annotated with `@Entity` can pass through multiple states: newly created (*new*), currently managed (*managed*), detached from the persistence context (*detached*), and marked for deletion (*removed*). When an entity is deleted or its corresponding row no longer exists in the database, how the application handles it must depend on the **object's JPA state**, the **actual state of the row in the database**, and **when the transaction is flushed/committed**.

Two seemingly similar situations are actually very different:

1. **The application intentionally calls `entityManager.remove(entity)`:** the entity is marked `removed` in the persistence context; the SQL `DELETE` may only execute later, at flush or commit.
2. **A row has disappeared from the database:** possibly due to another transaction, bulk/native SQL operations, database-level cascades, administrative jobs, or simply because the requested ID does not exist. An old Java object may still sit in memory, yet it does not guarantee that row still exists.

If handled improperly, the application might return deleted data, accidentally delete related entities, misuse `getReference()`, hit optimistic locking errors, or return inconsistent API responses.

This lesson guides you through identifying each situation, using the right JPA APIs, handling transactions and errors, distinguishing soft delete from physical deletion, and designing appropriate behavior for the service layer and HTTP APIs.

## 1. Two Concepts to Separate: Object State and Database Row

Suppose a task-management application has a `tasks` table:

| id | title | status | version |
| ---: | --- | --- | ---: |
| 101 | Write documentation | OPEN | 0 |
| 102 | Review code | DONE | 2 |

When `EntityManager` loads row 101, the application may hold the object:

```java
Task task = entityManager.find(Task.class, 101L);
```

At this moment there are two related yet distinct things:

- **Java object `task`:** an instance with attributes `id`, `title`, `status`, etc., tracked by the persistence context.
- **Database row `tasks.id = 101`:** a record existing in the database subject to constraints, transaction isolation, and locking.

Visualization:

```text
                    Persistence Context
                  +----------------------+
                  | Task object #101     |
                  | state: MANAGED       |
                  | title: Write docs    |
                  +----------------------+
                             |
                             | mapped by @Id
                             v
                         Database
                  +----------------------+
                  | tasks.id = 101       |
                  | title = Write docs   |
                  +----------------------+
```

After `entityManager.remove(task)`, the Java object **does not disappear from memory**, yet is marked for deletion in the JPA lifecycle. After a `DELETE` operation from another transaction, the database row can vanish **without the Java object in the current context automatically knowing**.

Therefore, checking `task != null` only answers that the Java variable holds an object; it **does not prove** the database row still exists at the present time.

## 2. The Four Entity States and Their Meaning When Deleting

JPA defines four basic lifecycle states:

| State | Typical Origin | Does JPA Manage Changes? | Meaning for Deletion |
| --- | --- | --- | --- |
| **New/transient** | `new Task(...)` | Not yet | No row saved by JPA yet; database deletion is not needed for a new object. |
| **Managed** | `find()`, JPA query, successful `persist()` per lifecycle | Yes | Can call `remove()` to request deletion. |
| **Removed** | Calling `remove()` on a managed entity | Being processed under deletion lifecycle | Provider will delete corresponding row on sync; must not keep using as a normal managed entity. |
| **Detached** | `detach()`, `clear()`, closing EntityManager | No | Direct `remove()` does not accept detached entities under the JPA contract. |

Overview flow:

```text
  new Task(...)
       |
       | persist()
       v
    MANAGED ------ remove() ------> REMOVED
       |
       | detach(), clear(), close()
       v
    DETACHED
       |
       | merge() -> returns managed instance
       v
    MANAGED (returned instance)
```

The diagram shows common state transitions. Some special transitions depend on operations and JPA rules; do not assume every method is valid on every state.

**Removed is an entity state in the persistence context; it does not mean the row has already been DELETED immediately.**

### 2.1. New Unsaved Entity

```java
Task task = new Task("Write documentation");
```

The object exists in memory but has no record yet. There is no point looking for a database row to delete if it was never persisted.

### 2.2. Existing Managed Entity

```java
Task task = em.find(Task.class, 101L);

if (task != null) {
    em.remove(task);
}
```

This is the basic workflow: load the managed instance, then request deletion. Deletion is synchronized according to the transaction.

### 2.3. Entity Already Marked Removed

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

// Do not keep editing task as a normal entity.
```

The `remove()` method does not free Java memory, nor does it mean all already-loaded associations automatically vanish from other objects in memory. The application must treat that object as **no longer an active record** in the business flow.

### 2.4. Detached Entity

```java
Task detachedTask = /* received from old context */;

// In a new EntityManager:
em.remove(detachedTask); // Not a valid usage.
```

`remove()` requires a managed entity. With a detached entity, JPA may throw `IllegalArgumentException`. The usually safe approach is fetching a managed instance by ID in the new transaction before deleting.

## 3. Sample Entity for Illustration

Use a `Task` entity with an auto-generated key and a version to demonstrate both normal deletion scenarios and update conflicts.

```java
package com.example.tasks;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "tasks")
public class Task {
    public enum Status {
        OPEN, DONE
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private Status status = Status.OPEN;

    @Version
    @Column(nullable = false)
    private Long version;

    protected Task() {
        // Constructor for JPA.
    }

    public Task(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Status getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }

    public void markDone() {
        this.status = Status.DONE;
    }

    public void rename(String newTitle) {
        this.title = newTitle;
    }
}
```

Illustrative PostgreSQL schema:

```sql
CREATE TABLE tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_tasks_status
        CHECK (status IN ('OPEN', 'DONE'))
);
```

`@Version` is metadata for optimistic locking. It does not necessarily turn every "not found" scenario into `OptimisticLockException`, yet it is very useful for detecting that a row was updated/deleted while another transaction was working.

## 4. Deleting an Existing Entity with `remove()`

Most common path:

```java
Task task = em.find(Task.class, taskId);

if (task != null) {
    em.remove(task);
}
```

### 4.1. `find()` Returns Null When No Corresponding Row Exists

For a non-existent ID and with no managed state/caching altering context:

```java
Task task = em.find(Task.class, 999_999L);

if (task == null) {
    System.out.println("Task not found");
}
```

`EntityManager.find()` is the appropriate API when you want to **know whether an entity was found** and handle a `null` result.

An application should not do:

```java
Task task = em.find(Task.class, taskId);
em.remove(task); // Might pass null if not found.
```

Check for `null` first. If `taskId` comes from an HTTP request, also validate that the ID value is valid.

### 4.2. `remove()` Marks Deletion; SQL Executes on Sync

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

// At this moment task is in removed state in the context.
// SQL DELETE may execute at flush or commit.
```

An example delete SQL statement:

```sql
DELETE FROM tasks
WHERE id = ?
  AND version = ?;
```

With `@Version`, the provider typically includes the version predicate to detect conflicts. SQL syntax, statement order, and execution timing depend on the provider and flush mode.

**Do not treat `remove()` returning normally as proof that the transaction committed and the row is durably deleted.** A constraint or optimistic locking error may surface only at flush/commit; the transaction can also roll back.

### 4.3. Deleting an Entity Differs from Setting a Java Variable to Null

```java
Task task = em.find(Task.class, 101L);
task = null;
```

This code only reassigns the local variable reference. It **sends no row-deletion request** to JPA and is not equivalent to `em.remove()`.

Conversely:

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

System.out.println(task.getId()); // Java object may still hold its ID value.
```

The object does not vanish from the heap when requesting deletion. Yet you should not use a removed object as active business data, nor treat its old fields as current database values.

## 5. Safe Deletion Example in a Java SE Transaction

Assume a persistence unit configured with `RESOURCE_LOCAL` and an existing `EntityManagerFactory`.

```java
package com.example.tasks;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class TaskDeletionService {
    private final EntityManagerFactory factory;

    public TaskDeletionService(EntityManagerFactory factory) {
        this.factory = factory;
    }

    /**
     * @return true if Task was found to request deletion;
     *         false if not found.
     */
    public boolean deleteById(long taskId) {
        EntityManager em = factory.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Task task = em.find(Task.class, taskId);
                if (task == null) {
                    tx.commit();
                    return false;
                }

                em.remove(task);
                tx.commit(); // SQL/constraint/locking errors may occur here.
                return true;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

This code illustrates the foundational points:

1. **Create an EntityManager per unit of work**; do not share the same instance across multiple threads.
2. **Start a transaction** before a delete operation that must commit.
3. **Load the managed entity** and check for non-existence.
4. **Call remove** on the exact requested entity.
5. **Commit** to finish the transaction; handle errors occurring late at commit.
6. **Roll back while transaction is active**, then close the EntityManager.

The `true` result is returned only after `commit()` throws no error. If delete fails due to a constraint, the example does not falsely return `true`.

In Jakarta EE using JTA or Spring using `@Transactional`, transactions may be managed by the framework; do not copy `getTransaction().begin()/commit()` onto a container-managed `EntityManager`.

## 6. `remove()` on New, Removed, and Detached Entities

`EntityManager.remove()` does not have the same meaning across all states.

| State Before Operation | Behavior to Understand |
| --- | --- |
| **Managed** | Entity is marked removed; deletion is processed when synchronizing the transaction. |
| **Removed** | Repeated remove calls on an already-removed entity are typically ignored per lifecycle contract. |
| **New** | A new unpersisted entity has no row to delete; JPA specifies ignoring remove on the new entity itself, though cascade REMOVE may apply to matching associations. |
| **Detached** | Must not be removed as a managed entity; usually throws `IllegalArgumentException`. |

With a new entity:

```java
Task newTask = new Task("Unsaved");
em.remove(newTask);

// Not a row DELETE operation because this Task was never persisted.
```

This is no reason to call `remove()` arbitrarily on objects. Even when remove on a new entity does not delete its own row, cascade relations can cause other effects, so keep business boundaries clear.

With a detached entity:

```java
Task detached = /* entity loaded from another EntityManager */;

// Avoid:
em.remove(detached);
```

Replace with:

```java
Task managed = em.find(Task.class, detached.getId());

if (managed != null) {
    em.remove(managed);
}
```

This avoids relying on stale state of the detached instance and lets you inspect the row's current data before deciding to delete.

### 6.1. Should You `merge(detached)` and Then Remove?

A pattern sometimes written:

```java
Task managed = em.merge(detached);
em.remove(managed);
```

At the API level, `merge()` returns a managed instance for further operations. However, for a business action that **only needs to delete by ID**, merge may not be a good choice:

- The detached object may contain stale or untrusted data.
- `merge()` can copy the stale object's state into the managed instance.
- Cascade MERGE can pull in related entities.
- If the row has already disappeared, merge behavior may not match the assumption "only delete if still present".

Normally **find → check permissions, business preconditions → remove** is easier to control. Do not use `merge` merely as a step to "force an entity into managed" without considering side effects.

## 7. Entity Marked Removed Yet Row Not Physically Deleted Yet

A situation to distinguish clearly:

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

// flush/commit not called yet.
```

At this point, row `tasks.id = 101` **may still be present in the database** because the SQL `DELETE` is waiting for flush. However, the persistence context knows the entity is marked for deletion.

Timeline model:

```text
T0: find(Task#101)
    Java: MANAGED        DB: row 101 exists

T1: remove(task)
    Java: REMOVED        DB: row 101 may still exist

T2: flush()
    Java: REMOVED        DB in transaction: row 101 DELETED

T3: commit()
    Transaction succeeds: delete is durably committed

Or T3: rollback()
    DB returns to pre-transaction state,
    Java objects/context must not be assumed cleanly auto-reset.
```

### 7.1. Do Not Rely on Manual SELECTs to Deny Removed State

If you run a direct SQL query before flush, SQL may see the row that JPA marked deleted in memory. That does not mean `remove()` had no effect.

Conversely, if using a JPQL query with flush mode `AUTO`, the provider may flush before running the query, making the row already deleted within the transaction at query time. Thus, when a row is visible in the database depends on **flush, transactions, and query mechanism**, not merely the number of `remove` calls.

### 7.2. Do Not Use `find()` After `remove()` to Re-Decide Business Logic

A flow like:

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

Task again = em.find(Task.class, 101L);
```

should not be used as a test of whether SQL `DELETE` has run. The same persistence context holds information about a removed entity, and observed behavior is tied to lifecycle rules, caching, and the provider.

To confirm deletion succeeded, rely on the **transaction/commit outcome** and inspect state using a **new unit of work** if verification is truly needed. Do not insert extra `find()` calls inside the transaction just to "prove it was deleted".

## 8. When an Entity No Longer Exists: `find()` vs. `getReference()`

JPA has two easily confused APIs:

```java
Task task = em.find(Task.class, id);
```

and:

```java
Task taskRef = em.getReference(Task.class, id);
```

**`find()`** is used when you need to load or check an entity. With a non-existent ID, it can return `null`.

**`getReference()`** returns a reference to an entity by primary key without **necessarily loading full state immediately**. The provider may create a deferred proxy/representative or another representation. This creates a hazard: **getting a reference does not prove the row exists**.

### 8.1. Example of `getReference()` to a Non-Existent ID

```java
Task ref = em.getReference(Task.class, 999_999L);

// Do not infer this ID exists just because ref was returned.
String title = ref.getTitle(); // Can trigger loading and reveal missing row.
```

If the row does not exist, the provider may throw `EntityNotFoundException` when accessing state. Some providers are also allowed to verify and throw earlier, right when `getReference()` is called.

Proper usage depends on the goal:

- **Want to know if the row exists:** use `find()` and handle `null`.
- **Want to set an association by an already-validated ID in a controlled flow:** consider `getReference()` to avoid loading the whole entity, without skipping necessary constraints/validation.
- **Want to handle "not found" errors clearly:** `find()` is usually easier to read and control.

### 8.2. `getReference()` with a Closed EntityManager

If the reference is an uninitialized proxy, accessing it after the persistence context closes can hit a provider-specific lazy initialization error, such as Hibernate's `LazyInitializationException`.

That is a different issue from `EntityNotFoundException`:

- One error is because **there is no longer a context to load**.
- The other error is because **the referenced row does not exist** when the system tries to access it.

Do not lump both situations under the same "Invalid ID" message when the real cause is a transaction/persistence-context boundary.

## 9. JPQL Queries Returning No Results

Besides `find()`, JPA has conditional queries:

```java
List<Task> tasks = em.createQuery(
        "SELECT t FROM Task t WHERE t.title = :title",
        Task.class
    )
    .setParameter("title", "Does not exist")
    .getResultList();
```

When no matching rows exist, `getResultList()` returns an **empty list**, not `null`.

If using `getSingleResult()`:

```java
Task task = em.createQuery(
        "SELECT t FROM Task t WHERE t.title = :title",
        Task.class
    )
    .setParameter("title", "Does not exist")
    .getSingleResult();
```

a query with no results throws `NoResultException`, while multiple results can raise `NonUniqueResultException`. Neither exception **means the entity is removed**; they simply indicate the query result failed the "exactly one row" requirement.

In JPA versions supporting streams:

```java
Task task = em.createQuery(
        "SELECT t FROM Task t WHERE t.title = :title",
        Task.class
    )
    .setParameter("title", "Does not exist")
    .getResultStream()
    .findFirst()
    .orElse(null);
```

However, if business rules require a single unique record, still enforce a **unique constraint** in the database and do not use `findFirst()` to mask unexpected duplicates.

## 10. Another Transaction Deleted the Row: Managed Entity Can Be Stale

Suppose two transactions operate independently:

```text
Transaction A                       Transaction B
-------------                       -------------
find Task#101
Task#101 is MANAGED

                                    find Task#101
                                    remove(Task#101)
                                    commit succeeds

A still holds Task#101 object
A calls task.getTitle()
=> Can read in-memory value.

A tries to update/remove Task#101
=> Can hit an error at flush/commit,
   depending on @Version/provider/isolation.
```

**JPA does not automatically broadcast notifications to all other persistence contexts whenever a row is deleted.** The managed object in transaction A still has its Java fields, even though the database lost the row after B's commit.

This is a **stale persistence context**, not JPA recreating the row.

### 10.1. Reading Fields on an Old Object Is Not an Existence Check

```java
Task task = emA.find(Task.class, 101L);

// B deletes and commits Task#101.

System.out.println(task.getTitle());
```

If `title` was already loaded, the getter can return the stale value from memory. Do not conclude the database still has the row based on this getter.

### 10.2. Refresh When the Row Was Deleted

One way to ask the database to re-read the state of a managed entity is:

```java
emA.refresh(task);
```

If the row no longer exists and that deletion is **visible under transaction isolation**, `refresh` can throw `EntityNotFoundException` or an exception per JPA/provider contract.

Note:

- `refresh()` requires a managed entity; do not use it arbitrarily on detached/removed objects.
- Refresh can **overwrite unflushed edits** on the entity.
- Refresh is subject to **transaction isolation and locking**; it does not guarantee seeing all latest commits under every isolation level.
- A refresh exception can leave the transaction unsuitable to continue; handle rollback and end the unit of work.

Therefore, only use refresh when you **genuinely want to synchronize a managed object with the database**, not as a substitute for concurrency and transaction design.

### 10.3. `find()` in a Context Already Holding the Old Object

If the same persistence context already has managed `Task#101`, another `find(Task.class, 101L)` call can return the exact same old instance. It is not a "live database existence check" every time.

To get a fresh view after another transaction commits, design a **new transaction and persistence context** or use `refresh` intentionally, while still considering isolation and caching.

## 11. Optimistic Locking When Updating or Deleting a Disappeared Row

For entities with `@Version`, JPA normally uses version numbers to detect updates/deletes on data modified by another transaction.

Suppose a row exists:

```text
tasks.id = 101
tasks.version = 2
```

Transaction A loaded version 2. Transaction B deleted and committed row 101. A then updates or deletes its loaded `Task`.

The provider can send a command like:

```sql
UPDATE tasks
SET title = ?, version = 3
WHERE id = 101 AND version = 2;
```

or:

```sql
DELETE FROM tasks
WHERE id = 101 AND version = 2;
```

Because the row was already deleted, the affected row count is **0**. The provider can detect the mismatch and throw `OptimisticLockException` or a corresponding persistence/transaction exception.

### 11.1. Case Where Two Transactions Delete Concurrently

```text
A: Read Task#101 (version=2)
B: Read Task#101 (version=2)

A: remove(Task#101) -> commit -> succeeds
B: remove(Task#101) -> flush/commit -> may report conflict
```

Two requests both wanting to delete **does not necessarily mean the second request succeeds without error**. If B holds a stale-version managed entity and tries to delete it, optimistic locking can detect stale state.

Conversely, if request B begins **after A already committed** and calls `find(101)` in a new context, B can receive `null` without needing to emit a versioned delete statement.

Two cases to distinguish:

- **Not found before issuing delete** → handle missing resource per business contract.
- **Found, then lost or modified during deletion** → potential **concurrency conflict**, requiring transaction/locking handling.

### 11.2. What If There Is No `@Version`?

An entity without `@Version` can still be affected by concurrent deletion, foreign key constraints, and SQL affected row counts. Stale delete/update detection behavior can depend on the provider, database, and execution path.

Do not assume omitting `@Version` is always safe, or that JPA always throws the exact same exception for every concurrent deletion event. If the application needs to determine **who edited/deleted first**, design optimistic locking or an appropriate concurrency mechanism.

### 11.3. An ID Existing at `find` Does Not Guarantee Existence at `remove`

Even when:

```java
Task task = em.find(Task.class, id);
if (task != null) {
    em.remove(task);
}
```

another transaction can delete the row **between `find` and the actual `DELETE` time**. This is a *time-of-check to time-of-use* scenario. The null check only proves the row existed from the read snapshot's perspective, not that it stays present forever.

If stronger locking is needed across the check/delete, consider `LockModeType.PESSIMISTIC_WRITE` inside a transaction where supported by DB/provider, or use a conditional DELETE statement and inspect affected rows. These choices carry locking overhead and must follow isolation rules.

## 12. Decision Table for "No Longer Exists" Scenarios

| Situation | Sign | Approach |
| --- | --- | --- |
| ID never existed | `find()` returns `null` in appropriate context | Return "not found" or treat delete as idempotent no-op per API. |
| Entity marked removed in this transaction | Code already called `remove()` | Stop using object as active entity; wait for flush/commit or rollback. |
| Detached object from old request | Not managed; `remove(detached)` invalid | Load managed entity by ID in new transaction. |
| `getReference()` points to non-existent ID | `EntityNotFoundException` on fetch/access | Do not treat proxy as proof of existence; check with `find()` if needed. |
| Row deleted by another transaction after we read it | Stale managed entity | Handle concurrency; refresh/reload intentionally, do not treat stale state as truth. |
| Update/remove hits 0 affected rows | May raise optimistic/stale state error | Roll back, clarify conflict, and decide retry or inform caller. |
| JPQL query yields no results | Empty list or `NoResultException` | Handle query result; do not automatically call `remove()`. |
| Row deleted by bulk/native SQL in same transaction | Managed instance may still remain | Clear context or reload per design, minding unflushed changes. |
| Entity was "soft-deleted" | Row exists yet has `deletedAt` or `deleted=true` | Apply filter/access-denial policy, distinct from physical deletion. |

Common theme: **there is no single exception representing every kind of deleted entity**. Behavior depends on **the API called, the entity's state, and when the missing row is detected**.

## 13. Cascade REMOVE and Foreign Keys When Deleting a Parent Entity

Suppose a `Project` contains many `Task`s; each task has foreign key `project_id`.

```text
Project#10
    +-- Task#101
    +-- Task#102

projects.id = 10
tasks.project_id = 10
```

If the database has:

```sql
ALTER TABLE tasks
ADD CONSTRAINT fk_tasks_project
FOREIGN KEY (project_id) REFERENCES projects(id);
```

deleting `Project#10` while dependent `Task`s remain can be rejected by the foreign key constraint.

### 13.1. Mapping Without Cascade

Example:

```java
@Entity
public class Project {
    @Id
    private Long id;

    @OneToMany(mappedBy = "project")
    private List<Task> tasks = new ArrayList<>();
}
```

```java
@Entity
public class Task {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "project_id", nullable = false)
    private Project project;
}
```

**These two snippets are separate mapping illustrations**; when combining into a real application, use one unified `Task` definition rather than duplicating the `Task` entity class from the beginning.

In a mapping without cascade REMOVE, calling:

```java
em.remove(project);
```

does not automatically request `remove()` for every `Task`. If referencing rows remain with a `NOT NULL` FK and no database cascade, flush/commit can fail due to the foreign key constraint.

Resolution depends on business rules:

1. **Disallow deleting Project while Tasks exist**: return a clear business error.
2. **Move Tasks to another Project**: update owning side `Task.project` and keep foreign keys valid.
3. **Delete Tasks first**: if task lifecycles genuinely depend on the project.
4. **Choose soft delete for Project**: if preserving history is desired.

### 13.2. CascadeType.REMOVE

For a project that owns the entire lifecycle of its tasks, you can declare:

```java
@OneToMany(
    mappedBy = "project",
    cascade = CascadeType.REMOVE
)
private List<Task> tasks = new ArrayList<>();
```

On `remove(project)`, JPA propagates the remove operation to the `Task`s in the relationship per cascade rules. The provider sequences SQL appropriately for FKs and transactions.

If the application also creates a `Project` together with new `Task`s via `persist(project)`, you may also need `CascadeType.PERSIST`. **Cascade REMOVE does not implicitly include PERSIST**; `CascadeType.ALL` includes all cascade types, so evaluate its consequences before using it.

### 13.3. Do Not Cascade REMOVE to Shared Entities

For example, `Task` references an assignee `User`:

```java
@ManyToOne(fetch = FetchType.LAZY)
private User assignee;
```

When deleting a `Task`, normally **you must not delete the User as well**. Therefore, do not write:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private User assignee;
```

A `User` can be linked to many `Task`s and has an independent lifecycle. Cascade REMOVE could delete data by mistake or cause FK errors.

Choosing cascades is a decision about **entity lifecycle ownership**, not just a way to silence constraint errors.

## 14. How `orphanRemoval` Differs from Direct `remove()`

`orphanRemoval = true` on an appropriate relationship means **deleting a child entity when it is removed from the owning association**.

Example:

```java
@OneToMany(
    mappedBy = "project",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<Task> tasks = new ArrayList<>();
```

If the application removes `Task#101` from `project.tasks` and updates the owning side `task.project` according to mapping rules, the provider can delete `Task#101` at flush.

Distinguish:

| Operation | Mechanism |
| --- | --- |
| `em.remove(task)` | Directly requests deleting the managed Task entity. |
| `em.remove(project)` with cascade REMOVE | Deletes parent and propagates remove to related children. |
| `project.tasks.remove(task)` when `orphanRemoval=true` | Child entity removed from owning relationship is handled as an orphan per mapping. |
| `project.tasks.remove(task)` when `orphanRemoval=false` | Does not implicitly equal deleting Task; may only change the link, or have no SQL effect if only inverse side changed. |

If a `Task` is allowed to **move from Project A to Project B while keeping its ID**, do not default to `orphanRemoval`. A `Task` removed from the old owner may be marked for deletion; reassigning an orphan to a new owner is not guaranteed to be portable across JPA providers.

## 15. JPA Cascade vs. Database `ON DELETE CASCADE`

There are two "cascade delete" mechanisms at different layers:

**JPA cascade:**

```java
@OneToMany(
    mappedBy = "project",
    cascade = CascadeType.REMOVE
)
private List<Task> tasks;
```

**Database cascade:**

```sql
FOREIGN KEY (project_id)
    REFERENCES projects(id)
    ON DELETE CASCADE
```

Differences:

- `CascadeType.REMOVE` is **JPA propagating lifecycle operations** to related entities. It can involve `@PreRemove` callbacks, versions, and persistence context state per corresponding rules.
- `ON DELETE CASCADE` is the **database deleting dependent rows** when SQL deletes the parent row. It does not require JPA to invoke remove for each child entity.
- If the database deletes `Task` via `ON DELETE CASCADE` while the persistence context holds a managed `Task`, that object **can become stale**.
- `@PreRemove` on `Task` is not guaranteed to run just because the database auto-deleted the row via FK cascade.

Do not combine both mechanisms without understanding scope, cost, and consequences for caching/versioning. If an application uses provider-specific optimizations for database cascades, inspect provider documentation and actual SQL.

## 16. Deleting via JPQL Bulk DELETE: Fast Yet Bypasses Entity Lifecycle

JPA supports direct mass deletion:

```java
int affected = em.createQuery(
        "DELETE FROM Task t WHERE t.status = :status"
    )
    .setParameter("status", Task.Status.DONE)
    .executeUpdate();
```

Or deleting by exact ID:

```java
int affected = em.createQuery(
        "DELETE FROM Task t WHERE t.id = :id"
    )
    .setParameter("id", taskId)
    .executeUpdate();
```

`executeUpdate()` returns the number of entities affected per the bulk operation result. With a condition strictly on one entity's PK and a simple mapping/schema, `affected = 0` usually means no rows were deleted by that statement; `affected = 1` usually means one row was affected.

However, **bulk DELETE is not equivalent to calling `em.remove(task)` on each entity**:

1. Bypasses state synchronization for already-loaded managed instances.
2. Does not automatically cascade REMOVE across associations like normal entity operations.
3. Does not invoke `@PreRemove`/`@PostRemove` lifecycle callbacks for each entity the way entity removal does.
4. Does not automatically check each entity's version the way removing a managed `@Version` entity does.
5. Can hit database foreign key errors if dependent rows remain.
6. Can leave stale managed entities in the current persistence context.

### 16.1. Example of a Stale Persistence Context After Bulk Delete

```java
Task task = em.find(Task.class, 101L);

int affected = em.createQuery(
        "DELETE FROM Task t WHERE t.id = :id"
    )
    .setParameter("id", 101L)
    .executeUpdate();

// Database may have deleted row 101, yet the task object remains in context.
System.out.println(task.getTitle()); // May read stale value.
```

If you want to keep reading data after a bulk delete, you can use:

```java
em.clear();

// Task#101 is no longer kept as a managed instance in context.
Task reloaded = em.find(Task.class, 101L);
```

However, `clear()` **detaches all managed entities**, including those with unflushed changes. Therefore, before bulk delete/clear, explicitly plan:

- Which changes must be flushed first?
- Are any managed instances still held and used by other code?
- Is there a provider second-level cache to handle?
- Are there mandatory constraints/cascades/callbacks that must execute?

For a single entity, `find → remove` usually preserves lifecycle and business rules better than bulk delete. Bulk delete is appropriate when intentionally operating on many rows and accepting the limitations above.

### 16.2. Bulk Delete Does Not Replace Optimistic Locking

A statement:

```java
DELETE FROM Task t WHERE t.id = :id
```

does not check for a stale version of `Task`. To avoid deleting a row updated by someone else, you can add a version predicate:

```java
int affected = em.createQuery(
        "DELETE FROM Task t " +
        "WHERE t.id = :id AND t.version = :expectedVersion"
    )
    .setParameter("id", taskId)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (affected == 0) {
    // May not exist or version already changed.
    // Must distinguish per business contract if needed.
}
```

This is optimistic concurrency **hand-crafted into a bulk JPQL statement**; it does not restore full callbacks/cascades and state management of `remove()`. If you need to distinguish whether the row was already deleted versus just having a different version, an extra query or dedicated business result may be needed, while accepting that data can change between reads.

## 17. `@PreRemove`, `@PostRemove`, and Callbacks on Deletion

JPA supports lifecycle callbacks:

```java
@PreRemove
void beforeRemove() {
    // Example: logic executed before remove operation.
}

@PostRemove
void afterRemove() {
    // Example: callback after remove operation per JPA lifecycle.
}
```

These callbacks can be declared on the entity or in an entity listener, depending on configuration. They are useful when coordinating certain logic tied to the entity lifecycle.

However, be cautious:

- Callbacks are **not** a signal that the transaction committed successfully. The transaction can still roll back.
- Do not immediately send irreversible emails/notifications inside `@PreRemove` or `@PostRemove`.
- Bulk JPQL DELETE, native SQL DELETE, or database `ON DELETE CASCADE` **do not execute per-entity lifecycle callbacks like `remove()`**.
- Callbacks have restrictions on accessing `EntityManager`, querying, and modifying associations under JPA/runtime rules; do not cram complex business logic into callbacks.

If you need to publish a "Task deleted" event to another system **after commit**, use transaction synchronization or the **transactional outbox pattern**. An event emitted before commit can broadcast false information if the delete transaction ultimately fails.

## 18. Soft Delete: Entity "Deleted" Yet Row Still Exists

Not every system deletes physically. For transaction history, records, or recoverable data, business rules may use **soft delete**:

```sql
ALTER TABLE tasks
ADD COLUMN deleted_at TIMESTAMP NULL;
```

When a user deletes a `Task`, instead of `DELETE`:

```sql
UPDATE tasks
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = ?;
```

The row still exists, yet the application treats it as no longer active.

### 18.1. Basic Soft Delete Mapping

```java
@Column(name = "deleted_at")
private java.time.LocalDateTime deletedAt;

public void markDeleted(java.time.LocalDateTime time) {
    this.deletedAt = time;
}
```

Example on an entity with a `deletedAt` field:

```java
Task task = em.find(Task.class, id);
if (task != null && task.getDeletedAt() == null) {
    task.markDeleted(java.time.LocalDateTime.now());
}
```

This is a **design variant** of the `Task` entity; to use the code, add the illustrated field/getter/method to the actual class. Do not simultaneously call `em.remove(task)` if business logic only wants soft delete.

### 18.2. Soft Delete Differs from Entity State REMOVED

After a standard soft-delete update:

- The entity stays **managed**, not `removed`.
- The database row still exists.
- `EntityManager.find(Task.class, id)` can still return that entity if there is no appropriate soft-delete filter mechanism.
- Unique constraints, foreign keys, and history still apply to the row.
- Restoring may be as simple as setting `deletedAt = null`, if the domain permits.

Therefore, **a soft-deleted entity is a business state**, distinct from the **JPA removed state**. Do not confuse `deletedAt != null` with an entity removed via `EntityManager.remove()`.

### 18.3. Consistent Query Policy Required

If using soft delete, application queries typically need the condition:

```java
List<Task> activeTasks = em.createQuery(
        "SELECT t FROM Task t " +
        "WHERE t.deletedAt IS NULL",
        Task.class
    )
    .getResultList();
```

Not just list queries—APIs like `find`, relation fetching, counts, unique business rules, and restore workflows all need a consistent handling policy.

Some providers offer built-in filtering/soft-delete features, yet **do not assume standard JPA automatically hides every row with `deletedAt`**. When needed, design repositories/queries or use provider features with a clear understanding of their scope.

## 19. Deleting an Entity Already Referenced by Other Entities

Suppose a `Task` is referenced by `WorkLog`:

```sql
CREATE TABLE work_logs (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES tasks(id),
    logged_minutes INTEGER NOT NULL
);
```

When deleting `Task#101`, the database may reject it because referencing work logs remain. This is a **data integrity constraint**, not a "Task does not exist" error.

Business options:

- **Forbid deleting Tasks with work logs**; explain why and how to proceed.
- **Archive/soft delete Task** to preserve reports and audits.
- **Delete work logs alongside Task** if the domain genuinely treats work logs as existing strictly within Task's lifecycle and expendable.
- **Change the reference model**, such as keeping a snapshot of Task info in history if appropriate.

Do not react to FK errors by automatically enabling `CascadeType.ALL` on every association. Cascade REMOVE can destroy valuable historical data or delete entities referenced from elsewhere.

### 19.1. Errors May Only Surface at Flush or Commit

```java
Task task = em.find(Task.class, 101L);
em.remove(task);

// No error immediately at remove() does not prove DELETE will succeed.
em.flush(); // Can raise an FK error.
```

If constraints are checked at commit or the provider defers SQL, the error can arise at `tx.commit()`. Therefore, the service must handle the whole transaction rather than catching exceptions only around the `remove()` call.

### 19.2. After a Database/Transaction Error, Do Not Continue as If Nothing Happened

With serious persistence errors such as constraint violations or optimistic locking, the transaction may already be marked rollback-only. Do not catch the error and continue making other modifications hoping to commit normally.

The safe approach is usually rolling back when needed, ending the persistence context/unit of work, and initiating a new transaction if business rules allow a recovery path.

## 20. Spring Data JPA: `deleteById`, `getReference`, and Transactions

In Spring Boot applications using Spring Data JPA, repositories provide convenient APIs such as:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface TaskRepository
        extends JpaRepository<Task, Long> {
}
```

Common methods:

- `findById(id)`: returns `Optional<Task>`.
- `delete(entity)`: requests entity deletion via the corresponding repository/JPA mechanism.
- `deleteById(id)`: requests deletion by ID, with execution details and missing-ID handling depending on the Spring Data JPA version.
- `getReferenceById(id)`: returns a reference by ID **without guaranteeing an immediate existence check**.

### 20.1. Prefer an Explicit Contract When Distinguishing Not Found

Service example:

```java
package com.example.tasks;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TaskService {
    private final TaskRepository tasks;

    public TaskService(TaskRepository tasks) {
        this.tasks = tasks;
    }

    @Transactional
    public boolean deleteIfExists(Long id) {
        return tasks.findById(id)
            .map(task -> {
                tasks.delete(task);
                return true;
            })
            .orElse(false);
    }
}
```

The example shows a business choice: **not found → return `false`**. If found, the repository requests deletion. The transaction is managed by Spring and commit happens when the method finishes normally through the transaction interceptor; exceptions at commit may be thrown to the caller.

Do not assume a `true` result decided before commit proves the resource is definitely deleted: a conflict/constraint error can still occur at commit time. Transaction propagation and exception handling must be handled properly at the service/caller boundary.

### 20.2. Why Not Guess `deleteById()` Behavior Across All Versions?

Spring Data JPA versions can differ in implementation and how deleting a non-existent ID is handled. Rather than relying on a specific exception behavior without verifying your project's library version, define a **version-independent business contract**:

- If it does not exist, return `false` or throw an application exception `TaskNotFoundException`.
- If it exists, call delete inside the transaction.
- If a concurrency conflict occurs, handle it specifically.
- If dependent data constraints block it, return an appropriate business error.

Use `findById`/`EntityManager.find` when an explicit "not found" message is needed, rather than expecting a convenience delete method to express every nuance.

### 20.3. `getReferenceById` Does Not Confirm Existence

Spring Data JPA's `getReferenceById(id)` has reference semantics similar to `EntityManager.getReference()`. It may not query immediately and can fail when the proxy is accessed. Therefore, do not use it to verify existence before returning HTTP 200 or 204.

## 21. Designing HTTP APIs When a Resource Has Been Deleted

For a REST API:

```text
DELETE /api/tasks/101
```

The application must separate the **HTTP contract** from **how JPA stores data**.

### 21.1. Response Options

| Situation | Possible Response | Reason |
| --- | --- | --- |
| Task exists and deletes successfully | `204 No Content` | Deleted successfully, no response body needed. |
| Task does not exist; API explicitly reports missing resource | `404 Not Found` | Caller is informed the ID has no resource per API context. |
| Task does not exist; API treats DELETE as idempotent no-op | `204 No Content` | Goal "resource absent" is already satisfied. |
| Known to be permanently removed, with tombstone policy | `410 Gone` | Only use when the API truly tracks deleted state and wants to express it. |
| Data edited/deleted concurrently with stale version | Possibly `409 Conflict`, or precondition response like `412 Precondition Failed` with `If-Match` | Handles conflict per API contract and ETag/version. |
| Task still referenced by work logs, deletion disallowed | Usually `409 Conflict` | Deletion conflicts with current business constraints. |

**Idempotency of HTTP DELETE does not mean every call must return the exact same status code.** It means repeating the same request does not cause additional state changes beyond the deletion goal. An API may choose `204` on the first call and `404` on subsequent calls, depending on its contract.

Do not return `410 Gone` solely because `find()` returned `null`: from that result, the application **cannot tell** whether the ID never existed or once existed and was deleted. Distinguishing them requires tombstones, audit logs, or dedicated history tracking.

### 21.2. DTOs/Commands Instead of Accepting a Whole Detached Entity

An endpoint should accept only the ID, plus expected version if the concurrency contract requires it:

```text
DELETE /api/tasks/101
If-Match: "version-2"
```

The service loads and checks the managed entity, delete permissions, version, and constraints before calling remove. Avoid receiving a complete `Task` JSON object from the client and blindly calling `merge()`/`remove()`, as it may carry stale data and associations.

### 21.3. Security Is Also Part of "Not Found"

When resources belong to a specific tenant or user, **existing in the database** is not enough to return them to a caller. For instance, `Task#101` may exist yet belong to a different tenant. Queries should include appropriate access/tenant predicates, and APIs may intentionally return `404` to avoid leaking resource existence, depending on security policy.

Do not rely on bare `find(Task.class, id)` while skipping authorization.

## 22. Checking Existence: `exists`, `count`, and Race Conditions

A commonly seen pattern:

```java
if (taskRepository.existsById(id)) {
    taskRepository.deleteById(id);
}
```

This pattern has at least two issues:

1. **Two database round trips** when often a single appropriate query/delete suffices.
2. **Race condition:** after `existsById`, another transaction can delete the `Task` before `deleteById`.

`existsById` reports the state at read time; it does not lock the row until deletion time.

If the application does not need fine-grained state distinctions, a bulk DELETE returning affected rows can be an efficient choice, while accepting its limitations around callbacks/cascades/versions. If you need entity lifecycle, versioning, authorization, and business rules, `find → remove` inside an appropriate transaction is easier to control.

### 22.1. Locking Options When Protecting a Delete Decision

If deleting a `Task` must hold against a competing condition, consider:

```java
Task task = em.find(
    Task.class,
    id,
    jakarta.persistence.LockModeType.PESSIMISTIC_WRITE
);
```

This example finds with a pessimistic write lock inside a transaction when supported. It can help prevent concurrent updates on the target row, yet does not replace locks/constraints for multi-row invariants and can increase deadlocks/lock waits.

Do not apply pessimistic locking just for a routine simple deletion without a matching consistency requirement.

## 23. Stale Data in Caches and the Persistence Context

JPA has two concepts often loosely called "cache":

- **Persistence Context / first-level cache:** scoped to one `EntityManager`; stores managed entities and tracks changes.
- **Second-level cache** (if enabled by the provider): can share entity data across multiple persistence contexts and is managed by the provider per caching rules.

When an entity is deleted via `EntityManager.remove()` in a transaction, the provider can update/evict corresponding cache entries according to its rules.

However, when deleting via:

- Native SQL run outside JPA.
- A direct database job.
- Database `ON DELETE CASCADE`.
- Bulk JPQL/SQL with state synchronization limitations.

then **previously loaded managed entities can still be stale**. Depending on provider/cache configuration, the second-level cache may also need appropriate eviction/synchronization.

### 23.1. `clear`, `refresh`, and `close` Have Different Meanings

| Method | Meaning When Data Is Deleted in Database |
| --- | --- |
| `em.refresh(entity)` | Attempts to reload state for a managed entity; can fail if row is gone. |
| `em.clear()` | Detaches all managed entities; a subsequent `find()` can reload according to current context. |
| `em.detach(entity)` | Detaches one managed entity; old object remains in Java. |
| `em.close()` | Closes an application-managed EntityManager, ending the corresponding context scope. |
| `emFactory.getCache().evict(Task.class, id)` | Requests handling the entry in JPA's second-level cache if supported; **does not replace `clear`** on the current persistence context. |

**Clear/close are not database delete commands.** Refresh does not delete rows either. Each method handles a different state/lifecycle concern.

### 23.2. A New EntityManager Does Not Replace Transaction Design

Closing an old `EntityManager` and opening a new one avoids stale first-level cache, yet you still must consider:

- Transactions and isolation levels.
- Second-level cache and provider behavior.
- Uncommitted data from other transactions.
- Tenant, filtering, and soft-delete rules.

Do not use "constantly open a new context" as a substitute for clear transaction design.

## 24. What Happens If Rollback Occurs After Remove?

Example:

```java
tx.begin();

Task task = em.find(Task.class, 101L);
em.remove(task);
em.flush();

// For a business reason, transaction must be canceled:
tx.rollback();
```

If the database transaction rolls back successfully, the DELETE operation executed in the transaction **is not committed**. The row can still exist in the database after rollback, subject to other transactions and actual conditions.

However, do not assume the `task` object in memory completely reverts back into a clean managed state as it was before `remove`. After rollback, the persistence context and instances may no longer accurately reflect database state. With an application-managed `EntityManager`, the safe pattern is usually **ending the failed context and reloading in a new transaction**.

A similar case is `tx.commit()` failing due to a constraint. After the transaction rolls back, do not keep sending more operations on the failed `EntityManager` as if nothing happened.

### 24.1. Do Not Mix Rollback with Business Resource Recovery

Rolling back an uncommitted delete transaction differs from **restoring an entity deleted and committed previously**.

If a task was deleted and the transaction committed successfully, and later the user clicks "Undo", rolling back a new transaction **will not bring the old row back**. The system needs one of these solutions:

- Soft delete and restore.
- Storing a copy/tombstone with enough data to reconstruct the entity.
- Event sourcing or audit/history supporting restoration.
- A new creation operation with explicit ID/relationship rules.

Do not restore an entity by arbitrarily reusing a committed removed instance, because JPA identity, foreign keys, and generators may not allow treating it as the exact old row.

## 25. Error Mechanisms and Appropriate Responses

Exceptions commonly associated with deleted/non-existent scenarios:

| Exception / Situation | Common Source | Meaning to Check |
| --- | --- | --- |
| `EntityNotFoundException` | Accessing reference to entity whose row no longer exists; refresh finds no row. | Referenced row does not exist in the read state. |
| `IllegalArgumentException` | `remove()` on detached entity; invalid arguments to JPA API. | API usage or lifecycle error. |
| `OptimisticLockException` | Update/delete with stale version, concurrent conflict. | Entity state changed or row disappeared since read. |
| `TransactionRequiredException` | Write/lock operation needing a transaction without one. | Incorrect transaction boundary. |
| `PersistenceException` or provider exceptions | FK constraint, DB error, schema mismatch, execution issue. | Inspect root cause, roll back, and classify error. |
| `NoResultException` | JPQL `getSingleResult()` finds no row. | No matching result, distinct from removed entity. |
| `NonUniqueResultException` | JPQL `getSingleResult()` finds multiple rows. | Query predicate did not identify a unique result. |

Do not use a blanket catch-all:

```java
catch (Exception ex) {
    return false; // "Task not found"
}
```

because FK errors, connection errors, or optimistic conflicts do not mean the task does not exist. It can also interfere with proper transaction rollback or hide operational failures.

A better handling approach:

- **Not found:** `find() == null` or `Optional.empty()` becomes a clear business state.
- **Not permitted to delete:** return authorization/validation error.
- **Dependent data exists:** return business conflict error, or design cascade/soft-delete if domain permits.
- **Concurrent conflict:** classify optimistic/locking conflict and define retry/reload policy.
- **Database/transaction failure:** roll back and report an appropriate system error; never claim deletion succeeded.

## 26. Common Mistakes

### Mistake 1 — Thinking `remove()` Deletes Immediately

`em.remove(task)` marks removed; DELETE may only run at flush/commit. A delete error can appear late.

### Mistake 2 — Thinking the Java Object Vanishes After `remove()`

The Java variable still holds the object; getters can still return old fields. That object does not represent an active entity once removed.

### Mistake 3 — Calling `remove()` Directly on a Detached Entity

JPA requires a managed entity. Reload with `find()` and use the current managed object.

### Mistake 4 — Calling `getReference()` to Check Existence

A reference may not query immediately. No exception when obtaining a proxy **does not prove the row exists**.

### Mistake 5 — Calling `find()` Again in the Same Context Thinking It Refreshes the Database

The persistence context can return the old managed instance. Distinguish the identity map from re-reading DB data.

### Mistake 6 — Catching Every Exception as "Not Found"

`OptimisticLockException`, FK violations, and network errors are not `find() == null`. Classify and roll back accurately.

### Mistake 7 — Deleting Parent Thinking JPA Auto-Deletes All Children

`@OneToMany` does not cascade REMOVE by default. FK constraints can cause parent deletion to fail.

### Mistake 8 — Enabling `CascadeType.ALL` to Avoid FK Errors

`ALL` contains `REMOVE` and can delete shared entities unintentionally. Only cascade strictly within ownership lifecycles.

### Mistake 9 — Confusing `orphanRemoval` with Cascade REMOVE

Orphan removal handles children removed from an association; cascade REMOVE propagates when the source entity itself is removed. The two mechanisms overlap in effect yet have different triggers.

### Mistake 10 — Bulk DELETE While Continuing to Use Loaded Managed Entities

Bulk DML bypasses persistence context synchronization. Old objects can carry deleted data; clear/reload per design.

### Mistake 11 — Treating Soft Delete as JPA Removed

Soft delete updates a business field on an existing row. JPA removed is a lifecycle state requesting physical entity deletion.

### Mistake 12 — Thinking `@Version` Guarantees No Races Exist at All

`@Version` supports optimistic locking per entity; multi-row/multi-aggregate invariants still require separate transaction/concurrency control.

### Mistake 13 — Emitting "Deleted" Events Right Inside `@PreRemove`

Callbacks can run before commit. If the transaction rolls back, the emitted event becomes false.

### Mistake 14 — Ignoring State After Rollback

After a failed/rolled-back transaction, do not keep treating removed objects as clean managed state. End the context or reload intentionally.

### Mistake 15 — Returning 410 Simply Because ID Does Not Exist

`find() == null` does not tell whether a record never existed or was deleted. Returning `410 Gone` requires history/tombstone tracking and a matching API policy.

## 27. Scenario Exercises

### Exercise 1 — Deleting a Non-Existent ID

```java
Task task = em.find(Task.class, 999_999L);
if (task != null) {
    em.remove(task);
}
```

**Question:** When the ID does not exist, must an error automatically occur from `find()`?

**Explanation:** `find()` can return `null`. The application should decide its business contract: non-existent is a no-op or returns not found. Do not call `remove(null)`.

### Exercise 2 — Repeating Deletion of the Same ID Across Two Requests

The first request deletes `Task#101` and commits. The second request starts later, opens a new persistence context, and calls `find(101)`.

**Explanation:** The second call can receive `null`. The API can return `204` (idempotent no-op) or `404` depending on contract; no need to construct a dummy entity to delete.

### Exercise 3 — Two Transactions Holding `Task#101`

A and B both read version 2. A deletes successfully and commits; B later tries to edit the title.

**Explanation:** With `@Version`, B can encounter an optimistic locking conflict because the row no longer exists. Roll back, reload, or report conflict; do not simply treat the update as succeeding.

### Exercise 4 — `getReference()` to Non-Existent `Task#500`

```java
Task reference = em.getReference(Task.class, 500L);
System.out.println(reference.getTitle());
```

**Explanation:** The provider can throw `EntityNotFoundException` when obtaining the reference or when accessing fields needing data loading. Getting a reference is not an existence check.

### Exercise 5 — Bulk DELETE of a Managed Task

```java
Task task = em.find(Task.class, 101L);

em.createQuery("DELETE FROM Task t WHERE t.id = 101")
  .executeUpdate();

System.out.println(task.getTitle());
```

**Explanation:** The object can still hold the old title even though the database row was deleted. Bulk JPQL does not synchronize managed state. Plan clear/reload or avoid mixing bulk delete with actively used managed entities.

### Exercise 6 — Deleting a Project with Referencing Tasks

`Project#10` has two `Task`s with a non-null FK, yet the mapping does not cascade remove and the database has no `ON DELETE CASCADE`.

**Explanation:** `remove(project)` can lead to an FK error at flush/commit. Choose a policy: block deletion, reassign tasks, delete children first, or soft delete; do not default to `cascade ALL`.

### Exercise 7 — Soft-Deleting a Task

`Task#101` has `deletedAt = 2027-01-05T09:00:00` yet the row still exists.

**Explanation:** `find(101)` under normal JPA mapping can still find the `Task`. Only query/soft-delete policies decide to hide the data from APIs. This is not the JPA removed state.

### Exercise 8 — Remove Then Rollback

A service calls remove and flush, then an error occurs causing rollback.

**Explanation:** Uncommitted DELETE can be undone in the database. Yet do not keep using the object/context as if Java state automatically reverted to clean managed. Create a new unit of work and re-read if needed.

## 28. Self-Check Questions

**1. Does `remove()` returning normally guarantee the row was durably deleted?**

No. SQL may be waiting for flush; commit can still fail or the transaction can roll back.

**2. Does a removed entity still exist as a Java object?**

It can still exist on the heap and be referenced. Yet it is in the removed state under JPA and does not represent an active entity.

**3. How should deleting a detached entity start?**

Within an appropriate transaction/context, find the managed entity by ID and only call `remove()` if it actually exists and deletion is permitted.

**4. How do `find()` and `getReference()` differ when an ID does not exist?**

`find()` can return `null`. `getReference()` can return a proxy/reference and only report the missing row on access; some providers report early.

**5. Why does a managed object still have a title after another transaction deleted the row?**

Because the persistence context holds Java state; it does not continuously synchronize with all other transactions.

**6. How does `@Version` help detect concurrent deletion scenarios?**

The provider can check the version during update/delete; if the row is missing or version mismatches, an optimistic locking conflict can arise.

**7. Does a bulk JPQL DELETE invoke `@PreRemove` for each entity?**

Not like normal entity `remove()` operations. Bulk DML bypasses per-entity JPA lifecycle callbacks/cascades.

**8. Does deleting a Project with an FK from Task automatically delete all Tasks?**

No, unless there is cascade/DB cascade or explicit child handling. The FK can reject deleting `Project`.

**9. Is soft delete equivalent to calling `EntityManager.remove()`?**

No. Soft delete updates a business state, whereas `remove` transitions JPA state to request physical deletion.

**10. After a rollback caused by a delete failure, should you keep the EntityManager and removed object to continue operating?**

Do not treat that state as reliable. Usually end the context/transaction and reload in a new unit of work.

**11. Must HTTP DELETE return 404 when repeated?**

No. An API can choose 404 or 204 per contract, as long as behavior is safe and consistent. Idempotency does not require the exact same status code on every call.

**12. Why shouldn't you check existence with `existsById` and assume deletion will succeed?**

Because the row can be deleted by another transaction between the two operations. Handle conflicts and errors at flush/commit.

## 29. Core Takeaways

**An entity marked `removed` in JPA has not necessarily been DELETED immediately in the database; a row DELETED in the database does not make old Java objects automatically vanish either.** Those are two layers of state to distinguish: **entity lifecycle in the persistence context** and **row existence under transaction/isolation rules**.

When deleting an entity, a controllable flow is **loading the managed entity with `find()`, checking existence/permissions/constraints, calling `remove()` inside a transaction, and handling outcomes at flush/commit**. Do not call remove directly on detached entities; do not treat `getReference()` as an existence check. When a row is deleted by another transaction, handle stale state, optimistic locking, and contextual reloads. When using bulk SQL/JPQL, recognize that the persistence context and JPA callbacks/cascades are not automatically synchronized.

Finally, deciding between **hard delete, soft delete, blocking deletion due to dependent data, cascading, or returning not found** is a domain and API decision, not merely an annotation choice. Understanding entity lifecycles, transactions, and database constraints properly lets you safely handle both deleted entities and IDs whose corresponding data no longer exists.
