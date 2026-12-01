# ORM Object Memory and Data Modified by Another Transaction

An ORM (Object-Relational Mapping) maps database rows to objects in application memory. Once an object has been loaded by the ORM into a session or persistence context, the ORM typically retains a representation of it to track changes and ensure the same row is not represented as multiple distinct managed objects within the same unit of work.

This creates a situation that is easy to misunderstand: another transaction may update and commit a row in the database, yet the object held by the application still contains the old value. The database has the new data, while the object in memory still reflects the earlier read. This is **stale object state**.

The issue does not necessarily mean the ORM read incorrectly or the database failed to update. The ORM may simply be returning an already-managed object from its identity map instead of reloading and overwriting its state. To obtain fresh data, the application must choose the right operation such as `refresh`, `expire`, `clear`/`detach`, or starting a new transaction depending on the ORM and isolation level.

Beyond displaying old values, a stale object can also cause a lost update: the application modifies the object based on old data and writes it back, inadvertently overwriting committed changes from another transaction. Persistence context lifecycles must be combined with optimistic locking, pessimistic locking, and database isolation rules.

## 1. Why Does the ORM Keep Objects in Memory?

When an application queries an `Account` row, the ORM usually instantiates an object and places it into a managed area such as a Hibernate persistence context, JPA `EntityManager`, SQLAlchemy `Session`, or EF Core `DbContext`.

This managed area serves several responsibilities:

- **Identity map:** for the same primary key within the same persistence context, the ORM typically returns the same object instance.
- **Dirty checking:** the ORM tracks state to know which objects changed and require generating an `UPDATE`.
- **Unit of work:** the ORM collects changes and synchronizes them to the database at flush or commit.
- **Relationship management:** the ORM tracks associations between objects and coordinates inserts/updates/deletes in the proper order.
- **Access optimization:** the ORM can avoid re-querying a row already loaded in the same context.

For example, the application reads account 42:

```java
Account account = entityManager.find(Account.class, 42L);
System.out.println(account.getBalance());
```

After the first read, `account` becomes a managed entity in the persistence context. If the same `EntityManager` calls `find` again with key 42, JPA usually returns the already-managed instance. The ORM does not necessarily issue a new `SELECT` to fetch the current data from the database.

This is intentional behavior. If every access created a new object and replaced the old one, the ORM would struggle to track dirty state, object relationships, and unflushed application changes.

## 2. Identity Map and Stale Object State

An identity map is an internal map associating a row's identifier key to the managed object. Example:

```text
Persistence context of application A

Entity key             Object in memory
Account#42       --->  Account(id=42, balance=100)
Account#77       --->  Account(id=77, balance=250)
```

Suppose application A's transaction T1 loaded `Account#42` with `balance = 100`. Another request's transaction T2 updates the balance to 120 and commits. The database now holds 120, yet A's identity map still points to the object holding 100.

```text
Database after T2 commits:
  Account#42.balance = 120

Persistence context of A:
  Account#42.balance = 100  [previously loaded object]
```

If A calls `find(Account.class, 42L)` again inside the same context, the ORM may return the old object with balance 100. This is why a primary-key lookup does not necessarily mean reading the latest data from the database.

### 2.1. The same object in a context does not mean the same database snapshot

The identity map is an ORM-layer mechanism. Snapshots/isolation are database-layer mechanisms. These two layers operate independently while influencing each other.

- The identity map decides whether the ORM reuses an already-loaded instance.
- The isolation level decides which commits from other transactions a transaction can see.
- A second-level cache or query cache can add another storage layer between the ORM and the database.

Even when the isolation level allows a new `SELECT` to see recent commits, the ORM can still return a managed object holding old values. Conversely, if the transaction uses a fixed snapshot, a refresh operation may query the database yet still only see the version from the old snapshot.

Therefore, to understand why an object has not changed, examine both the persistence context state and the current transaction/isolation level.

## 3. Example: Two Transactions Updating the Same Account

Suppose the database has the row:

| account_id | balance | version |
|---:|---:|---:|
| 42 | 100 | 5 |

Application A opens T1 and loads the object. Application B opens T2, updates the balance to 120, and commits.

```text
Time ----------------------------------------------------------------->

T1 / ORM A                         T2 / ORM B
--------------------------------   --------------------------------
BEGIN                              BEGIN
SELECT Account#42
object.balance = 100
                                   UPDATE balance = 120
                                   COMMIT
find(Account#42) again
ORM may return old object: 100
```

After T2 commits, the database stores 120. Yet the managed object in T1 may still hold 100. If the application displays this object to a user, the user sees stale data even though another transaction succeeded.

If T1 only reads for display and then finishes, the issue may just be data freshness. If T1 proceeds to modify the object and flush, the risk of overwriting T2's change arises.

## 4. Why Can Re-Querying Still Return an Old Object?

A common misconception is: "If I run the query again, the ORM will definitely replace the object with new values." This is not true for all query types and all ORMs.

In JPA/Hibernate, an entity already managed in the persistence context is identified by its entity type and primary key. When a query returns that same entity, the ORM typically links the result to the already-managed instance. Executing new SQL does not mean the ORM overwrites every field in the existing instance.

Example:

```java
Account first = entityManager.find(Account.class, 42L);

// Another transaction updates balance and commits.

Account again = entityManager.find(Account.class, 42L);

System.out.println(first == again); // usually true within the same context
System.out.println(again.getBalance()); // may still be the old value
```

With a JPQL query, Hibernate may execute SQL to find matching entities. Yet if a corresponding entity is already in the persistence context, the result may still return the existing managed instance. Distinguish between the query finding which rows match and the ORM refreshing the state of an existing object.

Other ORMs have similar mechanisms, though details differ:

- SQLAlchemy `Session` uses an identity map; querying the same primary key usually returns the managed instance. Depending on the case, `refresh`, `expire`, or `populate_existing` can be used.
- EF Core tracking queries usually return the already-tracked entity and do not overwrite its current/original values simply by re-querying. `Reload`, no-tracking queries, or a new `DbContext` can be used.
- JPA/Hibernate uses a persistence context; `refresh`, `detach`, `clear`, and a new `EntityManager` have distinct semantics.

## 5. Refresh: Reloading State from the Database

`refresh` asks the ORM to reload the state of a managed object from the database. This is the appropriate operation when the application wants to keep the current object instance while synchronizing its fields with the data visible to the current transaction.

JPA example:

```java
Account account = entityManager.find(Account.class, 42L);

// Another transaction updates balance and commits.

entityManager.refresh(account);
System.out.println(account.getBalance());
```

`refresh` typically issues a query to re-read the row and synchronize object state. However, understand two important limitations:

1. `refresh` can overwrite unflushed in-memory changes on that very object.
2. `refresh` still obeys the snapshot/isolation level of the current transaction; it does not guarantee seeing commits newer than the snapshot.

If the object has local changes that must be kept, decide to flush or save them before refreshing. Do not mechanically call refresh on dirty objects, as unsaved values can be lost.

### 5.1. Refresh in SQLAlchemy

With SQLAlchemy:

```python
account = session.get(Account, 42)

# Another transaction has updated and committed.

session.refresh(account)
print(account.balance)
```

`Session.refresh()` issues a query to reload expired/requested attributes from the database within the current transaction. If the transaction is at an isolation level with a fixed snapshot, the returned value may still be the old version.

### 5.2. Reload in EF Core

With EF Core:

```csharp
var account = await db.Accounts.FindAsync(42);

// Another DbContext has updated and committed.

await db.Entry(account).ReloadAsync();
Console.WriteLine(account.Balance);
```

`ReloadAsync` refreshes tracked values from the database within the scope of the active transaction. If the transaction snapshot cannot see other commits yet, close the old transaction and start a new one according to business needs.

## 6. Expire: Marking State to Be Reloaded on Access

Instead of reloading immediately, an ORM can mark attributes or an object as expired. When the application subsequently accesses an attribute, the ORM issues a query to reload the data.

SQLAlchemy provides `expire` and `expire_all`:

```python
account = session.get(Account, 42)

# Another transaction commits a change.

session.expire(account)
print(account.balance)  # re-queries when accessing expired attribute
```

Or:

```python
session.expire_all()
```

`expire` is useful when you want to keep the instance and defer re-reading until needed. However, it does not change the isolation level. If the session remains inside a transaction with an old snapshot, the reload may still see data from that snapshot.

In JPA/Hibernate, the corresponding operations are typically `refresh` or removing the entity from the persistence context; JPA has no standard `expire` API identical to SQLAlchemy. Do not carry API names from one ORM to another assuming identical semantics.

## 7. Detach, Clear, and Creating a New Persistence Context

Another approach is to remove the object from the managed scope so that the next access does not reuse the old instance.

In JPA:

```java
entityManager.detach(account); // detaches only this entity

// Or:
entityManager.clear();          // detaches all managed entities
```

After `detach`, the current object becomes detached. Calling `find` again can construct or load a fresh managed instance. `clear` detaches every entity in the persistence context.

In Hibernate, `Session.evict(entity)` removes one entity from the session; `Session.clear()` removes all. With EF Core, you can use a new `DbContext` or adjust tracking state; with SQLAlchemy, `expunge`/`expunge_all` detaches instances from the session.

### 7.1. Be careful with unflushed changes

Before calling `clear`, `detach`, or `expunge`, determine whether the object has unsaved local modifications. If the ORM removes an object from the context before flush, those changes may never be written to the database.

In JPA, you can `flush` before `clear` if managed changes need to be saved:

```java
entityManager.flush();
entityManager.clear();
```

Only flush when current changes are valid and should be written. `flush` is not `commit`: the transaction can still roll back afterward.

If the goal is to read fresh data from a new transaction, the cleanest approach is usually to end the old transaction, close or clear the context per application lifecycle, and start a new transaction/persistence context. This avoids holding old snapshots or stale objects for too long.

## 8. A New Transaction May Be Needed to See New Commits

Even when the ORM actually issues a new `SELECT`, the database still decides which version is visible based on the isolation level.

### 8.1. READ COMMITTED

In many DBMSs, `READ COMMITTED` allows each statement to see commits made by other transactions before the statement begins. Thus, if T1 runs a new `SELECT` after T2 commits, the database can return the new value.

Nevertheless, a managed object in the identity map may still hold the old value if the ORM does not refresh it. A `refresh`, expire/reload, or a new context may be needed.

### 8.2. REPEATABLE READ or snapshot isolation

At an isolation level that holds a transaction-wide snapshot, T1 may continue seeing the state as of when its snapshot was taken, even after T2 commits. A refresh within the same T1 does not necessarily bypass that snapshot.

Conceptual example:

```text
T1: BEGIN; acquire snapshot S1; read balance = 100
T2: UPDATE balance = 120; COMMIT
T1: refresh/re-query inside snapshot S1
    -> may still see balance = 100
T1: COMMIT
New T1: BEGIN; new snapshot; read balance = 120
```

Exact behavior of `REPEATABLE READ` differs among PostgreSQL, InnoDB, SQL Server, and Oracle. Some systems use transaction-level snapshots; others use locking or specific update conflict rules. Verify the isolation semantics of the DBMS in use.

### 8.3. SERIALIZABLE

`SERIALIZABLE` can cause transactions to wait or abort when non-serializable conflicts are detected. If a transaction suffers a serialization failure, the application must roll back and retry the entire unit of work in a new transaction. Simply refreshing an object cannot turn a failed transaction into a valid one.

## 9. Stale Objects Can Cause Lost Updates

A more serious risk than displaying stale data is overwriting another transaction's changes.

Suppose the initial balance is 100. T1 loads the object with balance 100. T2 updates balance to 120 and commits. T1 still holds the old object, adds 10, and flushes 110.

```text
T1 / ORM A                         T2 / ORM B
--------------------------------   --------------------------------
Read balance = 100
                                   UPDATE balance = 120
                                   COMMIT
Object in A is still 100
T1 adds 10 -> object = 110
UPDATE balance = 110
COMMIT

Final result = 110
T2's update of 120 was overwritten.
```

If business logic intended to add 10 to the latest balance, the right answer should be 130. Computing from the stale object and writing back 110 lost T2's update.

This is a lost update. The identity map allowed the stale object to linger; the lack of conflict detection allowed T1 to overwrite a committed change.

## 10. Optimistic Locking with a Version Column

Optimistic locking detects when an object has been modified by another transaction since it was loaded. ORMs usually use a version or timestamp column to compare versions on update.

Table example:

| account_id | balance | version |
|---:|---:|---:|
| 42 | 100 | 5 |

T1 loads version 5. T2 updates the balance and increments version to 6. When T1 flushes, the ORM sends a conditional update checking that version is still 5. Because the database now has version 6, T1's update modifies zero rows and the ORM raises an optimistic locking conflict.

Conceptual SQL:

```sql
UPDATE account
SET balance = 110,
    version = 6
WHERE account_id = 42
  AND version = 5;
```

If the row count is 0, the object is no longer the current version. The application must roll back and handle the conflict per business rules; typically by reloading the data, recomputing the decision, and retrying the entire transaction.

### 10.1. JPA @Version

```java
@Entity
public class Account {
    @Id
    private Long id;

    private BigDecimal balance;

    @Version
    private long version;
}
```

The JPA provider uses the `@Version` field to check for conflicts when updating or deleting a versioned entity. If the version has changed, flush/commit can throw `OptimisticLockException`.

### 10.2. Hibernate and other ORMs

Hibernate supports a version column via `@Version`. SQLAlchemy has `version_id_col` on the mapper to verify the version when the ORM flushes an instance. EF Core can configure a concurrency token such as `rowversion` in SQL Server or an application-managed version column.

SQLAlchemy example:

```python
class Account(Base):
    __tablename__ = "account"

    id = mapped_column(primary_key=True)
    balance = mapped_column(Numeric(12, 2))
    version_id = mapped_column(Integer, nullable=False)

    __mapper_args__ = {
        "version_id_col": version_id
    }
```

EF Core example:

```csharp
public class Account
{
    public long Id { get; set; }
    public decimal Balance { get; set; }

    [Timestamp]
    public byte[] RowVersion { get; set; } = [];
}
```

Configuration details and version data types depend on the ORM and DBMS. A version column is not a business timestamp; it is a token for identifying row revisions.

### 10.3. Every write path must update the version

Optimistic locking detects changes only if every relevant write path follows the version protocol. A native SQL statement or batch update outside the ORM might modify `balance` without incrementing `version`. In that case, an ORM holding the old version might fail to detect the change.

If the application uses direct SQL, stored procedures, or jobs outside the ORM, ensure they also update the version/concurrency token or provide an equivalent check.

## 11. Pessimistic Locking When a Lock Is Needed Before Modifying

If conflicts are frequent or business rules require serializing updates on a row, pessimistic locking can be used. The transaction acquires a database lock before reading/modifying so that other transactions must wait or cannot acquire conflicting locks.

JPA supports lock modes:

```java
Account account = entityManager.find(
    Account.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);

account.setBalance(account.getBalance().add(amount));
```

Or using a query lock:

```java
Account account = entityManager.createQuery(
    "select a from Account a where a.id = :id", Account.class)
    .setParameter("id", 42L)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();
```

In PostgreSQL, the corresponding mechanism typically uses `SELECT ... FOR UPDATE`. MySQL InnoDB, Oracle, and SQL Server have their own locking syntax and semantics.

Pessimistic locking fits when a transaction needs to read data and is certain to update it under frequent contention. In return, other transactions may have to wait; holding locks for long increases blocking and deadlocks. Never call external services or wait for users while holding locks.

### 11.1. A lock does not automatically make an already-loaded object fresh

If the ORM already loaded an object before acquiring a pessimistic lock, understand whether that object is refreshed according to your ORM's semantics. A row lock only coordinates access inside the database; it does not automatically replace values sitting in the application heap.

A safe flow is usually to start a transaction, acquire the lock before reading decision-critical data, and then perform modifications in the same transaction. If the object was loaded beforehand, a refresh or a new persistence context may be needed after acquiring the lock, depending on the ORM.

## 12. Bulk Updates and Native SQL Can Desynchronize the Persistence Context

ORMs normally track entities via the identity map. However, some operations update many rows directly without going through each managed object.

JPQL bulk update example:

```java
entityManager.createQuery(
    "update Account a set a.status = :status where a.lastLogin < :cutoff")
    .setParameter("status", AccountStatus.INACTIVE)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

A bulk update acts directly on the database. `Account` entities already loaded earlier in the persistence context may still hold their old `status`. JPA bulk updates do not automatically synchronize managed entities with update results; they also bypass certain per-entity semantics like dirty checking and normal callbacks. Applications typically need to `clear` or refresh affected entities after flushing changes that should be preserved.

Similarly, native SQL or stored procedures can alter data without the ORM knowing. After executing native DML, identify which entities in the context may have become stale and refresh/clear the appropriate scope.

### 12.1. SQLAlchemy bulk DML

SQLAlchemy provides session synchronization strategies for ORM-enabled bulk `UPDATE`/`DELETE`, such as `synchronize_session` with appropriate options. Yet raw SQL or operations outside the session may not synchronize the identity map. Choose a synchronization strategy or expire/refresh the session after DML.

### 12.2. EF Core ExecuteUpdate/ExecuteDelete

`ExecuteUpdate` and `ExecuteDelete` perform DML directly in the database without loading and updating each tracked entity like `SaveChanges`. Already-tracked entities can still hold old values. You can use `Reload`, create a new `DbContext`, or avoid mixing bulk DML with entity tracking in the same flow without a synchronization step.

## 13. First-Level Cache and Second-Level Cache

ORMs can have multiple caching layers:

- **First-level cache:** cache tied to the session/persistence context. It usually exists by default and maintains the identity map.
- **Second-level cache:** cache shared across multiple sessions/contexts, typically provided by Hibernate or the provider.
- **Query cache:** stores identifier results or query results according to ORM/provider mechanisms.
- **Application cache:** cache built by the application itself, such as Redis or local memory.

The first-level cache is the most common source of stale objects within a long transaction. The second-level/query cache can cause even new sessions to read stale data if cache invalidation or cache concurrency strategies are unsuitable.

### 13.1. A second-level cache is not an independent source of truth

If a transaction updates a row through the ORM, the provider can update or invalidate the cache per configuration. But if data changes via direct SQL, another application, or an external system, the cache may never receive an invalidation signal.

Common caching strategies carry trade-offs:

- Read-only cache suits data that truly never changes.
- Read-write or nonstrict-read-write have specific synchronization rules and consistency levels.
- Transactional cache requires provider support for proper transaction coordination.
- Query cache can rely on timestamp/region invalidation and does not necessarily store the full latest object.

Do not enable second-level caching for frequently changing data without understanding invalidation, eviction, and transaction semantics. For data requiring strong correctness, reading directly from the database or using a cache with an explicit version/invalidation protocol may be more suitable.

### 13.2. External writers can make ORM caches stale

If a batch job updates a table directly, the ORM does not necessarily know which cache entries to evict. Choose one of these approaches:

- After a batch update, emit an invalidation event for affected caches.
- Evict the entity/region/query cache using the provider's API.
- Use a short TTL if business requirements tolerate bounded staleness.
- Do not cache entities with strict latest-read requirements.
- Route all write paths through a unified service or event-emitting protocol.

A TTL only bounds how stale data can get; it does not guarantee immediately consistent reads.

## 14. Persistence Context Lifecycle Affects Freshness

The longer a persistence context lives, the higher the chance it retains stale objects. Some applications inadvertently keep an `EntityManager`, Hibernate `Session`, SQLAlchemy `Session`, or EF `DbContext` alive beyond the scope of a single unit of work.

Generally useful principles:

- Use a short-lived persistence context per request or appropriate business transaction.
- Do not hold managed entities in singletons or application caches across multiple requests.
- Do not use a `DbContext` or ORM session as a thread-safe object shared across multiple threads.
- Do not store managed entities in a web session and reuse them after the transaction has ended.
- Pass IDs or DTOs across layers instead of keeping managed entities around for too long.
- When fresh data is needed, open an appropriate context/transaction rather than reusing an old context of unknown state.

A detached entity can be held in the application, but it does not automatically update when the database changes. Detached objects can also become stale; detaching only stops the ORM from managing them, without making the data inside the object fresher.

## 15. Entity Graphs and Relationships Can Go Stale Separately

A parent object may have been loaded together with a collection or child relationship. Another transaction may add, delete, or modify child rows. In that case, the collection inside the parent object may still hold the old list.

For instance, T1 loads `Order#500` and its `items` collection. T2 adds a new `OrderItem` and commits. T1 still holds the previously loaded collection; accessing `order.getItems()` may return the old list if the collection was already initialized.

Refreshing a parent entity does not necessarily refresh every collection/association across all ORMs. JPA can use `refresh` with appropriate cascades; Hibernate has specific rules for collections; SQLAlchemy can expire relationship attributes; EF Core requires reloading navigations or re-querying in a new context.

When relational data changes outside the context, identify exactly which part is stale:

- Scalar fields of the parent entity.
- One-to-many collections.
- Many-to-one references.
- Join tables or association entities.
- Projections/DTOs constructed from multiple tables.

Do not assume a single refresh on the root object will automatically synchronize all child objects and collections already in memory.

## 16. DTOs/Projections and Data Copied Out of the ORM

When an ORM returns a DTO or projection, the data has usually been copied into an object no longer managed by the identity map as an entity. A DTO does not automatically update when another transaction commits.

Example:

```java
AccountSummary summary = entityManager.createQuery(
    "select new com.example.AccountSummary(a.id, a.balance) " +
    "from Account a where a.id = :id", AccountSummary.class)
    .setParameter("id", 42L)
    .getSingleResult();
```

`summary` is a snapshot of the data at query time. If another transaction updates the balance, the existing DTO still holds the old value. To update the DTO, the application must re-query or rebuild the projection.

This is normal behavior. A DTO has no synchronized lifecycle with the database; do not expect an object already sent to a frontend or stored in a cache to mutate on its own when the database commits.

## 17. How to Choose a Data Refresh Operation

No single API fits all scenarios. Choose based on the goal and transaction state:

| Goal | JPA/Hibernate | SQLAlchemy | EF Core |
|---|---|---|---|
| Reload a managed entity | `EntityManager.refresh(entity)` / Hibernate refresh | `Session.refresh(obj)` | `Entry(entity).Reload()` |
| Mark data to be reloaded on access | No standard JPA API equivalent to `expire` | `Session.expire(obj)` / `expire_all()` | Typically reload or query with a new context |
| Remove an entity from the identity map | `detach`, Hibernate `evict` | `expunge` | Detach tracking state |
| Remove all entities from the context | `clear` | `expunge_all` | Create a new `DbContext` or detach per scope |
| Avoid tracking for read results | DTO/projection; appropriate read-only query | `populate_existing`/Core query or dedicated session as needed | `AsNoTracking()` |
| Start a new read scope | New transaction/persistence context | Appropriate transaction/session | Appropriate transaction/DbContext |

API names are framework-level hints; check your actual version and configuration. What matters is that the operation addresses the right layer causing staleness: identity map, transaction snapshot, second-level cache, or DTO/application cache.

## 18. Diagnostic Process for Stale Objects After Another Transaction Commits

When the application reads a stale value even though another transaction committed, check in order:

1. **Is the object managed?** Identify which `EntityManager`/`Session`/`DbContext` loaded it and whether that context is still alive.
2. **Is there an identity map hit?** Check whether the ORM returned the old instance instead of reloading from the database.
3. **Did the query actually emit SQL?** Enable SQL logging or tracing in an appropriate environment to confirm whether the ORM sent a query.
4. **What isolation level is the transaction using?** A fixed snapshot may not see new commits within the same transaction.
5. **Is there a second-level/query/application cache?** Identify the source of returned data and its invalidation mechanism.
6. **Was the data loaded as an entity, collection, or DTO?** Each has a different refresh mechanism.
7. **Was there bulk/native DML outside the ORM?** Those operations can desynchronize the persistence context.
8. **Does the object have unflushed dirty state?** Refresh/clear can lose local changes.
9. **Is there a version/concurrency token?** Determine whether external writes update the token.
10. **What degree of freshness is required?** Display data may tolerate eventual consistency, whereas balances/inventory usually need tighter conflict control.

SQL logging shows whether the ORM queried; it does not by itself prove the query saw a new version. Correlate logs with the transaction timeline, isolation level, and cache state.

## 19. Designing Applications to Limit Stale Objects

### 19.1. Keep persistence contexts short-lived

A short context prevents managed objects from surviving across too many changes from other transactions. In web applications, one request or one unit of work is usually a sensible scope, though not every request requires opening transactions identically.

### 19.2. Use DTOs for read data passed across layers

DTOs make clear that data was captured at query time and avoid leaking managed entities beyond the ORM lifecycle. When fresh data is needed, re-query the DTO by ID or criteria.

### 19.3. Use a version column for concurrent updates

For data where overwriting someone else's changes is unacceptable, configure optimistic locking. When the version changes, the older transaction must handle the conflict instead of silently overwriting.

### 19.4. Use pessimistic locks for hot resources

If contention is frequent and a transaction needs update authority before making a decision, acquire a lock inside a short transaction. Never hold locks while doing work outside the database.

### 19.5. Synchronize after bulk/native updates

After bulk DML, stored procedures, or direct SQL, refresh/expire/clear potentially affected entities. When many entities or complex relationships are involved, starting a new context is often clearer and safer than trying to refresh scattered objects one by one.

### 19.6. Align cache policy with consistency requirements

Do not cache frequently changing data without clear invalidation. For data that must be immediately fresh, read from the database in an appropriate transaction or use a cache with controlled version/event invalidation.

## 20. Complete Example: Detecting Conflicts with @Version

Suppose an application lets users edit account details. T1 loads the entity at version 5 and renders a form. While the user edits, another request updates the same row to version 6.

When the old form is submitted, the application must not overwrite the newer data without checking. An entity with `@Version` helps the provider detect this:

```java
@Entity
public class Account {
    @Id
    private Long id;

    private String displayName;

    private BigDecimal balance;

    @Version
    private long version;
}
```

The request can send back the version the user saw. When processing, the application loads the current entity and verifies the matching version, or uses a conditional update so the DBMS writes only if the version has not changed:

```sql
UPDATE account
SET display_name = :display_name,
    version = version + 1
WHERE account_id = :id
  AND version = :expected_version;
```

If the row count is 0, the data changed after the form was loaded. The application can return a conflict, show the new changes for the user to merge, or ask for re-confirmation. Do not automatically retry with the same stale payload if doing so could overwrite another user's newer decision.

## 21. Common Misconceptions

- **Calling `find` again guarantees reading fresh data.** Within the same persistence context, the ORM may return the managed instance.
- **If an ORM query issues new SQL, the object will be overwritten.** Resulting entities may still be bound to the old instance; refresh/expire is needed per ORM rules.
- **Refresh always sees the latest commit.** Snapshot isolation can make the current transaction still see an older version.
- **Detach makes the object fresh.** Detaching only stops tracking; the data inside the object remains the previously loaded values.
- **Clear is always safe.** Unflushed dirty entities can lose changes when detached.
- **Pessimistic lock refreshes the object automatically.** Locks coordinate the database; objects in memory still must be loaded/refreshed at the right time.
- **Bulk update synchronizes all tracked entities.** Many ORMs do not automatically update the persistence context after bulk/native DML.
- **A version column detects every change from every source.** Write paths outside the ORM must update the concurrency token for detection to work.
- **Second-level cache is always invalidated when SQL runs outside the ORM.** The cache provider may be unaware of those changes.
- **DTOs update automatically with the database.** DTOs are copied data and require re-querying for fresh values.

## 22. Key Takeaways

- ORMs keep objects in an identity map/persistence context to preserve identity and track changes; objects can become stale after another transaction commits.
- Within the same persistence context, `find` or tracking queries may return the old instance instead of refreshing all fields.
- `refresh`, `expire`, `reload`, `detach`, `clear`, and a new context solve different needs; choose APIs per your ORM.
- Refresh is still governed by the isolation level. With a fixed snapshot, ending the transaction and starting a new one may be required to see new commits.
- Stale objects can cause lost updates if the application writes back values computed from old data.
- Optimistic locking via a version column detects concurrent modifications; every write path must update the version.
- Pessimistic locking fits when locking a resource before reading/modifying is required, but it increases blocking and demands short transactions.
- Bulk/native DML and external writers can desynchronize the persistence context or second-level cache.
- Entity collections, DTOs, and application caches can go stale independently of the root entity.
- Inspect context lifecycle, SQL logs, isolation level, caches, and version tokens to pinpoint the exact source of stale data.

When another transaction has committed while an application object still holds old values, identify which layer is holding the data: identity map, transaction snapshot, second-level cache, or DTO/application cache. Then choose the appropriate refresh mechanism or start a new read scope. For write operations, combine optimistic/pessimistic concurrency control to prevent stale objects from silently overwriting committed changes.
