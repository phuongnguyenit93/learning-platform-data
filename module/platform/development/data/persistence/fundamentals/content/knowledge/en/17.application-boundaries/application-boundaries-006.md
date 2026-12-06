# Managed vs. Detached Objects in Persistence Contexts

> **Chapter:** Application Boundaries  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — from data modeling, schemas, indexes, and transactions to designing Java persistence boundaries, concurrency control, connection error handling, schema evolution, security, and performance.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the **persistence context**, the JPA entity lifecycle, and the difference between **managed** and **detached** entities.
2. Predict when mutations on Java objects are tracked and synchronized to the database via **dirty checking**, `flush`, and `commit`.
3. Use `EntityManager.find`, `persist`, `detach`, `clear`, and `merge` with accurate semantics; understand why `merge` returns a different managed object from the argument passed in.
4. Design transaction and DTO boundaries for services/APIs, handling **lazy loading**, N+1 queries, and data no longer managed.
5. Protect concurrent updates with `@Version`, avoiding stale overwrites, mass assignment, and side effects when receiving entities from clients.

## 1. A Java Object Is Not Necessarily Tracked by the Database

In a Java application, the same `CustomerAccount` class might represent a row in the `customer_account` table. However, there is an important distinction between:

- **Plain Java object:** exists solely in process memory. Calling a setter does not automatically generate SQL.
- **Managed entity:** an object linked to a JPA **persistence context**; the provider tracks its state so changes can be synchronized on flush.
- **Detached entity:** an entity that was once managed but no longer belongs to that persistence context; changes after detachment are not automatically synchronized to the DB.

Example:

```java
// Inside a transaction with an active EntityManager:
CustomerAccount managed =
        entityManager.find(CustomerAccount.class, 101L);

managed.rename("New Name"); // JPA can detect this change on flush.

entityManager.detach(managed);
managed.rename("Name After Detach");
// Changes after detach are no longer tracked by this context.
```

This matters greatly at application boundaries. If an entity is returned from a service to a controller, placed in a cache, sent to another worker, or held across requests, the object may already be **detached**. Calling `setName` still executes like normal Java, yet automatic persistence is no longer guaranteed.

Conversely, when an entity **is managed**, an unintended edit to a field can be flushed as SQL even when code never calls `repository.save(...)`. Understanding entity state therefore also prevents accidental updates.

## 2. What Is a Persistence Context?

A **persistence context** is the JPA context that manages a set of entities and their identities within a defined lifetime. You can picture it as an **identity map** (for a given entity type and DB primary key, the context typically manages one instance) paired with state-change tracking.

Example within one persistence context:

```java
CustomerAccount a =
        entityManager.find(CustomerAccount.class, 101L);
CustomerAccount b =
        entityManager.find(CustomerAccount.class, 101L);

System.out.println(a == b); // Usually true within the same context.
```

The second `find` does not necessarily issue SQL again if the entity is already in the persistence context. This is the **first-level cache**, not a shared cache across requests or instances.

**Distinguish three concepts:**

| Concept | Responsibility | Do Not Confuse With |
| --- | --- | --- |
| Java object/entity | Holds modeled domain state and behavior | A record that auto-syncs everywhere in the app. |
| Persistence context | Manages entity identity and state; schedules change sync | A permanent DB transaction or held DB connection. |
| Database transaction | Defines commit/rollback unit and isolation level for DB ops | The in-memory lifetime of arbitrary Java objects. |

In the **transaction-scoped persistence context** common with Spring/JPA, the context is typically bound to the active transaction. After the transaction ends, returned entities are usually no longer managed by that context. However, JPA also supports **extended persistence contexts**, and Spring can enable **Open EntityManager in View (OSIV)** to keep the context alive across web rendering. Therefore, never claim "once a `@Transactional` method ends, every entity is guaranteed detached" without checking actual configuration.

OSIV can let a lazy relation still load during HTTP response rendering, but it also easily hides DB queries outside services, N+1 problems, and unclear data boundaries. Designs should assemble response data **inside the service transaction** and return DTOs instead of relying on OSIV.

## 3. Entity States in JPA

A JPA entity passes through these primary states:

| State | Tracked by Persistence Context? | Characteristics | Common Entry Points |
| --- | --- | --- | --- |
| **New / transient** | No | Newly created object, not managed by a persistence context. | `new CustomerAccount(...)` |
| **Managed / persistent** | Yes | JPA can detect mutations and synchronize data. | `find`, `persist`, result of `merge` |
| **Detached** | No | Has entity identity from earlier management, but no longer tracked by current context. | `detach`, `clear`, closed context |
| **Removed** | Tracked in context until deletion executes per lifecycle rules | Marked for deletion; SQL `DELETE` usually runs on flush. | `remove` on a managed entity |

Simple diagram:

```mermaid
flowchart LR
    N["New / transient"] -->|"persist"| M["Managed"]
    M -->|"detach, clear, close context"| D["Detached"]
    M -->|"remove"| R["Removed"]
    D -->|"merge: copy state"| M2["Managed instance"]
    N -->|"merge: create managed copy"| M2
```

Two points to remember:

1. `merge(detached)` **does not reattach the detached object itself**; it returns a managed object with the relevant state copied into it. The argument object usually stays detached.
2. An object freshly deserialized from JSON with `id = 101` is **not necessarily a detached entity** in the JPA lifecycle sense. It may simply be a new object created by a mapper. Having an `id` alone does not make an object managed.

JPA lifecycle state is also not the same as transaction SQL state. An entity may be managed and have a setter invoked, yet before flush or commit, the DB may not yet see an `UPDATE`.

## 4. Managed Entities and Dirty Checking

Within a transaction, the JPA provider tracks changes on managed entities. At **flush**, the provider determines which write operations to sync to the DB: `INSERT` for newly persisted entities, `UPDATE` for changed entities, `DELETE` for removed entities. This change-detection mechanism is called **dirty checking**.

```java
@Transactional
public void renameCustomer(long customerId, String newName) {
    CustomerAccount account =
            entityManager.find(CustomerAccount.class, customerId);
    if (account == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    account.rename(newName);
    // Calling repository.save(account) is not required here.
    // Before/at commit, JPA flushes the necessary changes.
}
```

This snippet assumes `entityManager` is managed within the same transaction, `rename` genuinely alters entity state, and no configuration blocks writes. Mutating an object **does not mean SQL is sent at the setter line**. Exact SQL emission timing and columns included in `UPDATE` depend on the JPA provider, flush mode, and configuration.

### 4.1. `flush` Differs from `commit`

| Action | What It Does | What Is Not Guaranteed |
| --- | --- | --- |
| Mutate field on managed entity | Modifies tracked object. | SQL may not have been emitted yet. |
| `entityManager.flush()` | Requests syncing pending changes to the DB inside the transaction. | **Not committed yet**; the transaction can still roll back later. |
| `COMMIT` | Completes the transaction successfully in the DB; usually preceded by needed flushes. | Does not confirm external effects like email or HTTP. |
| `ROLLBACK` | Undoes uncommitted DB changes of the transaction. | Does not automatically revert Java object fields back to prior values. |

When `flush` signals a unique/FK violation or optimistic lock error, the transaction may need to roll back; never catch the exception and continue using the context as if nothing happened. In Spring, flush errors can happen **when the method exits and the transaction manager commits**, outside any `try/catch` inside the method body.

### 4.2. When Are Changes Not Saved?

```java
CustomerAccount account = entityManager.find(CustomerAccount.class, 101L);
entityManager.detach(account);

account.rename("Unmanaged Name");

// No automatic SQL UPDATE from this context just because account changed its name.
```

After `detach`, the provider stops tracking subsequent changes to that object. Likewise, when a transaction-scoped persistence context ends and the object becomes detached, mutations made by a controller outside the context normally do not write to the DB.

**Safety note:** if an entity was mutated while managed and not yet flushed, calling `detach`/`clear` can discard those unsynced changes from the context. If changes must be saved before detaching, `flush` inside an appropriate transaction; if edits must be discarded, roll back or use an explicit cancellation workflow.

## 5. How Entities Become Detached

Common situations:

| Situation | Consequence |
| --- | --- |
| `entityManager.detach(entity)` | That entity is no longer managed by the context, following cascade detach rules if configured. |
| `entityManager.clear()` | All managed entities in the context become detached; unflushed changes may not be synced. |
| Closing `EntityManager`/context | Entities managed by that context become detached. |
| Returning entity from service after transaction-scoped context ends | Returned entity is usually detached; depends on context/OSIV configuration. |
| Serializing entity to JSON, passing via queue, storing in session | Deserialized/received object has no link to original context; never treat as managed. |
| Passing object to another thread | Never pass `EntityManager` or managed entities across threads assuming safe shared context usage. |

Do not confuse `detach` with `remove`: **detach stops tracking the object**, whereas **remove requests deleting the DB row**. Similarly, `clear` is not `rollback`: it alters context state without substituting for ending the transaction properly.

A detached entity still holds its already-loaded fields and can be used for display or pure Java computation. However, its data may already be **stale** relative to the DB, especially if another request recently updated that row.

## 6. Designing a Clean Service Boundary with Spring JPA

Suppose the application has this table:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

`version` supports optimistic locking; column names and DDL are illustrative and must match your real migrations and provider.

### 6.1. Entity with Domain Behavior

In `CustomerAccount.java`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customer_account")
public class CustomerAccount {
    @Id
    private Long id;

    @Version
    private Long version;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Column(name = "active", nullable = false)
    private boolean active;

    protected CustomerAccount() {
        // JPA requires a no-arg constructor, at least protected.
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isActive() {
        return active;
    }

    public void rename(String candidate) {
        if (!active) {
            throw new IllegalStateException("Inactive account");
        }
        if (candidate == null || candidate.isBlank()
                || candidate.length() > 200) {
            throw new IllegalArgumentException("Invalid display name");
        }
        this.displayName = candidate.strip();
    }
}
```

The entity provides `rename` to preserve minimal invariants instead of exposing setters for every column. JPA still requires appropriate field access/getters, and **authorization checks** belong in the service/use case. Never treat hiding setters as a complete security control.

### 6.2. Service Managing Transactions and Returning DTOs

In `CustomerService.java`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record CustomerView(
        long id, String displayName, boolean active) {}

@Service
public class CustomerService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public CustomerView getCustomer(long id) {
        CustomerAccount account =
                em.find(CustomerAccount.class, id);
        if (account == null) {
            throw new IllegalArgumentException("Customer not found");
        }
        return toView(account);
    }

    @Transactional
    public CustomerView rename(long id, String newName) {
        CustomerAccount account =
                em.find(CustomerAccount.class, id);
        if (account == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        // Verify authorization by principal / tenant before changing.
        account.rename(newName);

        // Entity is managed: JPA syncs edits on flush/commit.
        return toView(account);
    }

    private CustomerView toView(CustomerAccount account) {
        return new CustomerView(
            account.getId(),
            account.getDisplayName(),
            account.isActive()
        );
    }
}
```

In real Java projects, `CustomerView` usually lives in its own file. Both examples assume Spring manages `EntityManager`/transaction manager and calls `CustomerService` via a bean proxy. Under proxy mode, `@Transactional` typically does not apply when one method in the same class calls `this.rename(...)`.

**Benefit of DTOs:** the controller receives only selected fields, not an entity holding lazy relations or sensitive columns. Once the transaction closes, `CustomerView` needs no persistence context to serialize, and serializers cannot accidentally trigger DB queries.

`@Transactional(readOnly = true)` communicates intent and may enable optimizations on some stacks; it is **not an authorization control or a guarantee that the DB rejects writes**. For operations that strictly forbid writes, verify DB permissions and actual transaction setup.

## 7. `merge`: Copying State, Not Reviving the Original Object

A common mistake is assuming:

```java
entityManager.merge(detached);
detached.rename("New Name"); // Assuming detached is now managed.
```

In reality, `EntityManager.merge` **returns a managed instance**, either one already in the context or one loaded/created to receive the copied state. The `detached` argument passed in **does not become managed** just because `merge` was called.

```java
CustomerAccount detached = /* previously detached object */;
CustomerAccount managedCopy = entityManager.merge(detached);

System.out.println(entityManager.contains(detached));    // false
System.out.println(entityManager.contains(managedCopy)); // true

managedCopy.rename("Managed Name");
// Mutate managedCopy; do not expect detached to be tracked.
```

This assumes the call occurs inside a valid context and `merge` succeeds. `contains(...)` only reports whether the object belongs to **the context in question**; an object can be managed in another context while not managed in the current one.

### 7.1. Why You Should Not `merge` Full Entities Received from an API

Suppose a client loads a profile at T1 with `displayName = "An"` and `active = true`, then an administrator suspends the account (`active = false`) at T2. The stale client submits JSON with `active = true` alongside a new name.

If the server deserializes JSON into an entity and `merge`s all fields, stale client data can overwrite the suspension or drop updates from another transaction, depending on version checks and merge rules.

A similar hazard occurs when clients send partial fields: `null`/default values in the deserialized entity may be copied as real changes. Cascade `MERGE` across an association graph widens the impact to many objects.

**Better pattern for partial-update APIs:**

1. Accept a DTO/command containing only fields the client is allowed to edit.
2. Verify authentication, ownership/tenant, and business conditions.
3. Inside a new transaction, `find` the **current managed** entity by ID.
4. Call a specific mutation method (like `rename`), instead of copying every attribute from the request.
5. Use `@Version` or concurrency control when detecting updates based on stale data is needed.

`merge` remains useful when you **genuinely hold a valid detached entity**, understand exactly what state should copy, and manage cascades and version conflicts. Do not treat it as the default handler for every REST request.

### 7.2. Distinguishing `persist`, `merge`, `remove`

| API | Purpose | Notes |
| --- | --- | --- |
| `persist(newEntity)` | Makes a new entity managed to insert on flush. | Passing a detached entity to `persist` can fail; do not use as upsert. |
| `merge(detachedOrNew)` | Copies state into a returned managed instance. | Argument does not become managed; check permissions, versions, cascades. |
| `remove(managedEntity)` | Marks a managed entity for deletion. | Typically needs `find`/`getReference` or proper `merge` first; never blindly remove detached objects. |
| `refresh(managedEntity)` | Reloads state from the database per provider rules. | Can discard unflushed edits on the object; entity must be managed. |

Operating on an entity already deleted in the DB by another transaction needs explicit handling: `find` can return `null`, `merge` can fail or behave depending on state/version, and you must never infer `merge` always means "UPDATE existing row."

## 8. Detached Entities and Lazy Loading

A JPA entity may define `@ManyToOne`/`@OneToMany` associations configured as `LAZY`. The provider normally loads the relation when accessed, provided the context is still active.

Example order model:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerAccount customer;

    // ...
}
```

If the controller receives `PurchaseOrder` after the transaction-scoped context closes and `customer` **was not yet loaded**, accessing a field that triggers a query can throw `LazyInitializationException` in Hibernate. This is a common error when serializing entities directly to JSON:

```java
// Example that can fail if order.customer is uninitialized
// and Hibernate's persistence context is already closed.
return order.getCustomer().getDisplayName();
```

**Not every access on a detached entity fails:** already-loaded fields are normal Java data, and already-initialized associations can be read. Problems occur when the provider needs to query the DB for lazy data and no suitable context remains.

Preferred solutions:

- **Build DTOs inside the service transaction:** read exact needed data while the context is open.
- **Query projections/DTOs directly** when endpoints need only a few columns, avoiding loading full entity graphs.
- **Use `JOIN FETCH` or `EntityGraph` intentionally** for required associations. Fetch only needed relations and check effects on pagination and duplicate rows.
- **Bound data volume and SQL count:** avoid N+1 loops fetching customer per order.

Example direct DTO query in JPQL:

```java
List<OrderSummary> rows = em.createQuery("""
    SELECT new com.example.api.OrderSummary(
        o.id, c.id, c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    WHERE o.status = :status
    ORDER BY o.id
    """, OrderSummary.class)
    .setParameter("status", OrderStatus.PAID)
    .setMaxResults(50)
    .getResultList();
```

This snippet assumes `PurchaseOrder` has `status` of type `OrderStatus` and `com.example.api.OrderSummary` has a matching constructor. It illustrates column projection; adapt to real mappings and stable pagination for large datasets.

Never "switch every association to `EAGER`" to cure lazy-loading errors: that can produce huge graphs, N+1 queries, or unpredictable SQL.

## 9. Concurrent Updates and Stale Entities

Detached entities often reflect a **stale snapshot**. When a user opens an edit form, waits a while, and saves, another transaction may already have updated the row. If the server blindly merges, newer changes risk being overwritten.

JPA supports **optimistic locking** via `@Version`. Suppose row `customer_account` has `version = 7`:

| Time | Transaction A | Transaction B |
| --- | --- | --- |
| T1 | Reads account version 7 | |
| T2 | | Reads account version 7 |
| T3 | | Renames and commits; version becomes 8 |
| T4 | Edits based on version 7, attempts flush/commit | |
| T5 | Receives optimistic locking error; cannot silently overwrite | |

Conceptually, a version-checked update looks like:

```sql
-- Conceptual illustration of version control; JPA provider generates SQL.
UPDATE customer_account
SET display_name = 'Name from A',
    version = 8
WHERE id = 101 AND version = 7;

-- If updated row count = 0: data changed or no longer exists.
```

Exact SQL generated by providers varies. `@Version` detects conflicts when the provider manages entity updates, but **does not automatically protect direct SQL/JDBC write paths** that skip version checks. Every writer must obey the appropriate protocol.

In Spring, conflicts can surface at `flush` or `commit` as `OptimisticLockException` or a framework-translated exception. Never catch the error and keep using a failed persistence context; roll back, inform the client, or open a fresh transaction with reloaded state.

For form edits, include `version`/ETag in the request and compare client expectation before mutating. If a new transaction `find`s version 8 and applies an old request without **checking the expected version**, `@Version` only checks races occurring *after the new transaction read*, missing the fact that the user edited form version 7. That is why the version displayed to the user must be carried forward.

### 9.1. When Should You Retry?

Never unconditionally retry optimistic lock conflicts by reloading the latest entity and overwriting everything with the old state. Safe retries usually require:

1. Opening a fresh transaction and reading current DB state.
2. Determining whether the business intent can be automatically reapplied or requires user resolution.
3. Updating only allowed fields and re-checking invariants.
4. Bounding retry attempts; separating connection/unknown-commit errors from optimistic conflicts.

For high-impact operations, if connection drops on `COMMIT` and it is unknown whether the DB committed, optimistic versions **do not replace idempotency keys**. Query durable results by request key before retrying effects.

## 10. `flush`, `clear`, and Batching: Managing Memory Properly

When importing thousands of records, the persistence context retains references to many managed entities and state snapshots. Memory grows, dirty checking slows down, and transactions hold locks longer.

Common batch pattern:

```java
@Transactional
public void importChunk(List<CustomerInput> inputs) {
    for (int i = 0; i < inputs.size(); i++) {
        CustomerAccount entity = toNewEntity(inputs.get(i));
        entityManager.persist(entity);

        if ((i + 1) % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This snippet assumes `toNewEntity` produces valid entities, uses an appropriate ID strategy, and executes inside a real transaction. `flush` syncs pending statements before `clear`; `clear` detaches managed entities to avoid retaining them indefinitely.

**Semantic warnings:**

- `flush` **does not commit** every 100 rows. With one transaction wrapping the entire batch, an error near the end can still roll back every flushed SQL statement.
- After `clear`, earlier entities become detached; do not continue editing them expecting dirty checking to persist changes.
- To commit per chunk and bound transaction size, give each chunk its own transaction boundary and design idempotency, inter-chunk consistency, and failure resumption.
- Avoid holding references to thousands of entities and lazy collections if only IDs/DTOs are needed later.

Another case is bulk `UPDATE`/`DELETE` via JPQL:

```java
int affected = entityManager.createQuery("""
    UPDATE CustomerAccount a
    SET a.active = false
    WHERE a.id IN :ids
    """)
    .setParameter("ids", ids)
    .executeUpdate();
```

**Bulk JPQL updates** execute directly against the database and can bypass managed entities already residing in the context; objects in the context may then hold stale data. Sync/clear/refresh appropriately before trusting subsequent context state. Bulk updates also do not necessarily trigger lifecycle callbacks or handle `@Version` like per-row managed updates. If complex invariants and version checks are needed, consider updating managed entities or explicit conditional SQL.

## 11. Common Design Mistakes at Application Boundaries

| Situation | Consequence | Design Fix |
| --- | --- | --- |
| Returning JPA entities straight from controllers | Exposes unneeded fields, triggers lazy loading outside tx, circular serialization | Use DTOs/projections with explicit contracts. |
| Calling setters on detached entities expecting DB sync | No dirty checking from closed context | Open transaction, load managed entity, apply valid intent. |
| Calling `merge(x)` then editing `x` | `x` remains detached; further edits go untracked | Use the managed instance returned by `merge` when merging is truly needed. |
| Deserializing JSON straight to entities and calling `merge` | Stale overwrites, mass assignment, or unintended cascades | Use Request DTOs, check permissions/fields, update loaded entity. |
| Relying on OSIV to return lazy entities | DB queries spill into presentation layer, hard to measure, N+1 | Fetch/map DTOs inside service transaction. |
| Calling `clear` before `flush` | Unsynced managed changes can be lost | Flush appropriately before clear; roll back properly on failure. |
| Calling `@Transactional` repository/service method via `this` | Transaction proxy may not apply | Call via Spring bean / proper service boundary. |
| Caching managed entities across requests/threads | Context is not thread-safe; stale data and broken lazy relations | Cache DTOs/immutable snapshots; reload inside transactions. |
| Having `@Version` without sending old form version | Fails to catch stale client edits made before the new transaction started | Carry and validate expected version/ETag on update. |
| Running bulk updates then reading old managed entities | Context out of sync with bulk SQL changes | Flush/clear/refresh intentionally. |

Never use `EntityManager` as a global repository shared across threads. A real `EntityManager` (and its persistence context) is not thread-safe for concurrent access; Spring injects a proxy routing to an execution- and transaction-scoped instance. Distinguish a framework-managed proxy injected into a singleton service from manually creating and holding a real `EntityManager` in a singleton.

## 12. Hands-On Exercise: Updating Profiles via API Without Lost Updates

**Context:** A customer account management application. The profile edit screen shows `id`, `displayName`, `active`, and `version`. Rules: users may rename accounts belonging to their own tenant, and may not reactivate a deactivated account.

**Tasks:**

1. Create table `customer_account` with `version` and entity `CustomerAccount` with `@Version`, `rename`, and an appropriate JPA constructor.
2. Create endpoint `GET /accounts/{id}` returning a DTO with ID, name, active flag, and version; do not return the entity directly.
3. Create Request DTO `RenameAccountRequest(String displayName, Long expectedVersion)`. Inside the service transaction, check permissions/tenant, `find` the current entity, and compare `expectedVersion` against the managed entity's version before renaming.
4. When versions mismatch, return a conflict (such as HTTP `409`/`412` per API contract) and guide handling for stale forms; do not auto-merge all fields.
5. Write a test where two clients read version 3, client A saves first to version 4, and client B submitting version 3 is rejected; verify A's state is preserved.
6. Intentionally call `entityManager.detach(account)` before `rename`; observe that changes do not auto-sync, then rewrite cleanly operating on the managed entity.
7. Query orders with lazy associations after transaction completion; replace direct entity return with projections/DTOs and measure SQL counts to prevent N+1.
8. Try a batch import with `flush` and `clear`, confirming per-chunk transaction/error semantics without confusing flush with commit.

**Verification Table**

| Scenario | Expected Outcome |
| --- | --- |
| Rename on managed entity inside valid transaction | Change flushes/commits per rules. |
| Rename on detached entity without merge/reload | DB does not change automatically from detached setter. |
| `merge` detached and edit returned instance | Returned instance is managed and tracked. |
| Two clients write from stale version | Conflict detected; no silent overwrite. |
| API accepts only `displayName` | Cannot alter `active`/`tenantId` via mass assignment. |
| Serialize DTO after transaction closes | Zero lazy-loading queries from entity. |
| `clear` after `flush`ing a batch | Old entities leave context; flushed data still awaits commit. |

**Self-Check Questions**

1. Why do two `find` calls for the same ID inside one persistence context usually return the same instance?
2. `flush` emitted an `UPDATE` SQL statement, then the transaction rolled back: what is the resulting data state?
3. Why can you still invoke getters/setters on a detached entity without it updating the database?
4. What is the key difference between `merge(detached)` and "reattaching the detached object itself"?
5. Is a JSON object whose `id` matches an existing DB ID automatically a detached JPA entity?
6. Why does returning an entity with lazy relations directly from a controller risk errors or N+1 queries?
7. When does `@Version` catch lost updates, and why do API forms also need an expected version?
8. After a bulk JPQL update, why must you reconsider the state of managed entities?
9. When can `entityManager.clear()` discard unflushed changes?
10. If a request drops connection right at `COMMIT`, why doesn't having a managed entity in memory prove the transaction committed?

## Key Takeaways

A **managed entity** belongs to an active persistence context, enabling JPA to detect changes and sync them at flush/commit. A **detached entity** remains a Java object holding data and identity, yet is no longer tracked by that context; calling setters on it does not auto-update the database. `merge` copies state into a returned managed object rather than making its argument managed.

When designing Java persistence boundaries, place business mutations inside explicit transactions, load the current managed entity, apply only permitted fields, and use versions/ETags to detect updates from stale data. Return DTOs from services, control lazy loading, avoid holding entities across requests/threads, and distinguish `flush` from `commit` to curb consistency, security, and performance bugs.
