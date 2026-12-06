# Coordinating `flush` and `clear` Around Modifying Queries in JPA

When working with a relational database through JPA, we typically modify entities by calling setters and letting JPA automatically generate SQL statements when synchronizing the persistence context. However, **bulk modifying queries** (bulk `UPDATE`/`DELETE` via JPQL, the Criteria API, or native SQL) go directly to the database and **do not update the state of managed entities in the persistence context**. If not coordinated properly, the application can send SQL in an unintended order, read stale data, or lose changes still sitting in memory.

The standard workflow when a transaction both modifies regular entities and executes a modifying query is:

```text
Managed entities with unsynchronized changes
                |
                v
       EntityManager.flush()
    Push pending edits to SQL
                |
                v
      JPQL UPDATE / DELETE
      Mutate directly in DB
                |
                v
       EntityManager.clear()
      Detach all old entities
                |
                v
   find()/query to fetch fresh state
                |
                v
        Commit or rollback
```

This is a **conditional safety pattern**, not a mandatory rule for every query: `flush` and `clear` must be decided based on whether pending edits exist and whether the transaction still uses loaded entities after bulk DML.

## 1. Why Do Bulk UPDATE/DELETE Cause State Divergence?

The persistence context is the scope where JPA tracks **managed** entities. Within the same persistence context, calling `find(Account.class, 1L)` multiple times usually returns the exact same managed object; dirty checking compares attributes to synchronize changes down to the database.

Consider the scenario:

```java
Account account = em.find(Account.class, 1L); // active = true

int affected = em.createQuery("""
    UPDATE Account a
       SET a.active = false
     WHERE a.id = :id
    """)
    .setParameter("id", 1L)
    .executeUpdate();

System.out.println(account.isActive()); // may still be true
Account again = em.find(Account.class, 1L);
System.out.println(again.isActive());   // may still be true
```

Assuming `affected` reports the query modified the record in the DB, the `account` object **is not automatically updated to `active = false`**. A subsequent `find` in the same persistence context may still return the exact same old object. This differs from updating entities via setters and dirty checking.

Key characteristics of bulk DML:

- The query applies directly to matching records rather than iterating over managed entities to invoke setters.
- The persistence context may hold stale state or even retain references to an entity deleted by bulk `DELETE`.
- Incrementing `@Version`, per-entity optimistic locking checks, JPA lifecycle callbacks like `@PreUpdate`/`@PreRemove`, and JPA cascades do not automatically fire the way per-entity `save`/`remove` do. Constraints, triggers, and cascades declared **in the database** still apply.
- `executeUpdate()` returns the affected element count reported by the provider; it is not a mechanism for synchronizing managed objects.

Therefore, two opposite directions must be handled: **before bulk DML**, ensure pending edits are written as SQL if they must take effect prior to the query; **after bulk DML**, ensure the application does not keep trusting stale entity state.

## 2. Distinguishing `flush()`, `clear()`, and `commit`

| Operation | Primary Effect | What Does Not Happen |
|---|---|---|
| `em.flush()` | Synchronizes pending persistence context changes into SQL statements within the current transaction | Does not end the transaction; does not auto-refresh entities altered by bulk DML |
| `em.clear()` | Detaches **all** managed entities from the persistence context; subsequent loads can create new managed entities | Does not auto-write unflushed changes; does not roll back already-flushed SQL |
| `em.refresh(entity)` | Re-reads database state for **one still-managed entity**, overwriting that entity's in-memory state | Does not clear the entire persistence context |
| `commit` | Completes the transaction successfully; usually includes flushing required changes | Does not replace handling stale entities if they are read before the transaction ends |
| `rollback` | Cancels transactional changes at the database level | Does not mean held Java objects automatically revert to their prior state |

For example, `flush()` may have emitted `UPDATE accounts ...`, yet the transaction has not committed and can still roll back. Conversely, `clear()` discards unsynchronized **in-memory** data; without a prior flush, edits can be lost from dirty checking.

**A transaction is required for bulk UPDATE/DELETE and for normal persistence context flushing.** In Spring applications, placing a transaction boundary on the service via `@Transactional` keeps the entire sequence inside one transaction.

## 3. Why Flush **Before** a Modifying Query?

Suppose an `Account` entity is managed and has unwritten modifications:

```java
Account account = em.find(Account.class, accountId);
account.setReviewedAt(Instant.now()); // new edit sits in persistence context
```

If the subsequent bulk statement depends on `reviewedAt`, or operates on the same record, the in-memory data might not yet exist in the database when the bulk SQL executes. `flush()` proactively synchronizes it first:

```java
em.flush(); // send SQL for earlier edits

int affected = em.createQuery("""
    UPDATE Account a
       SET a.active = false
     WHERE a.active = true
       AND a.lastLoginAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

If the order is reversed to `executeUpdate() → flush()`, an old dirty entity could be synchronized **after** the bulk update. Depending on the provider, column update mode, and mapping, that SQL might partially overwrite bulk DML results or produce a final state diverging from business intent.

### Is Auto-Flush Enough?

JPA offers two common flush mode choices:

- `FlushModeType.AUTO`: the provider is responsible for ensuring changes that could affect query results are visible per JPA specification rules. Hibernate may auto-flush before relevant queries, though exact timing depends on queries, mappings, and execution path.
- `FlushModeType.COMMIT`: how unflushed changes affect queries before commit is not strictly mandated the way `AUTO` is.

Do not rely on an implicit auto-flush when the order **"sync entity edits first, then run bulk UPDATE/DELETE"** is an explicit business requirement. Calling `flush()` makes that order explicit and avoids depending on whether the provider decides to auto-flush.

Additionally, `flush()` can catch DB constraint violations, optimistic locking errors, or SQL errors from pending edits early. If flushing fails, handle the transaction via rollback rather than proceeding with the bulk update.

## 4. Why Clear **After** a Modifying Query?

After bulk SQL executes, JPA does not traverse every managed entity to update its attributes. `clear()` evicts old managed instances so subsequent `find()`/query calls reload fresh data from the DB:

```java
Account account = em.find(Account.class, accountId);

em.createQuery("""
    UPDATE Account a SET a.active = false WHERE a.id = :id
    """)
    .setParameter("id", accountId)
    .executeUpdate();

// account is still the old Java object; its active attribute did not change.
em.clear();

Account refreshed = em.find(Account.class, accountId);
// refreshed is a new managed entity reading post-UPDATE state.
```

Note: **`clear()` detaches all entities, not just entities from the updated table**. The `account` variable still references the old object, yet that object is now detached; modifying its fields after `clear()` will not be persisted automatically by JPA. Uninitialized lazy collections may also no longer work as before once detached from the persistence context.

If you only need to sync **one entity** while keeping other entities managed, consider `em.refresh(entity)` after flushing changes you want to keep. `refresh` overwrites that object's state with reloaded data; it is inappropriate to call indiscriminately while the object holds unflushed edits.

## 5. Complete Example with `EntityManager`

Suppose a system has an `Account` entity with attributes `id`, `active`, `lastLoginAt`, and `reviewedAt`. When staff review an account, the system wants to record the review timestamp and then deactivate the account if it has not logged in for too long.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;

@Service
public class AccountMaintenanceService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public boolean deactivateIfDormant(Long accountId, Instant cutoff) {
        Account managed = em.find(Account.class, accountId);
        if (managed == null) {
            return false;
        }

        // (1) Modify entity via normal dirty checking.
        managed.setReviewedAt(Instant.now());

        // (2) Write pending edit before running bulk SQL.
        em.flush();

        // (3) Bulk UPDATE acts directly on the database.
        int affected = em.createQuery("""
                UPDATE Account a
                   SET a.active = false
                 WHERE a.id = :id
                   AND a.active = true
                   AND a.lastLoginAt < :cutoff
                """)
            .setParameter("id", accountId)
            .setParameter("cutoff", cutoff)
            .executeUpdate();

        // (4) Evict managed entities that may retain stale state.
        em.clear();

        // (5) Re-read after bulk UPDATE within the same transaction.
        Account reloaded = em.find(Account.class, accountId);
        return affected > 0 && reloaded != null && !reloaded.isActive();
    }
}
```

At step (2), `reviewedAt` is synchronized first. Step (3) runs the JPQL query updating eligible accounts. After step (3), `managed.isActive()` may still return `true` because the object's in-memory data was not updated by bulk SQL. Step (4) detaches that object, and step (5) loads a fresh entity with the `active` value stored in the DB from the current transaction's perspective.

The method executes inside one transaction: if an error occurs and the transaction rolls back, both the `reviewedAt` write and the bulk update roll back with the transaction. The `flush` at step (2) is not an independent commit.

In real applications, when returning results outside the transaction, DTOs clearly represent the data to return and avoid accidentally reusing detached entities.

## 6. Equivalent Approach in Spring Data JPA

For repositories declaring `@Query` for bulk DML, Spring Data JPA provides `@Modifying`. Two attributes control these exact operations:

| Attribute | Default Value | When Set to `true` |
|---|---|---|
| `flushAutomatically` | `false` | Calls flush on the persistence context before executing the modifying query |
| `clearAutomatically` | `false` | Calls clear on the persistence context after executing the modifying query |

```java
import java.time.Instant;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AccountRepository extends JpaRepository<Account, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        UPDATE Account a
           SET a.active = false
         WHERE a.active = true
           AND a.lastLoginAt < :cutoff
        """)
    int deactivateDormant(@Param("cutoff") Instant cutoff);
}
```

Invoking the repository from a transactional service:

```java
import java.time.Instant;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountBatchService {
    private final AccountRepository repository;

    public AccountBatchService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int deactivateDormantAccounts(Instant cutoff) {
        return repository.deactivateDormant(cutoff);
    }
}
```

In terms of ordering, the repository method corresponds to:

```java
em.flush();             // flushAutomatically = true
query.executeUpdate();  // @Modifying query
em.clear();             // clearAutomatically = true
```

**`@Modifying` does not create a transaction by itself**: `@Transactional` must still be configured at the proper place. `@Modifying` here serves a modifying query declared via `@Query`; it is unnecessary for ordinary repository CRUD operations.

When both flags are enabled, understand that **every managed entity in the same persistence context** is flushed and then detached, even entities unrelated to the `UPDATE`. Hence invoke bulk DML at processing points with clear transaction boundaries and entity-usage plans.

## 7. Choosing the Right Order for Each Scenario

| Scenario | Recommended Handling | Reason |
|---|---|---|
| Dirty entities exist and bulk DML must see those edits | `flush → bulk DML` | Ensures required changes are sent as SQL before the query |
| After bulk DML, affected entities will be `find`/queried again | `bulk DML → clear → reload` | Avoids reusing stale managed state |
| Both pending edits exist and fresh data is needed afterward | `flush → bulk DML → clear → reload` | Handles both write ordering and stale entity state |
| Bulk DML runs at end of transaction with no further entity access | Immediate `clear` may be unnecessary | No re-read step in the same persistence context |
| Only one entity needs state synced; others must stay managed | `flush` if needed, bulk DML, then `refresh(entity)` | Limits in-memory synchronization scope |
| No dirty entities in the persistence context | Explicit `flush` may be unnecessary | No pending changes waiting to be pushed to the DB |
| Bulk `DELETE` followed by accessing deleted entity again | `clear` before reloading/checking existence | Avoids encountering managed entities whose DB row is gone |

This table assumes operations run inside an appropriate transaction. With native SQL, auto-flush and cache-sync mechanics may depend on the provider, making explicit synchronization and cache awareness even more critical.

## 8. Common Mistakes

### 8.1. Calling `clear` Before `flush`: Losing Unsynchronized Edits

```java
Account account = em.find(Account.class, accountId);
account.setReviewedAt(Instant.now()); // unflushed

em.clear(); // account becomes detached; pending edit may be discarded
```

From JPA's perspective, the new `reviewedAt` value is no longer dirty state on a managed entity. To keep it, flush before clearing or restructure the flow to save edits through a valid managed entity.

### 8.2. Only Flushing After Bulk: Can Invert Write Order

```java
Account account = em.find(Account.class, accountId);
account.setActive(true); // dirty state

em.createQuery("UPDATE Account a SET a.active = false WHERE a.id = :id")
  .setParameter("id", accountId)
  .executeUpdate();

em.flush(); // dirty edit from account may write after bulk SQL
```

If `account` stays managed, the final outcome may contradict the intent to "deactivate". Flush timing depends on flush mode and provider, making this snippet unpredictable. If the bulk update must happen **after** entity edits, explicitly flush before bulk.

### 8.3. Calling `clear` and Then Continuing to Mutate the Old Entity Variable

```java
Account old = em.find(Account.class, accountId);
em.flush();
em.createQuery("UPDATE Account a SET a.active = false WHERE a.id = :id")
  .setParameter("id", accountId)
  .executeUpdate();
em.clear();

old.setReviewedAt(Instant.now()); // old is detached, will not auto-save
Account current = em.find(Account.class, accountId); // new managed entity
current.setReviewedAt(Instant.now()); // JPA tracks this change
```

Do not call `merge(old)` mechanically after a bulk update: stale data in `old` can overwrite fresh state if mapping and merge behavior allow it. Reload, determine fields to edit, and update the newly managed entity.

### 8.4. Treating `flush` as `commit` or `clear` as `rollback`

`flush` only synchronizes within the transaction, so a subsequent rollback can still revert sent SQL. `clear` only changes object management state in the application; it does not undo executed SQL. Therefore, bulk DML errors must be handled through transactions, not by calling `clear()`.

### 8.5. Forgetting That Bulk DML Bypasses Per-Entity Mechanics

Bulk `UPDATE`/`DELETE` does not automatically run per-entity modification/deletion flows the way entity lifecycles normally do. If business logic relies on callbacks, entity listeners, JPA cascades, or default `@Version` checks, consider:

- Updating/deleting per entity when JPA lifecycle and cascades are needed;
- Or explicitly implementing version checks, audit logging, and required constraints at the appropriate layer when choosing bulk DML.

For example, with a numeric version field, a bulk update needing optimistic locking may have to add `WHERE a.version = :expectedVersion` and manage incrementing the version per mapping/provider; simply placing `@Version` on the entity **does not automatically make every bulk update check version**.

### 8.6. Forgetting Other Cache Layers

`em.clear()` empties the **first-level cache/persistence context**, which does not clear entries in the second-level cache or query cache. With native SQL, DB triggers, cross-application writes, or custom cache setups, verify the provider's cache invalidation mechanics. When an entity's second-level cache must be evicted explicitly, JPA provides:

```java
em.getEntityManagerFactory().getCache().evict(Account.class);
```

This command has a different scope from `clear()` and should not be called routinely if the provider already synchronizes caches properly per its design.

## 9. Performance and Transaction Boundary Considerations

Bulk DML offers major advantages when processing many records in one or a few SQL statements. Still, `flush` can trigger full dirty checking and extra SQL, while `clear` forces objects to be reloaded if used further. Do not invoke both at every step merely out of habit.

For instance, a standalone bulk update job that holds no managed entities and ends the transaction immediately after `executeUpdate()` typically does not need an explicit `clear`. Conversely, in a long transaction manipulating many entities, clearing everything can invalidate references the rest of the service expects to remain managed. That is why bulk DML belongs at sensible processing boundaries, in separate transactions when needed, with explicit documentation of which objects must be reloaded afterward.

For batch processing jobs, the `flush → clear` pattern is also used periodically to bound managed entity counts; however, that aims at memory optimization during per-entity processing, unlike **clearing after a bulk query to avoid stale data**. Both cases may call the same APIs, yet you must understand the distinct reason and timing.

## 10. Remembering Through One Scenario

Suppose a transaction:

1. Loads `Account#42` and updates `reviewedAt` to record review history.
2. Runs a bulk `UPDATE` setting `active = false` for dormant accounts.
3. Re-reads `Account#42` to display the result immediately.

Skipping `flush` before (2) means the `reviewedAt` update may not have been sent when bulk runs. Skipping `clear` after (2) means step (3) may return the old managed `Account#42` with `active = true`. Calling `clear` while forgetting to flush `reviewedAt` risks losing the review history record.

When all three needs coexist, the clearest sequence is:

```java
em.flush();                  // Complete pre-bulk edits at SQL level
int count = query.executeUpdate(); // Direct UPDATE/DELETE in DB
em.clear();                  // Discard old managed entities
Account fresh = em.find(Account.class, accountId); // Reload when needed
```

**Design principle:** `flush` resolves synchronization order **before** a modifying query; `clear` resolves in-memory entity state **after** a modifying query. Both operate inside transaction boundaries and never replace `commit`/`rollback`.
