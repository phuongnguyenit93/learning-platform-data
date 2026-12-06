# Mapping a Version Attribute with @Version in JPA

In Jakarta Persistence (JPA) applications, two users or two processes can read and modify the same entity concurrently. If both rely on stale data, one side's change can overwrite the other's result without the application ever noticing. This is a form of **lost update** in a concurrent environment.

JPA supports **optimistic locking** by mapping a version attribute with the **`@Version`** annotation. The provider tracks the version value that was read and verifies it when writing changes. If the record was already modified earlier by another transaction, the write is no longer valid for the old version and may end with an **`OptimisticLockException`**.

Example:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {

    @Id
    private Long id;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public Long getId() {
        return id;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public Long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (quantity > availableQuantity) {
            throw new IllegalStateException(
                "Not enough inventory"
            );
        }

        availableQuantity -= quantity;
    }
}
```

Notably, the application **does not need to increment `version` manually inside the `reserve` method**. When an entity is managed by JPA and updated properly through the entity-level mechanism, the provider is responsible for using the version to detect conflicts.

This lesson belongs to the **Optimistic Locking** chapter of the *Data Persistence Relational Access ORM JPA* module, focusing on **mapping a version attribute with `@Version`**: annotation placement, suitable data types, check/increment mechanics, entity lifecycle, common mistakes, bulk DML, transactions, and testing.

> **Key takeaway:** `@Version` is a conflict-detection mechanism for JPA-managed entities; it is **not an exclusive row lock**, does not replace database transactions/constraints, and does not automatically protect direct SQL updates outside the versioned entity update mechanism.

---

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Explain why optimistic locking is needed when multiple transactions modify the same entity.
2. Place `@Version` properly on a persistent field/property and map it to a database column.
3. Choose an integer or timestamp version type appropriate for portability requirements.
4. Understand the **read version → compare on update → increment version** workflow.
5. Distinguish `@Version` from a regular `@Column`, pessimistic locking, and database constraints.
6. Recognize when JPA detects version conflicts at `flush`, `commit`, or related operations.
7. Handle `OptimisticLockException` and roll back/retry along proper transaction boundaries.
8. Understand what happens with detached entities, `merge`, `remove`, and managed entities.
9. Know that bulk JPQL/Criteria/native SQL **do not automatically apply full entity-level version handling**.
10. Design APIs/services with expected versions, tenant security, conflict handling, and concurrency tests.

---

## 2. Why do lost updates happen?

Suppose the database contains:

| id | sku | available_quantity | row_version |
|---:|---|---:|---:|
| 42 | BOOK-JPA | 10 | 7 |

Two concurrent transactions want to reserve product quantities:

- Transaction A needs 3 items.
- Transaction B needs 4 items.

If both read `availableQuantity = 10`:

```text
Time            Transaction A            Transaction B
----------------------------------------------------------------
T1              READ qty = 10, ver = 7
T2                                       READ qty = 10, ver = 7
T3              qty = 10 - 3 = 7
T4                                       qty = 10 - 4 = 6
T5              UPDATE qty = 7
T6                                       UPDATE qty = 6
----------------------------------------------------------------
Final result if B overwrites A: qty = 6
Expected if both reservations are accepted: qty = 3
```

**A's change was lost**: the database subtracted only 4 instead of both 3 and 4. In practice, flush ordering, locking, and isolation can alter the exact behavior, but this is a classic example of the risk when there is no mechanism to detect stale state.

### 2.1. Mechanism with @Version

With version 7, the provider can execute a conditional UPDATE equivalent to:

```sql
UPDATE inventory_item
SET
    available_quantity = ?,
    row_version = ?
WHERE
    id = ?
    AND row_version = ?;
```

If A updates successfully from version 7 to 8, B—still based on version 7—will no longer satisfy the version condition.

```text
Initially: qty = 10, version = 7

Transaction A:
  read (10, 7)
  reserve(3) -> qty = 7
  UPDATE ... WHERE id=42 AND row_version=7
  update succeeds
  database: qty = 7, version = 8

Transaction B:
  read (10, 7)
  reserve(4) -> qty = 6
  UPDATE ... WHERE id=42 AND row_version=7
  no row matches version=7
  optimistic conflict detected, rollback

If B retries in a new transaction:
  read (7, 8)
  reserve(4) -> qty = 3
  UPDATE ... WHERE id=42 AND row_version=8
  succeeds, database: qty = 3, version = 9
```

This is a **conflict-detection** mechanism, not a way to make both concurrent transactions succeed automatically. B must decide whether to retry, notify the user, or cancel the request according to business rules.

### 2.2. Optimistic locking is not a long-lived database row lock

`@Version` does not mean “reading a row locks the row until the end of the transaction.” When reading, multiple transactions can still see the same version. Conflicts are checked when the provider enforces version consistency for the corresponding write/lock operation.

The database may still use internal locks during the UPDATE itself to evaluate the predicate atomically. That does not turn JPA's optimistic locking model into a strategy that holds a pessimistic lock for the entire time a user views a form.

### 2.3. When is it suitable?

Optimistic locking is generally suitable when:

- Write conflicts are relatively rare.
- Reads outnumber writes.
- Users may edit a form over seconds or minutes.
- You do not want to hold database locks during user think time.
- There is a clear way to report or retry when data has changed.
- You want to protect entity state against stale writes across transactions.

If many writers continuously contend on the same row (hot counters, a single inventory bucket, job claim queues, etc.), optimistic conflicts can occur frequently; in that case, evaluate atomic updates, partitioning, database locking, or an alternative data model.

## 3. Which annotation is @Version?

The standard annotation is located in:

```java
import jakarta.persistence.Version;
```

Used on a persistent field:

```java
@Version
private Long version;
```

or a persistent property, when the entity uses property-based access.

The provider uses this attribute to store the **current version value** of the entity, supporting optimistic concurrency control checks and identifying which entity was modified by another transaction.

### 3.1. @Version is not itself a primary key

```java
@Id
private Long id;

@Version
private Long version;
```

The two annotations serve different purposes:

| Annotation | Role |
|---|---|
| `@Id` | Identifies the entity's identity |
| `@Version` | Tracks version state to detect concurrent modification |
| `@Column` | Describes the mapping to a database column |
| `@GeneratedValue` | Specifies the primary key generation strategy |
| `@Temporal` | Describes temporal precision for certain legacy Java date/calendar mappings, not version creation |

For instance, entity `InventoryItem#42` may progress through versions 7, 8, 9..., yet remains the **same persistent identity `id=42`**.

### 3.2. @Version is not a user revision code

Do not treat version as “number of times the user clicked Save” or “business-approved revision.” The provider may perform flush/check/increment according to the transaction lifecycle and mapping; version typically increments on managed entity updates, not necessarily matching the count of business events.

If the domain needs `approvedRevision`, `documentRevision`, or a customer-facing version code, create a separate business field. Do not mix it with the optimistic locking mechanism.

## 4. Mapping @Version to a database column

A common mapping:

```java
@Entity
@Table(name = "inventory_item")
public class InventoryItem {

    @Id
    @Column(name = "id")
    private Long id;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }
}
```

Illustrative schema:

```sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    available_quantity INTEGER NOT NULL,
    row_version BIGINT NOT NULL
);
```

The name `row_version` is chosen to avoid confusion with application versions, product versions, or an existing `version` keyword/column. Projects are not required to use this exact column name.

### 4.1. What does @Column(nullable=false) mean?

`nullable = false` expresses that the version column should not contain SQL NULL for stored rows. This is a useful constraint:

- Avoids ambiguous version state in the database.
- Aligns with version equality checking.
- Keeps schema migrations and legacy data normalized.

However, `@Column(nullable = false)` **is not a schema migration tool** in all environments. If the existing database contains NULLs, you must write a migration and backfill data before enabling `NOT NULL`.

### 4.2. Should DEFAULT 0 be set?

Some schemas specify:

```sql
row_version BIGINT NOT NULL DEFAULT 0
```

for convenience with SQL operations outside JPA. However, do not assume a database DEFAULT will cooperate properly with every provider-generated INSERT and version initialization.

When an entity is persisted through JPA, the provider normally assigns the initial version value proactively. The exact starting value can depend on the provider, data type, and mapping strategy. **Do not hardcode “a new entity is always version 0” into business contracts without verifying your actual stack.**

### 4.3. Do not set insertable=false or updatable=false arbitrarily

Avoid:

```java
@Version
@Column(name = "row_version", updatable = false)
private Long version;
```

Version is a field **managed by the JPA provider** during normal updates. Marking the column non-updatable can conflict with version incrementing or cause unexpected provider-dependent behavior. Similarly, `insertable=false` should only be considered when there is a clearly supported and verified version initialization strategy.

For standard JPA version mappings, leave `insertable`/`updatable` at their defaults and let the provider manage them.

## 5. Which data types suit @Version?

JPA supports a core set of version types. When aiming for portable mappings across JPA providers, prefer common integer types:

| Java type | Characteristics | Notes |
|---|---|---|
| `int` / `Integer` | 32-bit integer version | Bounded; consider very long-lived rows |
| `long` / `Long` | 64-bit integer version | Usually the practical choice; wide range |
| `short` / `Short` | 16-bit version | Small range; rarely suited for frequently updated rows |
| `java.sql.Timestamp` | Timestamp-based version | Precision/resolution risks; stack-dependent |
| Other types such as some `java.time` types | Supported in specific specs/providers/versions | Check the spec and provider supported by the project |

The exact portable list must be checked against your project's **Jakarta Persistence specification version**; do not infer that a newer type supported by provider A is guaranteed to be supported identically by provider B.

### 5.1. Why is Long commonly chosen?

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

Advantages:

- Clear syntax and semantics.
- Avoids timestamp precision risks.
- Wider range than short/int.
- Compatible with integer columns across many databases.
- Easy to pass `expectedVersion` across service/DTO layers when needed.

**`Long` is a convenient choice**, not a domain mandate. If the project follows another standard, standardize across the entire persistence unit and database schema.

### 5.2. Why do timestamp versions require caution?

Suppose a version uses `Timestamp`:

```java
@Version
@Column(name = "row_version")
private java.sql.Timestamp version;
```

Some systems use timestamps to identify newer updates. However:

- Databases have differing timestamp precisions.
- JDBC drivers may round or truncate fractional seconds.
- Multiple updates can happen within the same resolution unit.
- Application and database clocks may differ.
- The provider dictates how timestamp versions are initialized and compared.

Therefore, when the primary goal is a **clear and durable optimistic locking counter**, numeric `Long` is usually simpler.

### 5.3. Do not make version an arbitrary String

```java
@Version
private String version;
```

This is not a standard portable choice. If the business needs a String-based ETag or revision token, build a separate API contract from an appropriate version/ID/hash rather than asking `@Version` to act as a String token.

### 5.4. Is numeric overflow a concern?

A `Short` field has a much smaller range than `Integer` and `Long`. On heavily updated rows, hitting the numeric limit becomes a real risk. Do not choose `Short` just to save two bytes while expecting reliable long-term version tracking.

## 6. How many @Version attributes can be declared?

In an entity class/hierarchy, the portable rule is **one version attribute** used for optimistic locking management.

Reasonable example:

```java
@MappedSuperclass
public abstract class VersionedEntity {

    @Version
    @Column(name = "row_version", nullable = false)
    protected Long version;

    public Long getVersion() {
        return version;
    }
}
```

Subclass entity:

```java
@Entity
@Table(name = "inventory_item")
public class InventoryItem extends VersionedEntity {

    @Id
    private Long id;

    @Column(name = "available_quantity")
    private int availableQuantity;

    protected InventoryItem() {
    }
}
```

Here `InventoryItem` inherits the version attribute from `@MappedSuperclass`.

### 6.1. Do not declare an extra @Version in a subclass

Avoid:

```java
@MappedSuperclass
class VersionedBase {
    @Version
    Long version;
}

@Entity
class SpecialItem extends VersionedBase {
    @Version
    Long secondaryVersion; // Not suitable for a standard hierarchy.
}
```

Two version attributes do not add safety. They make the mapping violate portable contracts and obscure which version the provider should use.

### 6.2. Version in the primary table

For portable JPA mappings, the version attribute should reside in the **entity's primary table**. Do not arbitrarily place the version column in a secondary table via `@Column(table = "...")` and expect every provider to handle it properly.

For instance, an entity with `@SecondaryTable` keeping its version in the main table is the simpler design:

```java
@Entity
@Table(name = "account")
@SecondaryTable(name = "account_profile")
public class Account {

    @Id
    private Long id;

    @Version
    @Column(name = "row_version")
    private Long version;

    @Column(table = "account_profile", name = "bio")
    private String biography;
}
```

Updating fields in a secondary table involves SQL/version handling details that must be verified per provider/mapping, while keeping the version attribute on the primary table preserves portability.

### 6.3. @Version inside @Embeddable?

Do not assume placing `@Version` inside an embeddable component is a standard portable design. Version should be declared as an appropriate persistent attribute on the entity or mapped superclass, following JPA-supported mapping structure.

## 7. Field access and property access: placing @Version properly

JPA has two primary access strategies.

**Field access** when mapping annotations such as `@Id` are placed on fields:

```java
@Entity
public class Item {

    @Id
    private Long id;

    @Version
    private Long version;

    protected Item() {
    }

    public Long getVersion() {
        return version;
    }
}
```

The provider interacts directly with persistent fields according to the access strategy.

**Property access** when mapping annotations are placed on getters:

```java
@Entity
@Access(AccessType.PROPERTY)
public class PropertyItem {

    private Long id;
    private Long version;

    protected PropertyItem() {
    }

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Version
    @Column(name = "row_version")
    public Long getVersion() {
        return version;
    }

    protected void setVersion(Long version) {
        this.version = version;
    }
}
```

The purpose is to illustrate property-based mapping; setter accessibility and how the provider invokes setters must align with the JPA/provider/runtime chosen by the application.

### 7.1. Avoid accidentally mixing annotations

Do not place `@Id` on a field and `@Version` on a getter **merely by oversight** without explicit access configuration. This can prevent the provider from recognizing the mapping as intended.

If mixed access is truly needed, use `@Access` intentionally and verify it. Keeping field or property access consistent within each entity hierarchy is easier to maintain.

### 7.2. The version getter may be public, but the setter should not be business API

This lesson discourages:

```java
public void setVersion(Long version) {
    this.version = version;
}
```

as a method freely called by services.

Even when a provider needs a setter for property access, it is a persistence-mapping detail. Business code **should not increment, decrement, or modify the version manually**. Restrict setter visibility as permitted by your provider/runtime or omit it from the public domain API.

## 8. Who is responsible for initializing and incrementing version?

When an entity uses `@Version`, **the JPA provider manages the version value** according to the persistence lifecycle.

A typical service:

```java
@Transactional
public void reserveStock(long itemId, int requestedQuantity) {
    InventoryItem item =
        entityManager.find(InventoryItem.class, itemId);

    if (item == null) {
        throw new IllegalArgumentException(
            "Inventory item not found"
        );
    }

    item.reserve(requestedQuantity);
}
```

Here `@Transactional` is from Spring or a corresponding transaction framework, **not a standard JPA annotation**. The code runs inside a write transaction with a valid persistence context.

After `reserve`:

1. The managed entity has the new `availableQuantity` in memory.
2. The provider detects dirty state on flush.
3. The provider performs the optimistic check/increment according to the mapping.
4. If the database version matches, the UPDATE is applied.
5. If it does not match, the provider reports an optimistic conflict under the corresponding contract.

### 8.1. Do not write version++ in setters or domain methods

Incorrect:

```java
public void reserve(int quantity) {
    availableQuantity -= quantity;
    version++; // Do not manage @Version manually.
}
```

The provider already manages the version. Incrementing it manually can skew the expected version value, causing wrong UPDATE conditions or unexpected conflicts.

### 8.2. Do not “reset version” on save

Incorrect:

```java
item.setVersion(0L);
entityManager.merge(item);
```

This is not how to force a stale detached copy to overwrite the database. It distorts the optimistic locking contract, and can cause errors or mask a design flaw.

### 8.3. Should constructors initialize version on creation?

Normally no:

```java
public InventoryItem(Long id, int quantity) {
    this.id = id;
    this.availableQuantity = quantity;
    // Do not assign version.
}
```

The provider manages the version when the entity is persisted. Some new/detached entity detection strategies rely on version state, so **do not manually assign a version as a trick to detect new entities**.

## 9. SQL the provider may generate

Suppose the existing row has:

```text
id = 42
available_quantity = 10
row_version = 7
```

Updating the managed entity may generate SQL equivalent to:

```sql
UPDATE inventory_item
SET
    available_quantity = 7,
    row_version = 8
WHERE
    id = 42
    AND row_version = 7;
```

This is **conceptual illustrative SQL**, not an exact SQL string a JPA provider is forced to emit verbatim. The provider may:

- Use parameter placeholders.
- Order columns differently.
- Include other persistent columns in SET.
- Use version expressions or driver-specific SQL.
- Split operations across secondary tables or inheritance tables.
- Perform checks at different flush/commit points.
- Use dialect-specific SQL techniques.

The core point is **ensuring a concurrent update that changed the version is not silently overwritten using the old entity version**.

### 9.1. When the database reports 1 row updated

If the ID+version condition matches and the database executes the UPDATE, the provider has sufficient information to consider the optimistic check successful at that step, subject to any other relevant checks.

### 9.2. When the database reports 0 rows updated

If the row no longer has version 7 or was deleted, the WHERE clause does not match. The provider can conclude the entity is stale and throw `OptimisticLockException`.

Do not rely on internal JDBC row counts inside the provider to build custom retry mechanics, because the provider translates them into JPA exceptions with clearer semantics.

### 9.3. When the row exists but the new value equals the old value

If the managed entity has no persistent changes, the provider may not issue an UPDATE, and the version does not need to increment merely because you called a getter or re-read the entity. In read-only transactions, do not assume every transaction increments the version.

## 10. Timeline of two transactions updating an entity concurrently

A complete example:

```text
Database: Item#42 (quantity=10, version=7)

                Transaction A                   Transaction B
                ----------------               ----------------
T1              emA.find(42)
                -> quantity=10, version=7

T2                                              emB.find(42)
                                                -> quantity=10, version=7

T3              reserve(3)
                -> quantity=7 in emA

T4                                              reserve(4)
                                                -> quantity=6 in emB

T5              emA.flush()
                -> optimistic UPDATE succeeds
                -> version=8 managed by provider

T6              emA.commit()
                -> database has qty=7, version=8

T7                                              emB.flush() or commit()
                                                -> optimistic check fails
                                                -> OptimisticLockException

T8                                              rollback transaction B

T9                                              If business rules allow:
                                                open new transaction C,
                                                reload qty=7/version=8,
                                                evaluate reserve(4) again
```

**Note on isolation and timing:** Not every database/provider detects the conflict right at step T7; some may wait on a lock, raise a deadlock/timeout, or throw an exception at commit. Regardless of timing/technique differences, the application must treat a stale write as an outcome to handle, never assuming both A and B will succeed.

### 10.1. Optimistic locking detects conflicts; it does not auto-accumulate

If two people both edit a product name:

- A sets name = “JPA Handbook”.
- B sets name = “Jakarta Persistence Guide”.

With versioning, whichever updates first wins and the other gets a conflict. JPA **does not automatically merge both changes** into a single combined name.

If two stock additions are combinable from a business standpoint, the application must retry/recompute on the new state rather than blindly writing back the stale snapshot.

### 10.2. One entity version does not lock the whole database

`@Version` on Item#42 does not prevent Transaction B from modifying an independent row Item#43. It detects conflicts scoped to the persistent identity and corresponding version mapping.

For invariants spanning multiple rows, you need additional database constraints, isolation, locking, or aggregate design.

## 11. When is the version checked?

The provider can check the version at different times depending on the operation:

- When flushing a dirty managed entity.
- When transaction commit triggers a flush.
- During `merge` receiving a detached entity with a stale version, or later at flush/commit.
- When removing a versioned entity.
- When applying `LockModeType.OPTIMISTIC` or `OPTIMISTIC_FORCE_INCREMENT`.
- Under other provider/transaction synchronization checks.

Therefore, do not write code like:

```java
try {
    entityManager.merge(detached);
    // merge didn't throw => definitely no conflict.
} catch (OptimisticLockException ex) {
    // ...
}
```

while ignoring the possibility of the exception occurring **at flush or commit**.

### 11.1. flush is not commit

```java
entityManager.flush();
```

requests synchronizing pending changes to the database within the transaction. It can surface optimistic conflicts early, yet:

- A successful flush **does not guarantee** commit will succeed.
- The transaction may still roll back after flush.
- Other constraints/locks might not be fully finalized yet.
- Side effects outside the database are not automatically rolled back.

### 11.2. Do not send an email right after flush succeeds

Wrong business ordering:

```java
item.reserve(1);
entityManager.flush();
emailClient.sendConfirmation();
```

Another database operation might still force the transaction to roll back afterward. An email already sent cannot be undone.

For workflows involving notifications/payments/events, consider a transactional outbox or an appropriate after-commit mechanism with idempotency.

## 12. What is OptimisticLockException?

Standard JPA exception:

```java
import jakarta.persistence.OptimisticLockException;
```

It signals that an optimistic locking operation could not complete due to a conflict under the provider/transaction contract.

### 12.1. Do not catch and carry on as if nothing happened

Avoid:

```java
try {
    entityManager.flush();
} catch (OptimisticLockException ex) {
    log.warn("Conflict", ex);
    // Continue writing in the same transaction as if it succeeded.
}
```

When the provider signals an optimistic conflict, the transaction may be marked **rollback-only**. Even if the exception is caught, continuing to work in that persistence context/transaction may be invalid.

Standard handling:

1. Allow the current transaction to roll back.
2. Do not reuse stale managed state for subsequent writes.
3. If retrying is justified, open a new transaction/persistence context.
4. Read the appropriate latest state.
5. Re-run **the business decision**, not just replay old SQL/state.
6. Bound the retry count and monitor conflicts.

### 12.2. Do not conflate optimistic conflicts with all DB errors

An `OptimisticLockException` is distinct from:

- UNIQUE constraint violations.
- Foreign key constraint failures.
- Connection timeouts.
- Deadlocks / lock timeouts.
- SQL syntax errors.
- Transaction manager misconfigurations.

Those errors can also cause a transaction to fail, yet **not all of them mean stale version**. Retry policies must classify errors accurately, rather than unconditionally retrying every `PersistenceException`.

### 12.3. Exceptions can occur at Spring's transaction boundary

With Spring:

```java
@Transactional
public void updateStock(...) {
    InventoryItem item = em.find(...);
    item.reserve(...);
    // May not flush here yet.
}
```

Once the method body finishes, the transaction interceptor still must commit. An optimistic conflict can surface **during transaction completion**, before the caller receives final success.

Hence services/controllers must not treat “the method body returned” as proof that the commit succeeded.

## 13. Modifying a managed entity: how @Version applies naturally

A practical service:

```java
@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserve(long itemId, int requestedQuantity) {
        InventoryItem item =
            em.find(InventoryItem.class, itemId);

        if (item == null) {
            throw new ItemNotFoundException(itemId);
        }

        item.reserve(requestedQuantity);

        // Do not call item.setVersion(...).
        // Dirty checking and optimistic version handling
        // are performed by JPA on flush/commit.
    }
}
```

The code above uses Spring (`@Service`, `@Transactional`, `@PersistenceContext`) alongside JPA. `ItemNotFoundException` is an illustrative business exception defined by the project.

When an entity is managed in a write transaction, changes to persistent fields are detected by JPA dirty checking.

### 13.1. Do you need to call em.merge(item)?

If `item` was returned by `em.find` in the same persistence context and remains managed, you normally **do not need**:

```java
em.merge(item);
```

for JPA to recognize changes. The entity is already managed; the provider tracks its state.

Unnecessary `merge` calls can make code harder to follow, especially when mixing managed and detached objects.

### 13.2. Do you need to call em.flush() manually?

Not required in every use case. JPA normally flushes according to the transaction lifecycle when needed. However, if a service needs to surface constraint/version conflicts before another database step, it can flush at a deliberate point.

Still, `flush` is not `commit`; do not use it as proof of business completion.

### 13.3. What if no field is changed?

`em.find` purely for reading:

```java
InventoryItem item = em.find(InventoryItem.class, itemId);
System.out.println(item.getAvailableQuantity());
```

does not increment `@Version`. Optimistic locking can be used to verify reads via a `LockMode`, yet the annotation does not turn every SELECT into an UPDATE.

## 14. Detached entities and merge: version travels with stale data

An entity can become **detached** after the EntityManager closes:

```java
InventoryItem detached;

EntityManager em1 = emf.createEntityManager();
try {
    detached = em1.find(InventoryItem.class, 42L);
} finally {
    em1.close();
}
```

`detached` retains the ID, `availableQuantity`, and version from the read.

Suppose:

```text
detached.version = 7
database.version = 8
```

because another transaction updated the row.

If the application brings `detached` into another transaction:

```java
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx = em2.getTransaction();

tx.begin();
try {
    InventoryItem managedCopy = em2.merge(detached);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em2.close();
}
```

JPA must protect versioned state under the optimistic locking contract. When the version is stale, `merge`, flush, or commit can lead to an optimistic conflict.

### 14.1. merge returns the managed instance

Note:

```java
InventoryItem managedCopy = em.merge(detached);
```

`managedCopy` is the managed instance returned; `detached` does not turn into a managed object itself.

Continuing to modify `detached` afterward expecting JPA to track it is a lifecycle misunderstanding.

### 14.2. Do not “clear version” on a DTO and merge as a new entity

If a request DTO lacks a version and code builds an entity with an old ID and null version before calling `merge`, you have lost the information needed to express the expected version. New/detached detection can vary across providers and may even cause unexpected INSERTs or exceptions.

A better API approach is accepting a DTO with ID/`expectedVersion`, **loading the managed entity**, and applying updates under a clear concurrency policy.

### 14.3. Detached entities do not make versions useless

On the contrary, this is a major benefit of versioning: detached entities can carry a logical revision/concurrency token from read time and help detect that the database changed before applying stale data.

## 15. Designing update DTOs with expectedVersion

A product edit API may return:

```json
{
  "id": 42,
  "sku": "BOOK-JPA",
  "availableQuantity": 10,
  "version": 7
}
```

When the client sends an update command, it can include:

```json
{
  "id": 42,
  "requestedQuantity": 3,
  "expectedVersion": 7
}
```

Java DTOs:

```java
public record ReserveStockRequest(
    Long itemId,
    int requestedQuantity,
    Long expectedVersion
) { }
```

In the service:

```java
@Transactional
public void reserve(ReserveStockRequest request) {
    InventoryItem item =
        em.find(InventoryItem.class, request.itemId());

    if (item == null) {
        throw new ItemNotFoundException(request.itemId());
    }

    if (!Objects.equals(
            item.getVersion(),
            request.expectedVersion())) {
        throw new VersionConflictException(
            "Inventory changed since the client read it"
        );
    }

    item.reserve(request.requestedQuantity());

    // @Version remains the line of defense at flush/commit.
}
```

Requires adding `import java.util.Objects;`. `VersionConflictException` is a domain exception defined by the project.

### 15.1. Why is checking version in Java alone not enough?

This can happen:

```text
Service A: load version=7
Service A: check expectedVersion=7 -> true
Service B: update version=8 and commit
Service A: reserve(...)
Service A: flush -> conflict
```

Checking early yields friendly business messages, yet **does not replace the atomic optimistic check on write**. `@Version` is still required to catch changes occurring between the check and flush.

### 15.2. Distinguish concurrency tokens from untrusted input

A client can submit a tampered `expectedVersion`. It is only an **expected condition**: the server must verify against trusted state and authorization. Never treat a client-sent version as proof of item ownership or tenant membership.

### 15.3. Never omit authorization from queries/updates

In a multi-tenant application, the service must ensure the item belongs to an authorized tenant. `@Version` only resolves entity state conflicts; **it does not verify access permissions**.

## 16. REST API: 409 Conflict, 412 Precondition Failed, and ETag

When a client sends a stale version:

- You can return **409 Conflict** when the API models a business conflict.
- You can use **ETag/If-Match** per HTTP conditional requests and return **412 Precondition Failed** when the precondition fails.

Conceptual example:

```http
GET /inventory/items/42

HTTP/1.1 200 OK
ETag: "item-42-v7"

{
  "id": 42,
  "availableQuantity": 10
}
```

Client updates:

```http
PATCH /inventory/items/42
If-Match: "item-42-v7"

{
  "reserveQuantity": 3
}
```

If the DB already moved to version 8, the server must not apply the patch as an unconditional update based on version 7.

### 16.1. ETag is not identical to JPA version

ETag is an HTTP contract; JPA `@Version` is a persistence concurrency token. You can construct an ETag from version and identity, but you must clarify:

- Which **representation** does the ETag describe?
- Does it include association data?
- Does encoding leak internal details?
- Are strong/weak ETag semantics handled per HTTP standards?
- Is it consistent with caching and serialization?

Never promise that simply adding `@Version` automatically gives every REST endpoint a valid ETag.

### 16.2. Idempotency is still needed for side effects

An inventory reservation request may be retried after a timeout. If the first request committed yet the response was lost, a retry lacking an idempotency key could reserve a second time against the **new version**.

`@Version` does not automatically provide “exactly-once processing” for an entire workflow. Use idempotency keys, unique business constraints, events/outbox, or another synchronization mechanism when business rules demand it.

## 17. @Version and EntityManager.remove

For a versioned entity, deleting a managed entity must also respect optimistic consistency.

```java
@Transactional
public void deleteItem(long id) {
    InventoryItem item = em.find(InventoryItem.class, id);

    if (item == null) {
        return;
    }

    em.remove(item);
}
```

If another transaction modified or deleted the row after `item` was read, the provider must handle stale state per the optimistic locking contract when executing the corresponding remove/flush/commit.

Illustrative DELETE:

```sql
DELETE FROM inventory_item
WHERE id = ?
  AND row_version = ?;
```

The provider is not required to generate this exact SQL in all mappings; the point is not silently deleting a changed version when optimistic removal applies.

### 17.1. Do not equate remove with bulk DELETE

```java
em.remove(item);
```

differs from:

```java
em.createQuery(
    "delete from InventoryItem i where i.id = :id"
)
.setParameter("id", id)
.executeUpdate();
```

Bulk JPQL DELETE does not automatically perform per-entity optimistic version checking, callbacks, or cascades like removing individual managed entities. If a bulk DELETE needs a version condition, write it explicitly.

## 18. @Version and LockModeType.OPTIMISTIC

Beyond automatically protecting versioned entity updates, JPA lets you request an optimistic lock explicitly.

Example:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.OPTIMISTIC
);
```

or:

```java
em.lock(item, LockModeType.OPTIMISTIC);
```

The goal is to require optimistic version verification per lock mode when working with an entity, even if the transaction does not directly modify any persistent field on that entity.

### 18.1. Why need an optimistic lock when only reading?

Suppose a transaction:

1. Reads an Order.
2. Reads several other entities to evaluate permissions/rules.
3. Writes an aggregate summary record depending on the Order's state.
4. Wants to detect if another transaction changed the Order in the meantime.

An optimistic lock on Order can verify the version did not change under JPA's lock mode contract inside a suitable transaction.

Still, consider the **scope of the invariant**: if the outcome also depends on other rows/aggregates that are not version-checked, locking a single Order does not protect all related data automatically.

### 18.2. When is the lock checked?

Calling `lock`/`find` with an optimistic lock mode may perform the check at call time, flush, or commit depending on the provider/contract. Do not assert that calling `em.lock(item, OPTIMISTIC)` immediately fires an SQL update on that line.

### 18.3. A transaction is an important requirement

Lock modes require an appropriate active transaction context. Calling optimistic locks outside a valid transaction may throw `TransactionRequiredException` depending on the API/operation.

Do not treat `LockModeType.OPTIMISTIC` as a variant of a “lightweight SELECT” callable arbitrarily outside a transaction.

## 19. OPTIMISTIC_FORCE_INCREMENT: requesting a version increment

JPA also provides:

```java
LockModeType.OPTIMISTIC_FORCE_INCREMENT
```

An example:

```java
@Transactional
public void markOrderWorkflowChanged(long orderId) {
    SalesOrder order =
        em.find(SalesOrder.class, orderId);

    if (order == null) {
        throw new OrderNotFoundException(orderId);
    }

    em.lock(
        order,
        LockModeType.OPTIMISTIC_FORCE_INCREMENT
    );
}
```

The intent is to **require incrementing the version** of the locked entity, even when the application made no ordinary persistent-state change on that entity.

### 19.1. When is it useful?

- Needing to mark an aggregate root as changed under the concurrency contract.
- Needing to detect concurrent modifications on a primary entity when the workflow touches other data.
- Forcing an entity version to advance with the transaction.

However, `OPTIMISTIC_FORCE_INCREMENT` does not solve every invariant across a large aggregate if members are modified outside the designed transaction/locking rules.

### 19.2. “Force increment” does not mean immediate update

The provider can defer the version increment until flush/commit. Do not inspect `item.getVersion()` right after calling `lock` to claim the database version already incremented and committed.

### 19.3. When should you avoid overusing it?

If you merely need to read a list of 100,000 entities, force-incrementing all of them creates unnecessary writes and contended versions. It is not a read-performance optimization tool.

### 19.4. Pessimistic locks remain another option

Modes like `PESSIMISTIC_READ` and `PESSIMISTIC_WRITE` have different semantics tied to database locking. They can fit high-contention workloads, though with their own lock contention, deadlock, and timeout costs.

`@Version` and optimistic lock modes do not replace database constraints or pessimistic locking when a workflow requires them.

## 20. Bulk JPQL UPDATE does not automatically increment @Version

One of the most important pitfalls:

```java
int affected = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = :newQuantity
    where i.id = :id
    """
)
.setParameter("newQuantity", 5)
.setParameter("id", 42L)
.executeUpdate();
```

This is a **bulk JPQL UPDATE**, not managed entity dirty checking. This statement:

- Does not load `InventoryItem` into the persistence context.
- Does not automatically perform optimistic version checks like entity-level updates.
- Does not automatically increment `@Version` under managed entity version management.
- Does not automatically fire all entity-level callbacks/validations as per-entity edits do.
- Can leave already-managed instances in the persistence context in a stale state.

Just because an entity has `@Version` **does not mean every UPDATE against its table protects the version**.

### 20.1. Conditional bulk update pattern with numeric version

If you choose a bulk UPDATE and want to enforce expected version:

```java
int affected = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = :newQuantity,
        i.version = i.version + 1
    where i.id = :id
      and i.version = :expectedVersion
    """
)
.setParameter("newQuantity", newQuantity)
.setParameter("id", itemId)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();
```

This is a **manual compare-and-update**:

- `WHERE i.version = :expectedVersion` checks the expected state.
- `SET i.version = i.version + 1` increments the version using a numeric expression.
- `affected == 1` typically indicates one matching target entity was bulk-updated.
- `affected == 0` can mean a stale version or non-existence, not automatically an “optimistic exception.”
- If `id` is expected to be a primary key, `affected > 1` indicates a serious scope/mapping/invariant issue to address.

### 20.2. Do not assume count 0 automatically throws OptimisticLockException

In bulk DML, a non-matching query normally returns 0:

```java
if (affected == 0) {
    throw new VersionConflictException(
        "Item is missing or its version changed"
    );
}
```

`VersionConflictException` is a project-defined domain exception. JPA is not required to throw `OptimisticLockException` simply because a conditional bulk update returned 0.

### 20.3. When does manual version incrementing fall short?

The expression `i.version + 1` suits numeric versions where the provider/database supports that arithmetic. It is **not** a general solution for timestamp versions or all provider-specific version strategies.

It also does not automatically apply:

- Entity-level lifecycle callbacks.
- JPA cascading.
- Per-entity Bean Validation.
- Domain methods/invariants that cannot be expressed in SQL.
- Synchronization of previously loaded managed entities.

### 20.4. Do not check version while forgetting to increment it

Flawed intent:

```jpql
update InventoryItem i
set i.availableQuantity = :quantity
where i.id = :id and i.version = :expected
```

If the query succeeds **without incrementing version**, a subsequent transaction can still use the same old `expectedVersion` and overwrite state. With a manual bulk version strategy, you typically need both **comparing and updating the token**.

## 21. Native SQL UPDATE also needs explicit version handling

Example:

```sql
UPDATE inventory_item
SET available_quantity = ?
WHERE id = ?;
```

If executed directly via JDBC or a native query, the statement is unaware of `@Version` on the entity and does not automatically enforce JPA-managed entity version updating.

An intentional SQL statement:

```sql
UPDATE inventory_item
SET
    available_quantity = ?,
    row_version = row_version + 1
WHERE
    id = ?
    AND row_version = ?;
```

Invoked from JPA:

```java
int affected = em.createNativeQuery(
    """
    UPDATE inventory_item
    SET
        available_quantity = ?1,
        row_version = row_version + 1
    WHERE
        id = ?2
        AND row_version = ?3
    """
)
.setParameter(1, newQuantity)
.setParameter(2, itemId)
.setParameter(3, expectedVersion)
.executeUpdate();
```

### 21.1. Native SQL does not understand domain invariants

A query setting `availableQuantity=-5` can succeed if the database lacks constraints and the query omits quantity checks. The `reserve` domain method earlier had validation, whereas native SQL bypasses that method.

You can embed predicates into SQL when appropriate, such as:

```sql
UPDATE inventory_item
SET
    available_quantity = available_quantity - ?,
    row_version = row_version + 1
WHERE
    id = ?
    AND available_quantity >= ?
    AND row_version = ?;
```

This is a predicate-based **atomic conditional decrement**, preventing negative inventory under concurrent transactions if database SQL and isolation/constraints align.

However, a count of 0 here can result from:

- Insufficient inventory.
- Version mismatch.
- Non-existent item.
- Wrong tenant/scope.
- Other unmatched predicates.

Design responses/retries according to business rules.

### 21.2. Do not let native SQL break a managed entity's version

If an `InventoryItem` is already loaded in the persistence context, a native UPDATE can move the database version from 7 to 8 while the Java object still holds 7.

Subsequent dirty checking on that same managed instance can trigger optimistic failures or stale data. When mixing native DML with entity operations:

- Define clear transaction boundaries.
- Flush pending JPA changes before native updates when needed.
- Consider `refresh`/`clear` or a fresh persistence context.
- Do not continue operating on stale managed instances as if they were fresh.
- Test second-level cache/query cache if enabled.

### 21.3. Do not use a DB trigger to “secretly” increment version without design

A DB trigger that auto-increments `row_version` on UPDATE can clash with a JPA provider also incrementing version, causing double increments or mismatched snapshots.

If a project selects database-generated versions, it must use a **provider-supported mapping/strategy** to receive generated values and perform optimistic checks, backed by integration tests. Do not combine a trigger with default `@Version` and assume they cooperate automatically.

## 22. CriteriaUpdate also bypasses entity-level version management

JPA Criteria API provides bulk updates:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<InventoryItem> update =
    cb.createCriteriaUpdate(InventoryItem.class);

Root<InventoryItem> root =
    update.from(InventoryItem.class);

update.set(
    root.get("availableQuantity"),
    newQuantity
);

update.where(
    cb.equal(root.get("id"), itemId)
);

int affected = em.createQuery(update).executeUpdate();
```

Like JPQL bulk updates, it does not automatically turn into a loop of managed entity updates.

### 22.1. When CriteriaUpdate needs an optimistic check

You can build a version predicate:

```java
update.where(
    cb.equal(root.get("id"), itemId),
    cb.equal(root.get("version"), expectedVersion)
);
```

And you must include an appropriate numeric version increment. If `Criteria` `set` with an increment expression becomes complex or less portable in your provider, choose an explicit JPQL bulk query or managed entity update.

**Do not apply the strategy halfway:** adding only a WHERE version check without advancing the version after the update fails to produce a new token to guard the next write.

## 23. Stale persistence context after bulk DML

Suppose:

```java
InventoryItem item = em.find(InventoryItem.class, 42L);

Long beforeVersion = item.getVersion();

int affected = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = 5,
        i.version = i.version + 1
    where i.id = :id
    """
)
.setParameter("id", 42L)
.executeUpdate();

Long afterVersion = item.getVersion();
```

Do not assume `afterVersion` incremented. Bulk UPDATE acts on the database; JPA **does not automatically synchronize existing managed instances** for every bulk change.

### 23.1. Reloading solutions

If you need to observe the new state:

```java
em.refresh(item);
```

in an appropriate context/transaction, or use:

```java
em.clear();
InventoryItem reloaded =
    em.find(InventoryItem.class, 42L);
```

However:

- `refresh` can overwrite unsynchronized local changes.
- `clear` detaches **all** managed entities.
- Calling `clear` before flushing can discard pending changes.
- Transaction isolation also affects visible data.
- With a second-level cache, native DML may need provider-specific invalidation policies.

### 23.2. Flush before bulk when pending changes exist

```java
em.flush();

int count = em.createQuery(
    "update InventoryItem i set i.availableQuantity = :qty"
)
.setParameter("qty", newQty)
.executeUpdate();

em.clear();
```

This ordering can fit certain batch workflows, but is not a pattern to copy blindly. A bulk UPDATE across **all items** without a WHERE clause can be a severe bug; the snippet above only illustrates the flush/bulk/clear order, not omitting scope predicates.

### 23.3. Consider separate transactions for bulk jobs

A batch job can execute a bulk UPDATE in a short persistence context, commit, and open a new context to read results. This lowers the risk of mixing stale managed entity state with direct DB writes, at the cost of handling concurrency across transactions.

## 24. Entity relationships and version increment scope

A common question:

> If Order has `@Version`, does editing an OrderLine automatically increment Order's version?

**There is no universal yes/no across all mappings.** It depends on:

- Which entity owns the relationship.
- Whether persistent state of Order changed or only OrderLine.
- Which side (owning/inverse) manages the relationship.
- The provider and versioning strategy.
- Whether `OPTIMISTIC_FORCE_INCREMENT` or a domain method modifying Order is used.

Example:

```java
@Entity
public class SalesOrder {

    @Id
    private Long id;

    @Version
    private Long version;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

`mappedBy = "order"` specifies that the collection on Order is the **inverse side** of the relationship. If only the `quantity` attribute on an `OrderLine` is modified independently, do not assume the parent Order's version will increment.

### 24.1. Aggregate roots are not automatically protected across the whole graph

A business aggregate may comprise Order and Lines, yet JPA versioning does not automatically protect multi-table changes the way a domain aggregate demands.

If business invariants span both Order and Lines, design explicitly:

- All changes to Lines go through the aggregate root/service.
- Check the root's version.
- When needed, force-increment the root or update a managed root field.
- Use database constraints/locking when invariants span multiple rows.
- Test contention between two transactions modifying children.

### 24.2. @Version on child entities

If `OrderLine` has its own `@Version`:

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY)
    private SalesOrder order;

    private int quantity;
}
```

it protects concurrency for the **`OrderLine` entity** via its own version. This does not mean every `OrderLine` update forces `Order.version` to increment.

### 24.3. Do not increment the root version via a manual setter

Avoid:

```java
order.setVersion(order.getVersion() + 1);
```

Instead, use the appropriate JPA lock mode or domain/mapping strategy to record aggregate root changes.

## 25. Optimistic locking does not replace unique constraints and foreign keys

`@Version` handles stale updates on an existing versioned entity. It does not replace:

- UNIQUE constraints for SKUs or order codes.
- FOREIGN KEY constraints to protect associations.
- CHECK constraints like `available_quantity >= 0`.
- NOT NULL constraints.
- Transaction isolation when reading/writing multiple rows.
- Authorization and tenant isolation.
- Idempotency for external events.
- Exactly-once processing in distributed systems.

### 25.1. Duplicate insert example

Two transactions both check that SKU `BOOK-JPA` “does not exist yet” and then INSERT two new products. `@Version` on each new row does not make the SKU unique.

The database must enforce:

```sql
CONSTRAINT uq_inventory_item_sku UNIQUE (sku)
```

or an appropriate unique index. For concurrent inserts, a unique constraint is the required protection layer.

### 25.2. Write skew when invariants span multiple rows

Suppose a business rule requires “at least one staff member on shift.” Two concurrent transactions read two different shift rows and each turns off one row. Per-row versions may detect no conflict **if neither writes to the same row**.

This is why **per-entity** optimistic versioning must not be equated with serializable isolation or protection of all cross-row invariants.

### 25.3. Is CHECK available_quantity >= 0 needed?

The `reserve` domain method checks quantity in Java. Yet if bulk/native SQL or another application writes to the DB, a suitable CHECK constraint provides an extra safety barrier.

Do not use `@Version` as an excuse to skip database constraints.

## 26. Comparing optimistic locking and pessimistic locking

| Criterion | Optimistic locking via `@Version` | Pessimistic locking |
|---|---|---|
| Idea | Detect stale writes via version | Request DB locking when accessing data |
| Holds long row lock on read-only access? | No, under optimistic semantics | Possible depending on lock mode/DB |
| Suited when | Rare concurrent writes to the same entity | High contention requiring blocking writers |
| Contention outcome | One side may get an optimistic conflict | One side may wait, time out, or deadlock |
| Retry behavior | Usually requires reload/re-evaluate state | May need retry on deadlock/timeout |
| Risk | Frequent conflicts under hot-row load | Lock contention, deadlocks, long transactions |
| Limitation | Does not protect cross-row invariants automatically | Does not fix all business/concurrency logic |
| Example API | `@Version`, `LockModeType.OPTIMISTIC` | `LockModeType.PESSIMISTIC_WRITE` |

Choose based on semantics and actual workload. No single technique is “best for every transaction.”

### 26.1. Do not conflate both exception types

Optimistic conflicts typically relate to `OptimisticLockException`. Pessimistic locks may raise `PessimisticLockException`, `LockTimeoutException`, or other exceptions depending on the situation.

Retry policies must classify exceptions accurately and inspect transaction status.

## 27. Retrying optimistic conflicts properly

A service-level retry approach can look like:

```text
Receive reserve(quantity) request
              |
              v
       Start new transaction
              |
              v
       Load latest InventoryItem
              |
              v
       Check quantity and business rules
              |
              v
       Perform reserve on managed entity
              |
              v
       Flush / commit
        /           \
    Success       Optimistic conflict
      |               |
      v               v
  Return result    Rollback
                      |
                      v
             Retry allowed by policy?
                /            \
              Yes            No
               |              |
               v              v
       New transaction    Report conflict
       + reload state
```

### 27.1. Do not retry inside a rollback-only transaction

Incorrect:

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    // Do not reuse the same old em/transaction to retry
    // by calling em.find then em.flush.
}
```

After a conflict, the transaction/persistence context may no longer be in a reliable state to proceed. Retries require a fresh transaction, usually created by an outer layer or retry framework.

### 27.2. Do not retry by writing back the old snapshot

If A and B both read 10:

```text
Old B: newQuantity = 6
```

after A updates `qty=7`, retrying B by hardcoding 6 still ignores A. You must **recompute**:

```text
new qty = 7
reserve(4) => 3
```

That is why proper retries re-run **business calculations** on fresh state rather than replaying stale entity state.

### 27.3. Bound retries

Do not retry indefinitely:

- High contention may not subside.
- It can saturate the database.
- It can increase API latency.
- It can violate SLAs.
- If the workflow has external side effects, retries can repeat external operations.

Consider a small retry limit with architecture-appropriate backoff/jitter. If it still fails, return a conflict or enqueue the request per policy.

### 27.4. For payments, do not blindly retry the whole workflow

If a transaction has already called a payment provider, never re-send a charge on every `OptimisticLockException` without an idempotency key and clear orchestration state.

Prefer writing transactional state/outbox records, decoupling external calls from long transactions, and using idempotent APIs.

## 28. A Spring service pattern with @Version

Example:

```java
@Service
public class InventoryReservationService {

    private final EntityManager em;

    public InventoryReservationService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void reserve(
            long itemId,
            String authorizedTenantId,
            int quantity
    ) {
        InventoryItem item =
            em.find(InventoryItem.class, itemId);

        if (item == null) {
            throw new ItemNotFoundException(itemId);
        }

        // Illustrative: real projects need a tenantId property
        // and verification that the item belongs to the allowed tenant.
        authorize(item, authorizedTenantId);

        item.reserve(quantity);

        // Do not call setVersion.
        // No merge needed while item is managed.
        // Transaction manager handles commit.
    }

    private void authorize(
            InventoryItem item,
            String authorizedTenantId
    ) {
        // Verify permissions/tenant per real security domain.
    }
}
```

In this example, `authorize` is a placeholder marking **where real security policy must be implemented**, not a production-ready template to copy verbatim. For multi-tenant entities, map `tenantId` with corresponding tenant queries/authorization.

### 28.1. Do not catch exceptions only inside the method expecting to catch all commit failures

A `@Transactional` method can return from its body before the transaction interceptor commits. Place retries at an **outer boundary** that observes the outcome of the entire transactional invocation, or in a retry service invoking the transactional method via a proxy or fresh `TransactionTemplate`.

### 28.2. Separating a single attempt from the retry coordinator

```text
ReservationController
       |
       v
ReservationCoordinator (retry policy)
       |
       v
ReservationAttemptService.reserveOnce(...)
       |  @Transactional
       v
EntityManager + @Version + commit
```

Benefit: each attempt has its own transaction, and the retry coordinator never mistakes flush success for commit success. In Spring, watch out for self-invocation bypassing `@Transactional` proxies if the retry loop and transactional method are poorly structured.

### 28.3. Spring exception translation

Spring Data JPA/Spring ORM can translate JPA/provider exceptions into the `DataAccessException` hierarchy, representing optimistic locking failures with Spring's corresponding exceptions. Do not base catch logic solely on a specific provider exception class if the application layer uses Spring exception translation.

Still, verify the transaction and exception contract of your actual framework/version; do not catch every `DataAccessException` to retry.

## 29. Initial versions and legacy data migration

When adding `@Version` to an existing table, a migration is required.

Suppose `inventory_item` currently lacks a version column.

A migration plan can include:

1. Add `row_version` nullable or with a temporary default.
2. Backfill version values for all existing rows.
3. Verify no NULLs remain.
4. Set NOT NULL.
5. Update the entity mapping with `@Version`.
6. Audit all writers touching this table.
7. Coordinate deployment so older app instances no longer write without versioning.
8. Test conflicts against real data.

Illustrative DDL:

```sql
ALTER TABLE inventory_item
ADD COLUMN row_version BIGINT;

UPDATE inventory_item
SET row_version = 0
WHERE row_version IS NULL;

-- Make column NOT NULL according to your SQL dialect.
```

**ALTER COLUMN syntax for setting NOT NULL varies across databases**. The snippet above is not a complete portable migration runnable verbatim on every DB.

### 29.1. Do not backfill and immediately declare safety

If an older application continues running:

```sql
UPDATE inventory_item SET available_quantity = ?
WHERE id = ?;
```

without checking/incrementing version, it can still overwrite data from the new JPA application.

A successful schema migration **does not mean all writers comply with the concurrency contract**.

### 29.2. Multiple applications writing to the same table?

Align on:

- Do all of them use JPA with the same mapping?
- Are there raw JDBC jobs, batch ETL, stored procedures, triggers, or admin scripts?
- Do those statements update version properly?
- Are old application versions monitored during rolling deployments?
- If alignment is impossible, should versioning move to the DB or should data ownership be separated?

`@Version` is safest when every writer of an entity follows the same concurrency rules.

## 30. Version and auditing

`@Version` differs from audit fields:

```java
@Version
private Long version;

@Column(name = "updated_at")
private Instant updatedAt;

@Column(name = "updated_by")
private String updatedBy;
```

| Field | Purpose |
|---|---|
| `version` | Optimistic concurrency token |
| `updatedAt` | Audit/domain modification timestamp |
| `updatedBy` | Identity of person/system making the change |
| `createdAt` | Creation timestamp |
| `revisionId` | May be a revision in a separate audit/version-history system |

### 30.1. @Version does not hold history

If Item#42 is at version 9, the database does not store versions 1..8 automatically just because the entity has `@Version`. It is a **counter/token**, not an audit log.

If change history is needed, use an audit table, event log, Envers/provider extension, or another suitable mechanism.

### 30.2. @PreUpdate can set updatedAt without altering version logic

An entity callback:

```java
@PreUpdate
void touch() {
    updatedAt = Instant.now();
}
```

can assist auditing within the entity-level lifecycle. However, bulk JPQL/native SQL do not automatically invoke this callback per entity. And callbacks must not modify `@Version` manually.

### 30.3. Does version always increment when only an association changes?

Do not treat version as “every change in the graph.” With inverse collections or independent child entities, the provider/mapping might not increment the root's version. Audit and aggregate consistency designs must avoid overly broad assumptions about `@Version`.

## 31. Version and caching

Inside a persistence context, a managed entity has its own identity and snapshot. A versioned entity can work alongside provider caching, though you must distinguish:

- **First-level cache**: the persistence context, managing one instance per identity.
- **Second-level cache**: optional shared cache per provider/configuration.
- **Query cache**: caches query results in some providers.
- **Database state**: committed data according to transaction/isolation.

`@Version` enables optimistic checks in the entity lifecycle, yet does not automatically ensure **all caches and native writers** stay strictly synchronized.

### 31.1. Re-querying does not necessarily refresh managed objects

```java
InventoryItem first =
    em.find(InventoryItem.class, 42L);

InventoryItem second =
    em.find(InventoryItem.class, 42L);
```

In the same persistence context, both usually refer to the same managed instance via the identity map. If another transaction updated the row, the second `find` does not guarantee retrieving the new version.

To obtain fresh data, consider `refresh`, a new context/transaction, and appropriate isolation.

### 31.2. Native DML + caching needs an explicit contract

If another job updates `row_version` via raw SQL, provider cache invalidation may not detect it automatically. You may need to evict/refresh or use a provider-supported cache synchronization mechanism. Do not rely on the version field as an invalidation broadcast across processes.

## 32. Performance considerations: what does a version check cost?

An integer version typically adds:

- One database column.
- One value in the entity snapshot.
- One predicate in UPDATE/DELETE or equivalent check.
- One version modification when the entity updates.
- Potential conflicts and retries.

This is usually a reasonable cost to protect data integrity, though it is not free.

### 32.1. Do not use version as a system-wide “lock table”

If every change across the system increments the version of a single configuration row, that row becomes a hotspot. Many transactions will contend on the same optimistic version, causing constant conflicts.

Scope consistency reasonably by entity/aggregate.

### 32.2. Hot counters may need atomic SQL updates

For counters needing only atomic increments/decrements, SQL:

```sql
UPDATE inventory_item
SET
    available_quantity = available_quantity - ?,
    row_version = row_version + 1
WHERE
    id = ?
    AND available_quantity >= ?;
```

can outperform a load→modify→flush round-trip for certain workloads, though you must evaluate:

- Does the version check need an `expectedVersion` from the client?
- Does the update involve domain constraints beyond quantity?
- Are retries allowed?
- Are other managed instances present in the context?
- How does the database/provider handle affected-row semantics?
- What about fairness, contention, lock waits, hot rows, and deadlocks?

Do not switch to native SQL based on a micro-benchmark while discarding domain invariants.

## 33. Testing optimistic locking with two EntityManagers

A concurrency test should use **two independent persistence contexts**. Using a single EntityManager means the identity map prevents accurately simulating two separate snapshots of the same entity.

Scenario with JPA resource-local transactions:

```java
EntityManager a = emf.createEntityManager();
EntityManager b = emf.createEntityManager();

try {
    EntityTransaction txA = a.getTransaction();
    EntityTransaction txB = b.getTransaction();

    txA.begin();
    txB.begin();

    InventoryItem itemA =
        a.find(InventoryItem.class, 42L);

    InventoryItem itemB =
        b.find(InventoryItem.class, 42L);

    // Assume both read initial version 7.
    itemA.reserve(3);
    itemB.reserve(4);

    txA.commit();

    boolean conflictDetected = false;
    try {
        txB.commit();
    } catch (OptimisticLockException ex) {
        conflictDetected = true;
    } catch (RollbackException ex) {
        // On some stacks, optimistic check failures may
        // be wrapped inside a rollback/commit exception.
        conflictDetected = containsOptimisticConflict(ex);
    }

    if (!conflictDetected) {
        throw new AssertionError(
            "Expected an optimistic conflict"
        );
    }
} finally {
    if (a.getTransaction().isActive()) {
        a.getTransaction().rollback();
    }
    if (b.getTransaction().isActive()) {
        b.getTransaction().rollback();
    }
    a.close();
    b.close();
}
```

`containsOptimisticConflict` is a **project-implemented test helper** that walks the cause chain per provider/transaction manager; the snippet requires this helper, fixtures, and appropriate imports.

### 33.1. Preparing the scenario

Before the test, create the row:

```text
Item#42: available_quantity=10, row_version=7
```

Or use the provider-assigned initial version, reading the actual value rather than hardcoding 7.

### 33.2. Why must the test retain two stale snapshots?

If Transaction B begins **after** A commits and reads version 8, B is no longer stale; both operations can succeed sequentially. To test an optimistic conflict, ensure both A and B read the initial version before A commits.

### 33.3. Isolation notes when testing

Some databases/isolation levels may report deadlocks, serialization errors, or lock timeouts instead of surfacing `OptimisticLockException` identically on every schedule. Thus tests should:

- Specify isolation and target database.
- Avoid SQL locks causing the two transactions to wait on each other indefinitely.
- Check the actual exception type and cause chain.
- Verify database state after the transactions.
- If needed, use threads/barriers to coordinate exact read/flush/commit timings.

### 33.4. Re-reading with a new EntityManager

After the test:

```java
EntityManager verify = emf.createEntityManager();
try {
    InventoryItem reloaded =
        verify.find(InventoryItem.class, 42L);

    assertEquals(7, reloaded.getAvailableQuantity());
    // Version is expected to increment per provider when A commits.
} finally {
    verify.close();
}
```

With the fixture where A succeeds with `reserve(3)` and B conflicts, the expected quantity is 7. Never use the entity from the rolled-back context B to assert post-commit data.

## 34. Testing automatic version increments

A basic test:

1. Persist a new entity per project setup and commit.
2. Re-read the entity in a new transaction/context.
3. Record the initial version.
4. Call a domain method changing a persistent field.
5. Commit.
6. Re-read and compare versions.

Pseudo-code example:

```java
Long before = loadVersion(itemId);

updateInTransaction(itemId, item -> {
    item.reserve(1);
});

Long after = loadVersion(itemId);

assertNotEquals(before, after);
```

With numeric versions, in the normal model the version increments when the entity is actually updated. Still, avoid asserting `before + 1` if the project also uses force increments, provider-specific mappings, triggers, or other operations within the same transaction you do not control.

### 34.1. Testing read-only does not increment version

Read the entity, mutate no persistent state, commit. Version does not normally increment merely because the entity was read.

### 34.2. Testing stale merge

Load a detached entity with an old version, have another transaction update the version, then merge the detached entity and flush/commit. Assert conflict per provider/contract, without assuming the exception must occur right on the `merge` call.

### 34.3. Testing delete conflicts

Load the entity in two contexts; A updates and commits, B removes the stale entity. Assert optimistic detection on the target stack.

### 34.4. Testing manual bulk UPDATE

Execute a JPQL bulk UPDATE without modifying version, observing there is no automatic entity-level version increment. Then run a conditional bulk UPDATE with `WHERE version` and `SET version=version+1`, asserting `count=1` on match and `0` when stale.

### 34.5. Testing native SQL writers

If the system has raw JDBC or batch jobs, test that they follow the version strategy or are disallowed from writing directly. This is part of concurrency assurance that JPA repository tests alone cannot cover.

### 34.6. Testing rollback

Trigger an optimistic conflict, assert that the transaction rolled back, and verify the database contains no invalid partial changes from that transaction.

### 34.7. Testing application-level retry

On conflict:

- The old attempt rolls back.
- The new attempt reloads state.
- Domain rules are recomputed.
- No duplicate payments/emails/outbox events occur.
- Retries are bounded.

These are integration or workflow tests, not just unit tests mocking `EntityManager`.

## 35. Common mistakes when using @Version

### 35.1. Omitting @Version while assuming JPA automatically detects concurrent writes

Do not assume an ORM automatically detects lost updates for unversioned entities. You need an explicit locking/concurrency policy.

### 35.2. Using @Column(name="version") while forgetting @Version

```java
@Column(name = "row_version")
private Long version;
```

is just an ordinary persistent field. There is no automatic optimistic version management without `@Version` or another locking strategy.

### 35.3. Placing @Version on String or an unsupported type

Not portable. Choose a numeric version or a type supported by your JPA spec version and target provider per documentation and tests.

### 35.4. Declaring multiple @Version attributes in an entity hierarchy

Adds no extra safety and can render the mapping invalid. Use one appropriate version attribute.

### 35.5. Placing version in a secondary table and assuming portability

The version attribute should belong to the entity's primary table for portable JPA mappings.

### 35.6. Placing @Version on a field and @Id on a getter without explicit access strategy

Easily leads the provider to interpret metadata differently than expected.

### 35.7. Manually calling version++ in a setter

The provider already manages version. Manual modification can break expected-version tracking.

### 35.8. Setting version = 0 to force a merge

Not a safe way to handle stale detached entities. Can trigger new/detached state bugs or stale version conflicts.

### 35.9. Assuming @Version locks the row immediately at find

False. Optimistic locking mainly detects conflicts rather than holding long database locks like pessimistic locking.

### 35.10. Assuming read-only transactions always increment version

False. Without dirty updates, version normally does not need to increment unless requested via specific lock modes or provider behaviors.

### 35.11. Assuming OptimisticLockException always appears at the setter

False. It normally surfaces when the provider checks version at flush/commit or another operation per contract.

### 35.12. Catching OptimisticLockException and continuing the current transaction

Dangerous. The transaction may be rollback-only; roll back and use a new transaction for retries.

### 35.13. Retrying with the stale entity without reloading

Does not solve lost updates and can write stale state back.

### 35.14. Retrying every PersistenceException indefinitely

Can repeat non-optimistic failures and overload the database.

### 35.15. Assuming bulk JPQL UPDATE increments version automatically

It bypasses entity-level version management. Design a manual version strategy or use managed entity updates.

### 35.16. Checking version in a bulk UPDATE without updating version

A later transaction could still update with the old `expectedVersion`. If a new concurrency token is needed, increment it per your strategy.

### 35.17. Forgetting the version condition in native SQL UPDATE

Can overwrite changes made via JPA-managed entities and break the concurrency contract.

### 35.18. Having a DB trigger increment version while JPA also increments it

Can cause double increments or out-of-sync snapshots. Use a single provider-supported strategy.

### 35.19. Assuming @Version automatically protects all children in an aggregate

False. Child entities/relationships and inverse sides have their own semantics; design aggregate consistency explicitly.

### 35.20. Treating @Version as a replacement for UNIQUE, FK, CHECK, and isolation

False. Each mechanism protects different classes of invariants.

### 35.21. Thinking version changes preserve old record history

False. Version is concurrency metadata/a token, not audit history.

### 35.22. Returning entities directly over REST and letting clients set version

Do not let clients manipulate version as an arbitrary editable field. DTOs with `expectedVersion` for conditional updates are a clearer contract.

### 35.23. Re-reading via the same EntityManager and assuming version is fresh

The first-level cache may return the current managed state. When refreshing is needed, use an appropriate strategy.

### 35.24. Mapping every DB error to VersionConflictException

Obscures deadlocks, SQL syntax errors, validation failures, FK violations, and connection failures.

### 35.25. Sending external notifications before commit because flush succeeded

Flush is not commit. Use after-commit/outbox patterns if external side effects depend on commit.

### 35.26. Treating optimistic locking as an exactly-once solution

It does not deduplicate repeated requests, payments, or notifications. An idempotency workflow is needed.

### 35.27. Retrying optimistically hundreds of times under high contention

Can trigger a retry storm. Measure conflict rates and consider alternative concurrency techniques.

### 35.28. Testing with only one EntityManager and seeing no conflict

A single persistence context has its own identity map and does not simulate two independent snapshots. Use two contexts/transactions.

### 35.29. Asserting only the exception without checking database state

Verify that the transaction rolled back and the final data is correct. An exception alone does not guarantee there were no side effects.

### 35.30. Testing only on H2 and claiming all DBs share identical lock timing

Conflict timing, isolation, and deadlock/timeout behavior can differ. For critical concurrency, test against your target database/provider.

## 36. Practical decision table

| Situation | Preferred approach | Why |
|---|---|---|
| User edits an entity; conflicts are rare | Managed entity + `@Version` | Provides natural optimistic checking |
| Edit form with potentially stale data | API `expectedVersion` or `ETag`/`If-Match` | Prevents overwrites from old reads |
| Read-only transaction must detect entity changes | `LockModeType.OPTIMISTIC` when appropriate | Requests deliberate optimistic verification |
| Must force root version increment | `OPTIMISTIC_FORCE_INCREMENT` | Advances concurrency token per workflow |
| Mass update via JPQL | Bulk UPDATE + manual version strategy if needed | Bulk bypasses entity-level version handling |
| Bulk DELETE needing expected version | `WHERE` ID + version; interpret row count | No automatic per-entity check like `remove` |
| Raw JDBC / native SQL writer | Check/increment version under agreed protocol | Avoids breaking concurrency contract |
| Hot contention on a single row | Measure conflicts; consider atomic SQL / pessimistic locks / partitioning | Optimistic retries may be costly |
| Protect SKU uniqueness | Database `UNIQUE` constraint | Version does not protect duplicate inserts |
| Multi-row invariant | Isolation/locking/constraints/aggregate design | One entity's version is insufficient |
| Child update must advance parent version | Root workflow + force increment / mapping | Does not happen automatically in every association |
| Conflict occurs | Roll back, reload, bounded retry, or report conflict | Do not reuse stale transaction |
| External payment/email | Outbox / after-commit / idempotency | Version does not roll back external side effects |
| Audit history needed | Audit log / revision table / event log | Version does not store old record states |

## 37. Practice exercises with suggested solutions

### Exercise 1 — Create a version field

**Task:** Add a version mapping to the `Product` entity.

**Suggestion:**

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

Place it according to the entity's field/property access strategy.

### Exercise 2 — Two transactions read the same version

A and B both read Item#42 at version 7. A commits an update to version 8. B attempts to update based on version 7.

**Conclusion:** B should receive an optimistic conflict under the entity-level version strategy, not silently overwrite.

### Exercise 3 — Is Version the same as @Id?

**Answer:** No. ID is the persistent identity; version is that entity's concurrency token.

### Exercise 4 — Manually incrementing version

```java
item.setVersion(item.getVersion() + 1);
```

**Question:** Should you do this?

**Answer:** No, for standard managed entities with `@Version`. The provider is responsible.

### Exercise 5 — Long or Timestamp?

**Task:** Choose a version type for a system with rapid updates requiring portability.

**Suggestion:** `Long` is usually simpler than timestamp because it avoids precision and clock issues. Still verify against your target JPA spec/provider.

### Exercise 6 — Mapped superclass

**Task:** Share the version mapping between Order and Product.

**Suggestion:** Place a single `@Version Long version` in an appropriate `@MappedSuperclass`, and do not redeclare it in subclasses.

### Exercise 7 — Two @Versions

The base entity already has a version, and a subclass adds another version.

**Conclusion:** Neither portable nor valid for an entity hierarchy; use a single version attribute.

### Exercise 8 — Conditional UPDATE SQL

Write SQL to update quantity if Item ID=42 is currently at version 7.

**Suggestion:**

```sql
UPDATE inventory_item
SET available_quantity = ?,
    row_version = row_version + 1
WHERE id = 42 AND row_version = 7;
```

### Exercise 9 — Reading updated row count

A manual bulk query uses `expectedVersion`, and `affected=0`.

**Question:** Is it guaranteed to be a stale version?

**Suggestion:** No; the row may not exist or other conditions may not match. Interpret the count against the entire WHERE clause.

### Exercise 10 — When do exceptions appear?

`em.merge(detached)` throws no exception, yet `commit` fails due to a stale version.

**Conclusion:** This is expected; optimistic conflicts are not required to be detected immediately at `merge`.

### Exercise 11 — Flush succeeded

`em.flush()` succeeds, yet a subsequent SQL statement causes a rollback.

**Question:** Was the versioned update committed?

**Answer:** No, because flush is not commit.

### Exercise 12 — Managed entity update

`em.find` → `item.reserve(2)` → commit.

**Question:** Do you need to call `em.merge(item)`?

**Answer:** No, if `item` remains managed within the appropriate context and transaction.

### Exercise 13 — Detached entity

A previously read entity has version 5; the database currently has version 6.

**Question:** What happens if you merge the detached entity and flush/commit?

**Suggestion:** An optimistic conflict can be detected. Use the managed copy returned by `merge`; do not mutate the detached object expecting dirty checking.

### Exercise 14 — LockModeType.OPTIMISTIC

**Task:** Read an entity with an explicit optimistic lock.

```java
InventoryItem item =
    em.find(
        InventoryItem.class,
        id,
        LockModeType.OPTIMISTIC
    );
```

### Exercise 15 — Force increment

**Question:** Which mode requests incrementing the version to signify a concurrency change on the root?

**Answer:** `LockModeType.OPTIMISTIC_FORCE_INCREMENT`.

### Exercise 16 — Bulk JPQL UPDATE

```jpql
update InventoryItem i
set i.availableQuantity = 100
where i.id = :id
```

**Question:** Does `@Version` increment automatically?

**Answer:** No, under entity-level bulk semantics. Use a manual version strategy or a managed entity update.

### Exercise 17 — Manual bulk version

**Task:** Write a JPQL bulk update with `expectedVersion` and numeric increment.

**Suggestion:**

```jpql
update InventoryItem i
set i.availableQuantity = :qty,
    i.version = i.version + 1
where i.id = :id
  and i.version = :expected
```

### Exercise 18 — Version mismatch does not throw automatically in bulk

Manual bulk UPDATE has `affected=0`.

**Question:** Must JPA throw `OptimisticLockException`?

**Answer:** No. The service must interpret the row count and produce the domain outcome.

### Exercise 19 — Native SQL

A raw JDBC job updates only `quantity` by ID.

**Question:** Does it preserve JPA's concurrency token?

**Suggestion:** No. You must align version checking/incrementing or restrict the writer.

### Exercise 20 — Two writers

Both Hibernate and an admin script update inventory in the same database.

**Suggestion:** Verify the script adheres to `row_version`; otherwise, `@Version` on Hibernate alone is insufficient.

### Exercise 21 — Parent and child

Edit `OrderLine.quantity` without modifying `Order`.

**Question:** Is `Order.version` guaranteed to increment?

**Suggestion:** No; it depends on mapping, owning side, provider, and aggregate workflow. Consider force increment or an explicit strategy.

### Exercise 22 — Unique SKU

Two requests concurrently create new Products with the same SKU.

**Question:** Can `@Version` protect against this?

**Suggestion:** It does not replace a `UNIQUE` constraint.

### Exercise 23 — Write skew

Two doctors leave a shift on two different rows, each having a version.

**Question:** Why might per-row versions be insufficient?

**Suggestion:** There is no concurrent modification on the same row, yet the overall invariant is violated. Use isolation, locking, constraints, or an aggregate guard.

### Exercise 24 — Retry

A executes `reserve(3)` first, B executes `reserve(4)` afterward using a stale snapshot of 10.

**Question:** Should B retry by setting `quantity=6`?

**Answer:** No. B must reload `quantity=7` and recompute `3`, if business rules still allow it.

### Exercise 25 — Retrying in a rolled-back transaction

**Question:** Can you continue calling `em.find` and `flush` on the exact transaction that threw `OptimisticLockException`?

**Suggestion:** No; roll back and start a new transaction/context.

### Exercise 26 — Returning HTTP status

A PATCH API uses `If-Match` with a stale ETag.

**Suggestion:** Return `412 Precondition Failed` per the conditional request contract; if expressing a domain conflict without HTTP preconditions, `409 Conflict` may be appropriate.

### Exercise 27 — ETag from version

**Question:** Does a `Long` version automatically become an HTTP ETag?

**Answer:** No. The API must define the representation/concurrency token and appropriate HTTP semantics.

### Exercise 28 — Audit

An entity's version increments from 4 to 5.

**Question:** Can you query back the state at version 4 from `@Version`?

**Suggestion:** Not automatically; you need a separate audit/history system.

### Exercise 29 — Testing conflicts

**Task:** Write a test where two transactions both read version 7, A commits first, and B writes afterward.

**Suggestion:** Use two independent `EntityManager` instances, create stale snapshots, assert conflict/rollback, and verify database state in a fresh `EntityManager`.

### Exercise 30 — SQL trigger

A DB trigger also increments `row_version` while JPA `@Version` increments it.

**Question:** What is the risk?

**Suggestion:** The two mechanisms can collide or double-increment. Use a single mapping-supported strategy tested against the real provider/database.

### Exercise 31 — Cache and read freshness

An entity is managed at version 7; another transaction commits version 8. Call `find` again in the same persistence context.

**Suggestion:** Receiving version 8 is not guaranteed due to the identity map. When fresh state is needed, use `refresh`, a new context, or appropriate isolation.

### Exercise 32 — Negative inventory

Two requests concurrently reserve quantities on the same Item.

**Question:** Does version replace CHECK constraints and business validation?

**Answer:** No. Validate `availableQuantity`, optionally alongside a database CHECK constraint or atomic conditional update.

### Exercise 33 — Email after flush

`em.flush()` succeeds and an email is sent, yet the transaction rolls back in a later step.

**Question:** Where is the bug?

**Suggestion:** The external notification occurred before commit. Use outbox/after-commit/idempotency.

### Exercise 34 — Classifying conflicts

An UPDATE raises a UNIQUE constraint violation.

**Question:** Is this an `OptimisticLockException`?

**Suggestion:** Not automatically. This is a uniqueness constraint error; handling and retry behavior differ from stale version conflicts.

### Exercise 35 — Choosing optimistic or pessimistic

A single row is updated by hundreds of workers per second and continuously hits version conflicts.

**Suggestion:** Measure in practice; consider atomic SQL updates, partitioning, queue coordination, or pessimistic locking instead of increasing retries indefinitely.

## 38. Project @Version mapping checklist

When implementing optimistic locking for an entity, verify:

- [ ] There is a single clear `@Version` in the entity or appropriate hierarchy.
- [ ] The annotation sits in the right place for the entity's field/property access strategy.
- [ ] The version type is supported by your target JPA provider and database.
- [ ] The version column is mapped on the primary table for portability.
- [ ] The schema includes the version column and legacy rows are backfilled.
- [ ] Clients and services do not arbitrarily modify or reset the version.
- [ ] All significant writers obey the version strategy or have restricted write access.
- [ ] Managed entity updates run inside an appropriate transaction.
- [ ] Bulk JPQL/Criteria/native DML statements have their own version strategy when needed.
- [ ] Transactions roll back on optimistic conflicts without reusing stale persistence contexts.
- [ ] Retries, if any, reload state and re-evaluate business decisions.
- [ ] Retries are bounded, observable, and do not repeat external side effects.
- [ ] Multi-row business invariants are protected with additional mechanisms.
- [ ] Appropriate `UNIQUE`/`FK`/`CHECK` constraints exist rather than relying solely on version.
- [ ] Integration tests exist using two independent `EntityManager`s/transactions.
- [ ] Tests verify final database state, rollback, and exception timing.
- [ ] Tests run against the real database/provider when concurrency is critical.
- [ ] The API defines clear policies for conflicts/`expectedVersion`/ETag.
- [ ] Caches, provider extensions, and triggers do not violate the version contract.

This is an implementation checklist for learners to apply in projects; **it is not an automated Content QA pass for Markdown articles**.

## 39. Quick lookup table

| Question | Core answer |
|---|---|
| Annotation that creates version mapping? | `@Version` |
| Jakarta namespace? | `jakarta.persistence.Version` |
| Does ID replace version? | No; `@Id` and `@Version` serve different roles |
| Commonly used type? | `Long` or another numeric type supported by JPA |
| Does JPA manage version automatically? | Yes, within the appropriate entity-level versioned lifecycle |
| Should business code do `version++`? | No |
| When is version checked? | Provider may check at flush/commit/merge/lock as appropriate |
| When version is stale? | Typically `OptimisticLockException` under the entity-level contract |
| Does a conflict roll back the transaction? | Must roll back; do not continue the failed transaction |
| Where to retry? | New transaction + reload + re-evaluate domain logic |
| Is version a pessimistic lock? | No |
| Is `@Transactional` needed? | An appropriate write transaction is required for updates/locking |
| Is `flush` the same as `commit`? | No |
| Does merging a detached entity use version? | Yes; stale versions can be detected |
| Does `remove` protect optimistic version? | Yes, under the entity-level optimistic locking contract |
| Does JPQL bulk UPDATE auto-increment version? | No, under entity-level bulk semantics |
| Does CriteriaUpdate auto-increment version? | No, under entity-level bulk semantics |
| Does native SQL auto-check `@Version`? | No |
| Manual numeric bulk pattern? | `WHERE version=:expected` and `SET version=version+1` |
| Does `affected=0` in bulk guarantee stale version? | No; row may be missing or other conditions unmatched |
| Does editing a child increment parent version? | Not guaranteed automatically in every mapping |
| Can you force-increment version? | `OPTIMISTIC_FORCE_INCREMENT` |
| Can you optimistic-lock on read? | `LockModeType.OPTIMISTIC` |
| Does version replace `UNIQUE`/`FK`/`CHECK`? | No |
| Does version store data history? | No |
| Does version automatically create HTTP ETags? | No |
| Minimal concurrency test? | Two contexts/transactions share an old snapshot and verify conflict |
| Fresh data after conflict? | Re-read in a new transaction/context |
| Can payments be retried arbitrarily? | No; requires idempotency/outbox |

## 40. Summary

Most important principles:

1. **`@Version` maps a persistent attribute used as a concurrency token** so JPA can detect stale updates/deletes on an entity.
2. **`@Id` identifies entity identity**, whereas **`@Version` identifies the state revision** read for verification on write.
3. **The provider manages checking/incrementing version within the entity-level lifecycle**; business code must not modify version manually.
4. **Numeric `Long` is usually well suited** for an optimistic version column; timestamp types demand close attention to precision and target providers.
5. **Place the annotation per the access strategy** and keep the version on the primary table for portability.
6. **Two transactions reading an old version can conflict when writing**; one side must typically roll back/retry or report a conflict.
7. **Exceptions can surface at flush/commit/merge/lock**, not merely at setters or `merge`.
8. **A successful flush does not mean commit succeeded**, so do not use it to emit non-rollbackable external side effects.
9. **`OptimisticLockException` generally requires rollback**; proper retries must use a new transaction/context and recompute business logic.
10. **Bulk JPQL, CriteriaUpdate/Delete, and native DML do not perform entity-level version handling automatically**; provide a manual version strategy when using them on versioned data.
11. **Version does not automatically protect the whole aggregate graph, every child, or cross-row invariants**; combine domain design, locking/isolation, and database constraints.
12. **Version does not replace authorization, uniqueness, audit history, ETags, or idempotency**.
13. **Test with two independent `EntityManager`s** reading the stale snapshot, verifying optimistic conflicts and final database state on the target database/provider.
14. **Choose concurrency strategies according to workload**: optimistic locking excels when conflicts are rare; for hot rows, measure contention and consider alternatives.

**Conclusion:** Mapping an attribute with `@Version` is the foundational step for JPA to manage **optimistic locking** on an entity. A single annotation can detect when a transaction tries to write over stale state, yet real-world effectiveness depends on all writers obeying the version contract, proper transaction handling, and the application knowing how to respond to conflicts. Combining `@Version` with domain validation, constraints, security, bounded retries, and concurrent integration tests substantially lowers the risk of **lost updates** without holding long pessimistic locks across every read.
