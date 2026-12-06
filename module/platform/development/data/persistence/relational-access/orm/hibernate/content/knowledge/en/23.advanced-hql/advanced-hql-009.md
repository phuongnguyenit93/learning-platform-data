# Impact of Bulk DML on Persistence Context, Versioning, and Callbacks in Hibernate ORM

When updating or deleting thousands or millions of records, the usual approach is loading each entity, modifying its state, and letting Hibernate dirty checking generate SQL on flush. That approach is convenient because it goes through the entity lifecycle, yet it can consume significant memory, issue many statements, and prolong transactions.

**Bulk DML** (*bulk Data Manipulation Language*) performs a direct condition-based write operation: instead of calling setters or `EntityManager.remove()` on individual objects, the application issues an `update ... where ...` or `delete ... where ...` statement written in HQL/JPQL. Hibernate translates the query into SQL and executes it at the database.

Example:

```java
int affected = em.createQuery("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

At first glance, this looks like looping over each `Product` and calling `setActive(false)`. Yet **the semantics differ significantly**:

1. The persistence context holding already-loaded `Product` instances **does not automatically update their corresponding fields** after bulk DML.
2. `@Version`/optimistic locking **does not automatically run the same way as per-managed-entity updates**.
3. Entity callbacks such as `@PreUpdate`, `@PreRemove`, and cascade remove/orphan removal **are not invoked through the per-entity lifecycle**.
4. Database constraints, triggers, foreign keys, and transactions still take effect per the actual SQL.
5. Caching, soft delete, multi-tenancy, and filter rules must be verified against mappings, Hibernate version, and execution paths.

This is why a bulk query can be very fast yet hazardous if invoked inside a transaction holding managed entities or in a workflow relying on callbacks and versioning.

This lesson progresses from distinguishing bulk DML from the entity lifecycle to identifying stale data, handling `@Version`, callbacks, caches, batching, Spring Data JPA, and safe usage workflows.

---

## 1. What Is Bulk DML?

DML covers data-modifying operations, typically `INSERT`, `UPDATE`, and `DELETE`.

In HQL/JPQL, common operations are:

- Bulk `UPDATE`: updates multiple entities matching a condition.
- Bulk `DELETE`: deletes entities matching a condition.
- Hibernate HQL also supports forms of bulk `INSERT`, such as `insert ... select`, and version-dependent extended syntax.

Bulk update example:

```java
int updated = em.createQuery("""
    update Product p
    set p.active = false
    where p.category.id = :categoryId
    """)
    .setParameter("categoryId", categoryId)
    .executeUpdate();
```

Bulk delete example:

```java
int deleted = em.createQuery("""
    delete from ExpiredToken t
    where t.expiresAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

In both examples, Hibernate has no obligation to load all `Product` or `ExpiredToken` instances as Java objects before executing SQL.

### 1.1. How Do `SELECT` Queries and Bulk DML Differ at the API Level?

`SELECT`:

```java
List<Product> products = em.createQuery("""
    select p from Product p where p.active = true
    """, Product.class)
    .getResultList();
```

DML:

```java
int affected = em.createQuery("""
    update Product p set p.active = false
    """)
    .executeUpdate();
```

- `getResultList()` retrieves data from a `SELECT` query.
- `executeUpdate()` executes a bulk `UPDATE`/`DELETE` and returns a count per provider semantics.
- Bulk DML typically requires an active transaction in standard JPA usage.
- No list of managed entities is returned for the application to mutate object by object.

### 1.2. Bulk Operations Differ from Entity Update Loops

These two snippets are **not behaviorally equivalent**.

**Approach A — updating each managed entity:**

```java
List<Product> products = em.createQuery("""
    select p
    from Product p
    where p.discontinuedAt < :cutoff
    """, Product.class)
    .setParameter("cutoff", cutoff)
    .getResultList();

for (Product product : products) {
    product.deactivate();
}

// Hibernate dirty checking on flush.
```

**Approach B — bulk update:**

```java
int affected = em.createQuery("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Approach A passes through domain methods, managed state, dirty checking, version checks, applicable callbacks, and mapping lifecycles. Approach B runs directly as DML; per-entity callbacks and lifecycles do not execute as in Approach A.

## 2. Running Entity Example

Assume a product management domain:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private boolean active;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    private Instant discontinuedAt;

    @Version
    private long version;

    @Column(nullable = false)
    private Instant updatedAt;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }

    public void deactivate() {
        this.active = false;
    }

    @PreUpdate
    void beforeUpdate() {
        this.updatedAt = Instant.now();
    }

    @PreRemove
    void beforeRemove() {
        // Illustrative callback point; avoid network calls here.
    }
}
```

These fields and callbacks let us observe three groups of behavior:

- In-memory state (`active`, `price`).
- Optimistic version (`version`).
- Lifecycle callbacks (`@PreUpdate`, `@PreRemove`).

Suppose the database contains these rows:

| id | name | active | price | version |
|---:|---|---|---:|---:|
| 10 | Pen | true | 20.00 | 3 |
| 11 | Notebook | true | 50.00 | 8 |
| 12 | Ruler | true | 30.00 | 2 |

For ordinary managed entities, Hibernate tracks state and version. With bulk DML, the database can modify rows immediately while objects inside the persistence context know nothing about those changes.

## 3. Persistence Context and the Identity Map

The **persistence context** is the set of entities managed by an `EntityManager`/Hibernate `Session` within a unit of work.

Inside a context, Hibernate generally guarantees one managed instance representing each entity type and ID:

```java
Product a = em.find(Product.class, 10L);
Product b = em.find(Product.class, 10L);

System.out.println(a == b); // Typically true within the same context.
```

Hibernate retains metadata to perform dirty checking and manage identity:

```text
Persistence Context
+--------------------------------------+
| Product#10                           |
|   managed Java object                |
|   active = true                      |
|   price = 20.00                      |
|   version = 3                        |
|   loaded state / dirty tracking      |
+--------------------------------------+
                 |
                 | SQL SELECT/UPDATE via JDBC
                 v
Database row products.id = 10
```

For normal managed updates, Hibernate knows which objects changed and checks versions on flush.

### 3.1. Bulk DML Skips Updating Java Objects in the Context

Suppose:

```java
Product product = em.find(Product.class, 10L);

em.createQuery("""
    update Product p
    set p.active = false
    where p.id = :id
    """)
    .setParameter("id", 10L)
    .executeUpdate();
```

Right after the bulk query, a typical state mismatch occurs:

```text
Managed Product#10 in Java: active = true
Database products.id=10:    active = false
```

Hibernate does not scan matching managed `Product`s to call `deactivate()` or set `active=false` on Java objects. Thus, `product.isActive()` can still return `true`.

### 3.2. Re-Selecting Does Not Necessarily Fix Stale State

```java
Product product = em.find(Product.class, 10L);

em.createQuery("""
    update Product p set p.active = false where p.id = 10
    """).executeUpdate();

Product again = em.find(Product.class, 10L);
```

Within the same persistence context, `again` is usually **the exact same managed instance** as `product`. The second `find` may return the identity-map entry without issuing a SQL `SELECT`. Thus:

```java
System.out.println(product == again); // Typically true.
System.out.println(again.isActive());  // May still be true.
```

Never rely on calling `find` again in the same context as proof of reading fresh data after bulk DML.

## 4. Bulk DML Does Not Sync Persistence Context: Major Consequences

When the database has changed while managed objects hold older state, the persistence context becomes **stale** (out of sync).

Consequences include:

1. **Stale reads within the same transaction**: Java logic reads outdated managed fields.
2. **Overwriting fresh changes**: a subsequent flush updates the row with state no longer matching the database.
3. **Faulty business checks**: an object appears active even though the bulk query deactivated it.
4. **Stale in-memory version**: bulk updates alter data without advancing the entity-lifecycle version.
5. **Hard-to-trace bugs**: native SQL or database tools show new values while Java getters show old values.
6. **Missing callbacks**: logic updating audit timestamps, domain events, or snapshots inside callbacks is skipped.
7. **Cache considerations**: Hibernate has separate invalidation mechanisms, yet does not automatically mutate managed entities held in the context.

### 4.1. Example of Stale Data Immediately After a Bulk Update

```java
@Transactional
public boolean disableAndCheck(Long id) {
    Product product = em.find(Product.class, id);

    em.createQuery("""
        update Product p
        set p.active = false
        where p.id = :id
        """)
        .setParameter("id", id)
        .executeUpdate();

    return product.isActive();
}
```

This can return `true` even though the database row was updated to `false` inside the transaction.

The issue is not that the bulk SQL failed. The issue is that Java object `product` was not automatically synchronized after that SQL ran.

### 4.2. Once the Context Ends

After commit and context closure, entities become detached. Opening a fresh context and loading the row reads the newly committed value via standard queries (barring specific transaction isolation or cache settings).

This explains why some bugs surface only **within the same request/transaction** right after bulk DML, yet vanish on the next request.

## 5. Dirty Checking and Bulk DML Are Two Separate Write Paths

With a managed entity:

```java
Product product = em.find(Product.class, id);
product.deactivate();

// On flush:
// Hibernate detects changes and emits the corresponding UPDATE.
```

Hibernate may issue SQL equivalent to:

```sql
UPDATE products
SET active = ?, updated_at = ?, version = ?
WHERE id = ? AND version = ?;
```

This SQL is illustrative: actual columns depend on mappings, Hibernate version, `@DynamicUpdate`, and other settings.

With HQL bulk update:

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

Hibernate emits a conditional SQL update, yet **does not apply per-entity setters or dirty checking as in the first path**.

### Quick Comparison

| Characteristic | Managed entity + dirty checking | Bulk HQL/JPQL DML |
|---|---|---|
| Loads each entity | Usually yes | Not required |
| Invokes domain methods/setters | Possible | No |
| Syncs managed objects automatically | Yes, object is mutated directly | No |
| Per-managed-entity dirty checking | Yes | Not as a bulk operation |
| Default optimistic versioning | Usually via `@Version` | Does not auto-increment/check like entity updates |
| `@PreUpdate` / `@PreRemove` | Applied where appropriate | Not invoked per entity |
| Entity remove cascades | Yes if mapped | Does not follow `remove(entity)` path |
| Orphan removal | Per association lifecycle | Not triggered like managed collection edits |
| SQL count | Potentially many statements/batches | Usually fewer statements; inheritance may need several |
| Purpose | Domain mutations with invariants/lifecycles | Direct set-based row modifications by condition |

## 6. Flushing Before Bulk DML: Why It Matters

Within a transaction, unflushed changes may already exist:

```java
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("80.00"));

// Pending managed state may not have been sent to DB yet.
```

If a bulk update then runs with a condition on `price`:

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.price >= :threshold
    """)
    .setParameter("threshold", new BigDecimal("70.00"))
    .executeUpdate();
```

The issue: bulk SQL evaluates matching rows against **database values** at execution time, not directly against Java setter state.

If the new price has not been flushed yet, the bulk predicate evaluates the old price.

Under `AUTO`, Hibernate applies auto-flush rules for overlapping query spaces. However, whenever workflow correctness depends on **explicit ordering between dirty checking and bulk DML**, make that boundary explicit in code:

```java
product.changePrice(new BigDecimal("80.00"));

em.flush();  // Sync pending managed changes.

em.createQuery("""
    update Product p
    set p.active = false
    where p.price >= :threshold
    """)
    .setParameter("threshold", new BigDecimal("70.00"))
    .executeUpdate();
```

**Flushing does not commit.** If the transaction rolls back, both flushed SQL and bulk SQL roll back together when participating in the same database transaction.

### 6.1. Do Not Call `flush` After Every Setter

Here `em.flush()` establishes a **dependency ordering between two write mechanisms**. Do not call it after every setter during ordinary managed updates.

Flushing too often increases round-trips, dirty-checking overhead, and hurts JDBC batching.

### 6.2. If Flushing Fails

A persistence/constraint exception during flush can leave the transaction unsafe to continue. Never catch the error, proceed with bulk SQL, and attempt to commit. Usually you must roll back the entire unit of work and retry in a fresh context/transaction.

## 7. Clearing After Bulk DML: Avoiding Stale Entity Reads

A common pattern to avoid reusing stale managed state is `clear()`:

```java
@Transactional
public void deactivateDiscontinued(Instant cutoff) {
    em.flush();

    em.createQuery("""
        update Product p
        set p.active = false
        where p.discontinuedAt < :cutoff
        """)
        .setParameter("cutoff", cutoff)
        .executeUpdate();

    em.clear();
}
```

`clear()` detaches all managed entities from the persistence context. Subsequent `find` calls must reload entities rather than returning stale managed instances.

### 7.1. `clear` Is Not `refresh`

- `clear()`: detaches **all** managed entities; the context no longer tracks old objects.
- `detach(entity)`: detaches a single entity (cascade `DETACH` may apply).
- `refresh(entity)`: reloads state of one specific managed entity from the database.
- Closing `EntityManager`: ends the context.

### 7.2. Caution: `clear` Can Discard Pending Changes

Suppose:

```java
Product other = em.find(Product.class, otherId);
other.changePrice(new BigDecimal("100.00"));

em.createQuery("""
    update Product p set p.active = false where p.id = :id
    """)
    .setParameter("id", targetId)
    .executeUpdate();

em.clear();
```

If `other.changePrice` was not flushed, `em.clear()` detaches `other` and the unsynced price change **will no longer be persisted automatically** on commit.

Therefore, before clearing the entire context, normally:

1. Identify managed changes that must be kept.
2. `flush()` those changes.
3. Run bulk DML.
4. `clear()` to prevent further use of stale managed objects.

This is a common pattern, not a universally safe copy-paste recipe: if part of the context holds incomplete state you do not want written yet, flushing persists that too. Transaction design should avoid mixing unfinished workflows.

### 7.3. `clear` Does Not Mutate Java Variables

```java
Product product = em.find(Product.class, id);

executeBulkUpdate();

em.clear();

System.out.println(product.isActive());
```

`product` still points to the old Java object, now detached. `clear()` does not overwrite fields of that object. To read fresh data, reload inside a context:

```java
Product fresh = em.find(Product.class, id);
```

## 8. `refresh` Instead of `clear` When Only a Few Entities Need Syncing

If only a specific managed entity must be synced after a bulk update without detaching the entire context:

```java
Product product = em.find(Product.class, id);

int count = em.createQuery("""
    update Product p
    set p.active = false
    where p.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();

if (count > 0) {
    em.refresh(product);
}
```

`refresh` requires the entity to still be managed. If the row exists, Hibernate fetches fresh state and updates fields and version from the database.

### 8.1. Downsides of `refresh`

- Overwrites unflushed in-memory changes on the refreshed entity.
- Issues an extra `SELECT`.
- Cascade `REFRESH` may propagate to associations per mapping.
- If a bulk `DELETE` removed the row, `refresh` fails because the entity no longer exists.
- If a bulk update touches tens of thousands of entities, refreshing each one is inefficient.

### 8.2. When to Reload in a Fresh Context?

For large-scale bulk operations, the cleanest design treats bulk DML as a **boundary ending a write phase**: commit and open a fresh unit of work when subsequent reads are needed.

This reduces the risk of mixing stale entity state with bulk outcomes and is simpler to reason about than a context packed with pre-loaded objects.

## 9. `@Version` and Optimistic Locking in Managed Updates

Example:

```java
@Version
private long version;
```

For managed entities, Hibernate uses version fields to detect optimistic locking conflicts.

Suppose `Product#10` is at version 3:

```sql
UPDATE products
SET price = 90.00, version = 4
WHERE id = 10 AND version = 3;
```

If another transaction already bumped the version to 4, the `WHERE version = 3` predicate matches zero rows; Hibernate detects stale state when checking the update count and throws the appropriate exception.

Exact SQL and exception timing depend on version, mapping, batching, and Hibernate runtime, yet the **core concept** is that version is checked and incremented when entities update via the managed lifecycle.

### 9.1. Default Bulk `UPDATE` Does Not Handle `@Version` Like Managed Updates

Example:

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

In its default form, bulk update **does not automatically increment each `Product`'s version** as an entity update does.

Consequences:

- The database row changes `active`.
- `version` keeps its old value.
- Another transaction holding `Product` with the old version cannot detect the bulk modification via `@Version` alone.
- A subsequent managed update may overwrite bulk-updated values depending on generated SQL and modified fields.

The last point is crucial: bulk updates do not automatically participate in optimistic locking contracts across managed entities elsewhere.

## 10. Lost Update Example When Bulk Does Not Increment Version

Suppose database state:

```text
Product#10:
    active  = true
    price   = 20.00
    version = 3
```

Transaction A loads the entity:

```text
T-A:
    SELECT Product#10
    managed.active = true
    managed.price = 20.00
    managed.version = 3
```

Transaction B executes a bulk update:

```sql
UPDATE products
SET active = false
WHERE id = 10;
```

Suppose B commits **without incrementing version**.

Then A updates price:

```java
product.changePrice(new BigDecimal("25.00"));
```

When A flushes, Hibernate issues an `UPDATE` checking `version = 3`, which still matches because bulk B did not bump version. Depending on mappings and `@DynamicUpdate`, A's SQL may write back `active = true` from stale managed state, or at least miss detecting the concurrent bulk change via version.

This is one of the highest risks when running bulk updates alongside transactions relying on optimistic locking.

### 10.1. Not Every Bulk Update Causes a Lost Update

If A changed only price and the generated `UPDATE` writes only the price column, `active` might remain `false`. Still, an un-incremented version can break **business invariants or conflict-detection guarantees**.

Never rely on the current SQL "happening to update only one column" to declare bulk updates universally safe.

### 10.2. `@DynamicUpdate` Does Not Replace Optimistic Locking

`@DynamicUpdate` lets Hibernate update only dirty columns of a managed entity. While that sometimes reduces overwriting unrelated columns, it does not add version checks/increments to bulk DML.

If a rule requires detecting **any** concurrent change to `Product`, versioning must be handled consistently across all write paths.

## 11. What Is Hibernate HQL `update versioned`?

Hibernate HQL provides the `update versioned` extension for bulk updates, instructing Hibernate to update the optimistic version/timestamp on affected entities where supported by the Hibernate version.

Example:

```java
int affected = em.createQuery("""
    update versioned Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

The `versioned` keyword is a **Hibernate HQL extension**, not portable JPQL syntax. In compatible Hibernate ORM releases, it updates versions on affected entities instead of leaving versions untouched as default bulk updates do.

### 11.1. Benefits

- Concurrent transactions holding stale versions can detect conflicts on later updates.
- Incrementing versions aligns optimistic locking policies between bulk updates and managed updates across workflows.
- Avoids writing manual version-increment expressions in every query.

### 11.2. Limitations to Understand

- `update versioned` is still **bulk DML**, so it does not sync objects inside the persistence context.
- It does not invoke `@PreUpdate`/`@PostUpdate` per entity.
- It does not run per-row domain methods.
- It does not update all loaded caches/object graphs automatically.
- It does not automatically prove the caller validated business invariants or per-row expected versions.
- Hibernate restricts certain custom version types, such as custom `UserVersionType`; check docs for your exact version.

**Bumping the version on bulk-updated rows is not the same as checking a single request's expected version.** If a bulk query must update only rows matching an expected version, you still need an appropriate `WHERE` clause.

### 11.3. Identifying HQL-Dependent Queries

```sql
update versioned Product p set p.active = false
```

This is Hibernate-specific. Switching to another JPA provider will reject the query. Projects should document these queries in repositories/docs and test against the active Hibernate version.

## 12. Explicit Version Increment via Bulk `UPDATE`

An alternative for entities with **numeric versions** is incrementing version directly in `SET`:

```java
int affected = em.createQuery("""
    update Product p
    set p.active = false,
        p.version = p.version + 1
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This makes version column updates explicit. Still, evaluate:

- Is the version field a compatible numeric type?
- Do mapping, dialect, and query provider accept that version update expression?
- Timestamp/temporal versions cannot simply add `1` like numeric versions.
- Do all other write paths follow the same versioning rules?
- Multi-row updates can create business conflicts even if one SQL succeeds.

Avoid writing `version = version + 1` mechanically for every entity. In Hibernate, `update versioned` usually expresses intent more cleanly when HQL-specific behavior is acceptable and supported.

### 12.1. Adding an Expected Version Guard for a Single Row

If a request must update `Product#10` **only when version is 3**:

```java
int affected = em.createQuery("""
    update Product p
    set p.price = :price,
        p.version = p.version + 1
    where p.id = :id
      and p.version = :expectedVersion
    """)
    .setParameter("price", new BigDecimal("99.00"))
    .setParameter("id", 10L)
    .setParameter("expectedVersion", 3L)
    .executeUpdate();

if (affected == 0) {
    throw new OptimisticLockingFailureException(
        "Product changed concurrently"
    );
}
```

This is an explicit **optimistic conditional update** in DML. `OptimisticLockingFailureException` here is an illustrative name; use the appropriate application/framework exception.

Its advantage is atomically verifying expected version in `WHERE` and incrementing version in `SET` at the database. However:

- It remains a bulk path and skips entity callbacks.
- The persistence context can still go stale.
- Invariants tied to setters/domain methods must be enforced explicitly.
- Do not treat the affected count alone as proof that all other business rules hold.

## 13. Bulk `DELETE` and Optimistic Locking

With `EntityManager.remove(managedEntity)`, Hibernate can enforce optimistic locking on versioned entities; SQL can include a version predicate.

With bulk delete:

```java
int deleted = em.createQuery("""
    delete from Product p
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

The query deletes rows by predicate without automatically checking expected versions of individual managed entities as `remove(entity)` does.

### 13.1. Conditional Delete by Version When Needed

To delete a `Product` only at a specific expected version:

```java
int deleted = em.createQuery("""
    delete from Product p
    where p.id = :id
      and p.version = :expectedVersion
    """)
    .setParameter("id", id)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (deleted == 0) {
    // Row not found or version changed.
}
```

This protects that row's version condition, yet skips `@PreRemove` and entity `REMOVE` cascades. Account for foreign keys and audit requirements.

### 13.2. When an Entity Remains Managed After Bulk Delete

```java
Product product = em.find(Product.class, id);

em.createQuery("""
    delete from Product p where p.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();

// product remains a Java object in the persistence context
// unless cleared/detached.
```

The entity is deleted in the DB, yet `product` in the context can still appear managed with stale state. Reading getters returns stale data; mutating and flushing later will fail because the row no longer exists.

This is especially dangerous when code keeps using the deleted entity in subsequent workflow steps after bulk delete.

## 14. Lifecycle Callbacks: `@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove`

JPA supports entity callbacks and entity listeners:

```java
@PrePersist
void onCreate() { ... }

@PreUpdate
void onUpdate() { ... }

@PreRemove
void onRemove() { ... }

@PostUpdate
void afterUpdate() { ... }

@PostRemove
void afterRemove() { ... }
```

During individual managed entity operations, callbacks run according to lifecycle rules.

Example:

```java
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("100.00"));

// @PreUpdate / @PostUpdate may trigger
// while Hibernate updates the entity.
```

Yet with:

```java
em.createQuery("""
    update Product p
    set p.price = :price
    where p.id = :id
    """)
    .setParameter("price", new BigDecimal("100.00"))
    .setParameter("id", id)
    .executeUpdate();
```

Hibernate **does not invoke `@PreUpdate` / `@PostUpdate` on each matching `Product`**. Likewise, bulk delete does not invoke `@PreRemove`/`@PostRemove` per entity like `em.remove(entity)`.

### 14.1. Impact on `updatedAt`

An entity with:

```java
@PreUpdate
void onUpdate() {
    this.updatedAt = Instant.now();
}
```

updates `updatedAt` on managed updates. In bulk updates, the callback **never runs**, so omitting `updatedAt` leaves the old timestamp intact.

Set it explicitly:

```java
Instant now = clock.instant();

em.createQuery("""
    update Product p
    set p.active = false,
        p.updatedAt = :now
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("now", now)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Here the application sets the audit timestamp explicitly in bulk DML rather than relying on callbacks.

### 14.2. Impact on Domain Events

If `@PreUpdate` or `@PostUpdate` records business events, bulk updates **bypass** that path. Downstream systems will miss events even though the database changed.

A more resilient design writes required outbox/audit rows explicitly inside the bulk transaction or models batch change events.

Never place HTTP calls, message publishing, or emails inside callbacks expecting every SQL path to trigger them. Nor can database transactions roll back side effects already emitted externally.

### 14.3. Hibernate Envers or Infrastructure Listeners

Some systems use Hibernate Envers, listeners, or interceptors to record audit history from entity lifecycle events. Bulk HQL DML generally **does not emit per-entity lifecycle events like individual entity updates/deletes**, so per-row audit revisions will not be created automatically via that path.

When auditing is mandatory, verify the exact audit mechanism in use. You may need separate SQL/outbox audit writes or to avoid bulk paths for that operation.

### 14.4. Database Triggers Still Fire

Distinguish **entity callbacks** from **database triggers**:

- `@PreUpdate` is a Java/JPA-side callback.
- `BEFORE UPDATE` / `AFTER UPDATE` triggers are database-side logic.

Bulk SQL executes directly at the database, so DB triggers still run per DB rules. However, triggers do not update Java objects inside the persistence context.

If a trigger modifies `updated_at` or computed columns, loaded entities become stale and need refreshing/reloading.

## 15. Cascades and `orphanRemoval` During Bulk `DELETE`

Suppose:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.REMOVE,
        orphanRemoval = true
    )
    private List<OrderLine> lines;
}
```

When using:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
em.remove(order);
```

Hibernate follows the entity removal path: cascading `REMOVE` to lines per mapping, invoking related callbacks, and ordering deletes to satisfy FKs.

Yet with:

```java
em.createQuery("""
    delete from PurchaseOrder o
    where o.status = 'DRAFT'
    """).executeUpdate();
```

bulk delete **is not equivalent to calling `em.remove()` on each `PurchaseOrder`**, so cascade `REMOVE` and orphan removal do not run via the entity lifecycle.

### 15.1. Foreign Key Errors Can Occur

If `order_lines.order_id` references `purchase_orders.id` via an FK without `ON DELETE CASCADE` and lines exist, the database rejects deleting the order.

Example:

```text
DELETE purchase_orders WHERE status = 'DRAFT'
    |
    +--> FK from order_lines to purchase_orders
    |
    +--> constraint violation
```

Hibernate HQL bulk delete on an entity with inheritance or secondary tables may emit multiple SQL statements to remove rows mapped to **the target entity itself**. That does not mean independent child associations automatically cascade like `remove(entity)`.

### 15.2. DB-Level `ON DELETE CASCADE` Differs from JPA Cascade

If the schema defines:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

the database automatically deletes order lines when the order row is deleted via bulk SQL.

However:

- DB cascades do not invoke Java `@PreRemove` callbacks.
- Hibernate's persistence context does not automatically know child rows were deleted by the DB.
- Child/audit domain events are not emitted.
- Soft-delete policies require separate handling.

### 15.3. Does Bulk `DELETE` Enforce Domain Invariants?

No. A statement:

```sql
delete from PurchaseOrder o where o.status = 'DRAFT'
```

does not call `order.canBeDeleted()` on each order. If deletion rules depend on payments, shipments, retention periods, audits, or other states, express them via query predicates and constraints, or use the entity lifecycle path.

**Bulk `DELETE` is a business and data decision**, not merely a SQL optimization.

## 16. Inheritance Mapping and Actual SQL Statement Counts

Hibernate supports inheritance strategies such as:

- `SINGLE_TABLE`: multiple subtypes share one table.
- `JOINED`: base class and subtypes have separate tables.
- `TABLE_PER_CLASS`: each concrete class has its own table per mapping.

Bulk updates/deletes on hierarchies produce different SQL:

- Under `SINGLE_TABLE`, it may touch one table.
- Under `JOINED`, deleting an entity may touch multiple tables or use a multi-table mutation strategy.
- Under `TABLE_PER_CLASS`, polymorphic queries may span multiple tables.

Hibernate includes multi-table bulk mutation strategies, sometimes using temporary tables or alternative mechanisms depending on dialect/version.

### 16.1. What Does `executeUpdate()` Return?

`int affected = query.executeUpdate();` should not be interpreted mechanically as the sum of **physical rows** modified across all statements Hibernate executed.

Especially with multi-table inheritance mappings, Hibernate reports the number of **entity instances** affected per bulk semantics, whereas physical SQL statements and row counts differ.

For instance, deleting 10 entities in a `JOINED` hierarchy deletes rows from both base and subtype tables. Do not sum per-statement SQL row counts assuming they equal entity counts.

### 16.2. Precision of Affected Counts

Even on a single table, "rows matching `WHERE`" and "rows whose values actually changed" can differ by database/driver. An `UPDATE` setting the exact same value can still count as an affected row.

If business logic needs an exact transition count (e.g., counting only products switching from active to inactive), include the prior state predicate in `WHERE`:

```java
int affected = em.createQuery("""
    update Product p
    set p.active = false
    where p.active = true
      and p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This restricts the affected set to rows actually transitioning under the required rule.

## 17. Bulk `INSERT` in HQL

Traditional standard JPQL lacks a general portable syntax like `INSERT INTO Entity ... SELECT ...`. Hibernate HQL supports bulk insert forms, such as insert-select, depending on version and dialect.

Conceptual example:

```sql
insert into ProductArchive (id, name, archivedAt)
select p.id, p.name, current_timestamp
from Product p
where p.active = false
```

Ensure `ProductArchive` and its mapped attributes exist, types match, ID policies are valid, and your HQL version supports the syntax.

### 17.1. Bulk `INSERT` Differs from `persist()`

```java
ProductArchive archive = new ProductArchive(...);
em.persist(archive);
```

`persist` places an entity into the persistence context and runs lifecycle callbacks such as `@PrePersist` per standard semantics.

Bulk `INSERT` inserts rows directly via DML without instantiating managed Java objects per row or calling `@PrePersist` per object.

If archive rows need generated IDs, audit fields, or business invariants, model them directly in the query/schema or use the entity-based path.

### 17.2. Not All ID Generators Behave Equally

Entity `persist` ID allocation may use sequences, pooled optimizers, identity columns, or custom generators. Bulk insert-select has specific ID generation constraints; never assume every ID strategy usable with `persist` works identically in bulk DML.

Check your Hibernate version docs, ID mapping, and database dialect before using HQL bulk insert in production.

## 18. `FlushMode` and Auto-Flush with Bulk DML

Hibernate supports flush modes such as `AUTO`, `COMMIT`, and native modes.

In `AUTO` mode, Hibernate can auto-flush relevant pending changes before running a query to ensure consistent query results. Yet when mixing multiple write steps, the least ambiguous approach is an explicit boundary:

```java
em.flush();
int count = em.createQuery(bulkHql).executeUpdate();
em.clear();
```

This is an intentional pattern, not a blind rule that "every bulk query must call `flush` and `clear`" regardless of context.

### 18.1. When There Are No Managed Changes

If a transaction runs only a single bulk update and loaded no entities beforehand:

```java
@Transactional
public int deactivateBefore(Instant cutoff) {
    return em.createQuery("""
        update Product p
        set p.active = false
        where p.discontinuedAt < :cutoff
        """)
        .setParameter("cutoff", cutoff)
        .executeUpdate();
}
```

With no pending context state, explicit flush/clear adds little value. A dedicated bulk-only unit of work in a clean context is often the simplest design.

### 18.2. Manual Flush Mode Risks Dropping Pending Updates

If a Hibernate `Session` is set to `FlushMode.MANUAL`, never assume commit automatically flushes pending entity changes. Mixing managed operations with bulk DML under `MANUAL` requires careful tracking of explicit flushes; otherwise behavior becomes unpredictable.

Do not change flush mode merely to make bulk updates "faster" without understanding transaction and query semantics.

## 19. Use Explicit Transaction Boundaries

Bulk DML modifies the database directly, yet it is **not an independent auto-committed transaction by default**.

Example:

```java
@Transactional
public int archiveExpired(Instant cutoff) {
    int changed = em.createQuery("""
        update Product p
        set p.active = false,
            p.updatedAt = :now
        where p.active = true
          and p.discontinuedAt < :cutoff
        """)
        .setParameter("now", Instant.now())
        .setParameter("cutoff", cutoff)
        .executeUpdate();

    saveAuditBatchSummary(changed);

    return changed;
}
```

If `saveAuditBatchSummary` writes to the same database transaction and fails causing rollback, the bulk update rolls back too. Bulk DML stays inside the ACID boundary of its enclosing transaction.

### 19.1. Flush Is Not Commit

Even after bulk SQL executes and `executeUpdate()` returns an affected count, the transaction has not committed yet. A subsequent exception or rollback cancels those changes.

### 19.2. Long Transactions and Locking

A bulk `UPDATE` touching hundreds of thousands of rows can hold locks, generate large WAL/undo logs, block concurrent transactions, or trigger deadlocks. Fewer statements do not mean "instantaneous and harmless."

Consider:

- Does the `WHERE` clause have appropriate indexes?
- Is it needlessly updating the entire table?
- How long will the transaction hold locks?
- Can work be chunked if business rules permit partial commits?
- Are retries needed on deadlocks/serialization failures?
- Are replication/CDC/audit pipelines impacted?

## 20. Bulk DML and Caching: First-Level vs. Second-Level

Hibernate has multiple state-caching layers:

1. **Persistence context / first-level cache**: tied to a `Session`/`EntityManager`, holding managed objects and the identity map.
2. **Second-level cache (L2)**: optional shared cache across `Session`s.
3. **Query cache**: optional cache storing query results and metadata.

Bulk HQL/JPQL acts directly on the DB. Most critically:

**The first-level cache is never automatically updated by bulk queries.** It continues holding stale managed entities until refreshed, cleared, detached, or closed.

### 20.1. Hibernate Invalidates Caches for HQL Mutations

Hibernate clears/invalidates relevant cache regions and query timestamps when running bulk HQL/JPQL mutations to reduce cross-session stale cache reads, depending on mapping and version.

However, never assume:

- Every custom cache implementation is automatically invalidated.
- External native SQL updates outside Hibernate auto-update caches.
- L2 invalidation refreshes managed objects already inside the current `Session`.
- All query cache entries behave identically with custom cache regions, filters, or tenants.

### 20.2. Native SQL Requires Synchronized Query Spaces

With native SQL, Hibernate may lack table/entity metadata needed for accurate cache invalidation, especially with views, stored procedures, or unmapped tables.

Hibernate native APIs allow declaring synchronized entity/query spaces on `NativeQuery` where supported. Check your exact API and dialect.

If the app writes via raw JDBC or external jobs outside Hibernate, design explicit cache eviction/invalidation policies; never assume Hibernate detects external writers automatically.

### 20.3. Cache Eviction Does Not Refresh the Persistence Context

`em.getEntityManagerFactory().getCache().evict(Product.class);` targets the L2 cache, yet **does not synchronize managed `Product` instances** already inside an `EntityManager`.

To fix stale Java objects after a bulk update, handle the context via refresh, clear, or reload.

## 21. Soft Delete and Bulk `DELETE`/`UPDATE`

Many applications avoid physical deletes by setting flags:

```java
private boolean deleted;
private Instant deletedAt;
```

A bulk update for soft deletion:

```java
em.createQuery("""
    update Product p
    set p.deleted = true,
        p.deletedAt = :now
    where p.id in :ids
    """)
    .setParameter("now", now)
    .setParameter("ids", ids)
    .executeUpdate();
```

Here the application updates soft-delete columns explicitly. Remember:

- `@PreRemove` is not called, since this is a bulk `UPDATE`.
- `@PreUpdate` is not called per entity either.
- Version does not auto-increment unless the query/extension handles it.
- Already-loaded managed `Product`s may still report `deleted=false`.
- All subsequent queries must apply the deleted-row filter policy properly.

### 21.1. Hibernate `@SoftDelete` and Custom `@SQLDelete`

Hibernate versions may support soft-delete mappings such as `@SoftDelete` or custom SQL deletes via `@SQLDelete`. These annotations have distinct semantics across entity removal, HQL mutations, and generated SQL.

**Do not assume a bulk HQL `DELETE` invokes the same Java/custom SQL logic as removing entities individually.** Verify your Hibernate version, actual mapping, and SQL generated for bulk `DELETE`.

If physical deletion must be strictly forbidden, enforce permissions at services, query paths, native SQL, schema privileges, and tests—never rely solely on one annotation while allowing arbitrary bulk deletes.

### 21.2. Filters, Multi-Tenancy, and Soft-Delete Predicates

Multi-tenant apps or data-visibility rules may use filters, discriminators, tenant mappings, or SQL restrictions.

A bulk DML missing tenant scoping can cause severe damage if the framework does not inject the predicate automatically as assumed.

Example with explicit tenant scoping:

```java
int changed = em.createQuery("""
    update Product p
    set p.active = false
    where p.tenantId = :tenantId
      and p.discontinuedAt < :cutoff
    """)
    .setParameter("tenantId", tenantId)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This example assumes `Product` has a `tenantId` attribute. Test against your project's exact tenant mapping; never assume filters apply uniformly to `SELECT`, bulk HQL, and native SQL across all versions.

## 22. Spring Data JPA `@Modifying` and Bulk DML

Spring Data JPA supports DML queries via `@Query` paired with `@Modifying`:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Modifying
    @Query("""
        update Product p
        set p.active = false
        where p.active = true
          and p.discontinuedAt < :cutoff
        """)
    int deactivateExpired(@Param("cutoff") Instant cutoff);
}
```

`@Modifying` tells Spring Data that the method runs a DML statement rather than a standard `SELECT`.

### 22.1. `@Modifying` Does Not Sync Managed Entities

`@Modifying` does not turn a bulk update into `save(entity)`, does not invoke per-entity callbacks, and does not auto-increment optimistic versions.

A service calling this repository method inside a transaction must still manage stale state on previously loaded `Product`s.

### 22.2. `flushAutomatically` and `clearAutomatically`

Spring Data JPA offers these attributes:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
int deactivateExpired(@Param("cutoff") Instant cutoff);
```

Typical behavior:

- `flushAutomatically = true`: flushes `EntityManager` before running the modifying query.
- `clearAutomatically = true`: clears `EntityManager` after running the modifying query.

This implements the flush–bulk–clear pattern declaratively.

### 22.3. Why Should `clearAutomatically` Not Be Enabled Indiscriminately?

Clearing after DML detaches all managed entities in the transaction, including objects **unrelated** to the query. If a larger service is mutating other objects waiting for commit-time dirty checking, clearing can discard unflushed changes.

Therefore:

- Enable flush/clear when the use case and transaction boundary genuinely call for them.
- Do not add `clearAutomatically = true` blindly to every repository method.
- Ideally run bulk methods inside dedicated transactions avoiding large concurrent managed graphs.
- When the service needs fresh data afterward, reload in a suitable context after the bulk step.

### 22.4. Service-Layer Transactions

Example:

```java
@Service
public class CatalogMaintenanceService {

    private final ProductRepository repository;

    public CatalogMaintenanceService(
            ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int deactivateExpired(Instant cutoff) {
        return repository.deactivateExpired(cutoff);
    }
}
```

The transaction manager ensures DML executes inside an appropriate transaction. Do not rely on individual repository methods creating ad-hoc boundaries misaligned with business units of work. When multiple DB steps require atomicity, place `@Transactional` at the application service/use-case layer.

`@Transactional(readOnly = true)` is inappropriate for bulk update methods; Hibernate integration may switch flush modes or mark connections read-only.

## 23. Spring Data Delete Methods: Derived Deletes vs. `@Modifying` Bulk Deletes

Distinguish **derived delete methods** from **`@Modifying` bulk delete queries**.

Example:

```java
long deleteByStatus(String status);
```

Depending on the Spring Data JPA version, a derived delete query may fetch entities first and delete them individually so lifecycle callbacks and cascades apply.

By contrast:

```java
@Modifying
@Query("""
    delete from PurchaseOrder o
    where o.status = :status
    """)
int bulkDeleteByStatus(@Param("status") String status);
```

executes bulk DML via `executeUpdate()`, bypassing per-entity removal callbacks.

**Having `delete` in the method name is not enough to infer semantics.** Inspect Spring Data query derivation, annotations, and generated SQL.

If business logic depends on `@PreRemove` or cascades, use the entity removal path. If intentional direct bulk deletion is desired, design FKs, auditing, caches, and context management accordingly.

## 24. When to Prefer Entity Updates Over Bulk Updates

Bulk updates fit when:

- The mutation rule is expressible via a `WHERE` predicate and `SET` expressions.
- No per-entity domain method calls are needed.
- No per-entity callbacks/listeners are needed.
- No entity-lifecycle cascades or orphan removal are needed.
- Versioning, auditing, caching, and transactions are explicitly designed.
- Large row counts make loading individual entities wasteful.
- The affected set is well defined and direct SQL semantics are acceptable.

Conversely, prefer the managed entity path when:

- Each entity enforces complex invariants.
- Domain methods must compute new states.
- `@PreUpdate` / `@PreRemove` or per-entity events are required.
- Mapped cascade removal is required.
- Entity-level optimistic locking is mandatory and shouldn't be duplicated in DML.
- Entities need individualized processing logic.
- Entity counts are moderate and JDBC batching suffices.

### 24.1. JDBC Batching as a Middle Ground

When callbacks and versions must be preserved across many entities, you can pair entity loops with JDBC batching:

```java
for (int i = 0; i < products.size(); i++) {
    products.get(i).deactivate();

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}
```

This snippet is illustrative only; calling `clear()` detaches the remaining `Product`s in `products` if all were preloaded, so the loop above is **not a complete batch design**.

A sound batch design loads chunks within the active context, mutates the chunk's entities, flushes/clears, and loads the next chunk—or uses stateless/bulk paths when appropriate.

### 24.2. `StatelessSession` Differs from Bulk DML

Hibernate's `StatelessSession` is a separate API with different persistence-context/lifecycle semantics from stateful `Session` aimed at bulk operations; it is not a way to "disable dirty checking while keeping all normal callbacks and cascades."

Before adopting it, check its API and limitations in your Hibernate version. Never treat `StatelessSession` as automatically equivalent to the managed entity path.

## 25. Example of Better-Bounded Managed Batching

A chunked approach:

```java
@Transactional
public void deactivateIds(List<Long> ids) {
    int chunkSize = 50;

    for (int from = 0; from < ids.size(); from += chunkSize) {
        List<Long> chunkIds = ids.subList(
            from,
            Math.min(from + chunkSize, ids.size())
        );

        List<Product> chunk = em.createQuery("""
            select p
            from Product p
            where p.id in :ids
            """, Product.class)
            .setParameter("ids", chunkIds)
            .getResultList();

        for (Product product : chunk) {
            product.deactivate();
        }

        em.flush();
        em.clear();
    }
}
```

Benefits:

- Entities in each chunk are managed during mutation.
- Callbacks and versions work through the standard entity update path.
- Persistence context memory is freed after every chunk.
- Avoids holding all entities for the whole batch in memory.

Limitations:

- This remains a single transaction if `@Transactional` wraps the whole method; each `flush()`/`clear()` **is not a separate commit**.
- If the transaction fails at the end, previously flushed SQL still rolls back.
- For massive row counts, the single transaction can still grow too long.
- Version conflicts, retries, and ordering must be handled.
- Associations/constraints must be checked per domain rules.

If per-chunk commits are allowed, establish **real** transaction boundaries per chunk, accept partial progress, and build idempotency/checkpointing.

## 26. Bulk `DELETE` and Shared Referenced Data

Suppose `Product` is referenced by many `OrderLine`s. A bulk delete on `Product`:

```java
em.createQuery("""
    delete from Product p
    where p.active = false
    """).executeUpdate();
```

may violate the FK from `order_lines.product_id` to `products.id`. That failure is proper if the domain forbids deleting products that have appeared in orders.

Do not "fix" this by enabling `ON DELETE CASCADE` on order lines if doing so erases order history. Instead:

- Mark `Product` inactive/archived.
- Separate the product catalog from snapshot product fields inside order lines.
- Implement an explicit retention/purge policy.
- Delete only products verified unreferenced via query/constraints.

Bulk `DELETE` **does not know** which entities have independent lifecycles or are shared across aggregates.

## 27. Audit Strategies When Bulk Updates Are Required

If the system requires change auditing, decide the required granularity:

### 27.1. Row-Level Auditing

You need before/after details for every `Product`. Simple bulk updates skip per-entity audit callbacks. Possible solutions include:

- Entity lifecycle path when row counts are moderate.
- Database triggers writing audit rows.
- DB-specific SQL with `RETURNING`/CTEs capturing affected rows.
- Pre-change snapshot/temporary tables within strict transaction boundaries.
- CDC/outbox architectures with clear semantics.

### 27.2. Job-Level Auditing

If recording "job 123 deactivated N products before date X" suffices, write a batch audit record in the same transaction:

```java
int affected = em.createQuery("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
      and p.active = true
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();

em.persist(new MaintenanceAudit(
    jobId,
    "DEACTIVATE_DISCONTINUED",
    affected,
    clock.instant()
));
```

`MaintenanceAudit` is an application-defined entity. This does not track per-`Product` history; it records the bulk job operation.

**Establish the audit contract before replacing an entity loop with bulk DML**; never treat losing callbacks as a minor detail.

## 28. DML and Query Visibility Within the Same Transaction

After a bulk update, an aggregate JPQL query hitting the database sees the updated SQL state within the same transaction:

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();

Long activeCount = em.createQuery("""
    select count(p)
    from Product p
    where p.active = true
    """, Long.class)
    .getSingleResult();
```

Yet a previously loaded managed `Product` can still report `active=true`.

Distinguish clearly:

- **Database-evaluated aggregate queries:** reflect bulk SQL state inside the current transaction.
- **Getters on older managed objects:** read stale first-level cache state.
- **Other transactions:** visibility depends on commit and isolation levels.
- **Second-level/query caches:** follow separate invalidation rules, not replacing context refresh.

Never use a Java getter read to claim the database missed the SQL, nor use an accurate aggregate query to claim every managed entity is synchronized.

## 29. Bulk DML and Optimistic Conflicts Across Concurrent Transactions

Two transactions may run bulk updates concurrently. If both use ordinary predicates:

```sql
UPDATE products SET active = false WHERE id = 10;
UPDATE products SET price = 90 WHERE id = 10;
```

the database executes them under its locking/isolation rules. However, **entity-level `@Version` optimistic locking does not apply automatically** unless queries check and increment version appropriately.

### 29.1. When to Use Expected-State Predicates?

Example transitioning only from `ACTIVE` to `ARCHIVED`:

```java
int count = em.createQuery("""
    update Product p
    set p.status = 'ARCHIVED'
    where p.id = :id
      and p.status = 'ACTIVE'
    """)
    .setParameter("id", id)
    .executeUpdate();

if (count != 1) {
    // No row met the transition condition.
}
```

This assumes `Product` has a `status` attribute. Such **conditional updates** guard simple state transitions at the database, though they do not replace versioning if unrelated edits must also count as conflicts.

### 29.2. Deadlocks and Serialization Failures

Multi-row bulk updates can contend for locks with other transactions. If the DB detects a deadlock or serialization failure, roll back and consider retrying **the entire transaction** in a fresh context.

Never catch the exception, reuse the failed `EntityManager`/`Session` for another bulk query, and try to commit.

## 30. HQL Bulk `UPDATE` with Associations: Query and Subquery Limits

Bulk HQL/JPQL updates/deletes follow a different grammar from `SELECT`. Never write arbitrary joins in `UPDATE`/`DELETE` assuming all `SELECT` joins are valid on DML roots.

Example updating `Product`s belonging to a `Category` code:

```java
int changed = em.createQuery("""
    update Product p
    set p.active = false
    where p.category.id in (
        select c.id
        from Category c
        where c.code = :code
    )
    """)
    .setParameter("code", code)
    .executeUpdate();
```

Subqueries express relational conditions without loading entities row by row, yet exact JPQL/HQL syntax and database/dialect support must be verified per version.

### 30.1. Do Not Confuse Association Traversal with Lifecycle Cascades

Bulk DML can reference relations in `WHERE`, yet that does not cause Hibernate to cascade updates to related entities or fire their callbacks.

### 30.2. Actual SQL May Span Multiple Statements

When updating/deleting across inheritance hierarchies or multi-table mappings, Hibernate may execute multiple SQL statements for a single HQL statement. That still does not turn the operation into entity-by-entity lifecycle processing.

## 31. When Should You Choose a Bulk-Only Unit of Work?

A clean model for maintenance jobs:

```text
BEGIN TRANSACTION
    |
    +-- HQL bulk UPDATE/DELETE
    |
    +-- INSERT maintenance audit/outbox summary
    |
    +-- COMMIT
    |
    v
Context closes; subsequent requests load fresh data
```

If managed entities are unnecessary in the same transaction, you never create stale context state requiring cleanup.

Example:

```java
@Service
public class ProductMaintenanceService {

    private final EntityManager em;
    private final Clock clock;

    public ProductMaintenanceService(
            EntityManager em,
            Clock clock) {
        this.em = em;
        this.clock = clock;
    }

    @Transactional
    public int deactivate(Instant cutoff) {
        Instant now = clock.instant();

        return em.createQuery("""
            update Product p
            set p.active = false,
                p.updatedAt = :now
            where p.active = true
              and p.discontinuedAt < :cutoff
            """)
            .setParameter("now", now)
            .setParameter("cutoff", cutoff)
            .executeUpdate();
    }
}
```

Assumptions in this example:

- No per-entity callbacks are required.
- Versioning/concurrency policy is accounted for (e.g., adding HQL `versioned` or explicit version sets if needed).
- Query scope (tenant/visibility) is accurate.
- Database constraints align.
- No stale managed `Product` state is read afterward.
- Audit/event records are written explicitly if business rules require them.

## 32. Planning a Migration from an Entity Loop to Bulk DML

Suppose current code is:

```java
for (Product product : products) {
    product.deactivate();
}
```

Before replacing it with:

```java
update Product p set p.active = false where ...
```

investigate behavioral differences:

1. Does `deactivate()` enforce any invariants?
2. Does `@PreUpdate` populate audit fields?
3. Do entity listeners emit domain events or write audit logs?
4. Is `@Version` used to detect conflicts?
5. Are association cascades or collection lifecycles involved?
6. Must caches outside Hibernate be invalidated?
7. Do tenant, soft-delete, or filter rules apply?
8. Should certain rows be excluded based on current state?
9. Is the list of modified row IDs required as output?
10. Can the entire batch roll back if one row violates a constraint?
11. Is partial success/chunk processing required?
12. What SQL will your Hibernate version and dialect emit?

Once required semantics are identified, you can design a bulk query that is **business-equivalent**, not merely syntactically similar.

## 33. Testing Bulk DML: Check More Than the Affected Count

Proper tests verify **database state, context state, and concurrency**.

### 33.1. Testing Stale State

1. Open a transaction and load `Product#10`.
2. Run a bulk update setting `active=false`.
3. Verify `product.isActive()` can still return `true` before refresh/clear.
4. Refresh or clear + reload.
5. Verify fresh database state is read.

### 33.2. Testing Versioning

1. Load `Product` at version 3.
2. Run a standard bulk update.
3. Observe whether version incremented.
4. Repeat with `update versioned` or explicit version increment.
5. Verify a concurrent transaction holding the stale version encounters the expected optimistic conflict.

### 33.3. Testing Callbacks

Use a listener counting `@PreUpdate` / `@PreRemove` invocations in tests. Compare:

- Managed entity update/remove.
- Bulk update/delete over the same number of rows.

Expect the bulk path not to emit per-entity lifecycle callbacks.

### 33.4. Testing FKs and Cascades

Create an `Order` with `OrderLine`s. Compare `em.remove(order)` against bulk `delete PurchaseOrder`, verifying FK/`ON DELETE CASCADE` behavior and callbacks under the real schema.

### 33.5. Testing Spring `@Modifying`

With `flushAutomatically` and `clearAutomatically`:

- Place pending managed changes before the query.
- Verify whether stale entities remain in the context afterward.
- Verify intended changes were flushed.
- Check for changes lost due to clear.
- Check for unintended dirty state flushed prematurely before the query.

### 33.6. Testing Auditing and Caching

Use integration tests with the real database and cache configuration to verify audit rows, L2/query cache invalidation, and read-after-bulk behavior.

### 33.7. Testing on a Production-Equivalent Database

H2 or in-memory databases can differ in FK, locking, and SQL semantics from PostgreSQL, MySQL, or Oracle. Especially for multi-table bulk mutations, versioned updates, temp tables, and transaction locks, run tests on the matching dialect and database.

## 34. Common Issues and How to Handle Them

| Symptom | Common cause | Resolution |
|---|---|---|
| Bulk `UPDATE` succeeds, yet getter returns old value | Managed object in first-level cache is stale | Refresh, clear + reload, or separate transaction |
| Second `find()` still returns old value | Identity map returns the existing object | Clear/refresh or use a fresh context |
| Post-bulk managed update overwrites changed columns | Stale managed snapshot, un-incremented version | Explicit version policy; avoid mixing stale state |
| Version stays unchanged after bulk | Bulk update skips per-entity versioning by default | Use HQL `update versioned` or explicit version increment |
| `@PreUpdate` does not run | Bulk DML bypasses entity lifecycle | Set audit fields in DML or use dedicated audit strategy |
| `@PreRemove` does not run | Bulk `DELETE` skips per-row `remove(entity)` | Use entity removal path if callback is mandatory |
| Bulk `DELETE` fails with FK violation | Child rows still reference root | Design domain-aligned cleanup or `ON DELETE` policy |
| Deleting order unexpectedly wipes data | Overly broad DB `ON DELETE CASCADE` | Audit FKs and ownership before bulk delete |
| `clear()` drops unsaved edits | Cleared before flushing | Flush intentionally before clear; separate workflows |
| `refresh()` discards recent setter calls | Refresh overwrites in-memory state | Do not refresh when unsaved edits must be kept |
| Update job creates no audit revisions | Auditing relies on entity listeners | Use SQL/outbox/trigger auditing or entity path |
| Evicting L2 cache leaves object stale | First-level cache is separate from L2 | Handle the `EntityManager` context |
| Affected count differs from physical rows | Multi-table inheritance/DB semantics | Understand logical counts and actual SQL |
| Query runs slowly/locks many rows | Large bulk update in a long transaction | Add indexes, chunk, schedule off-peak, monitor |
| Native SQL leaves cache out of sync | Missing synchronized spaces/invalidation | Declare query spaces or evict cache |
| Bulk query hits wrong tenant | Missing tenant scope in `WHERE`/filters | Explicit tenant predicate and integration tests |
| Spring `@Modifying` in `readOnly` transaction | Transaction manager/provider optimizes for reads | Configure a writable transaction |
| No events published on bulk update | Events emitted only from domain methods/callbacks | Explicit outbox/batch event policy |

## 35. Decision Matrix: Which Approach Fits?

| Requirement | Typically suitable approach |
|---|---|
| Update one aggregate with complex invariants | Load managed root, call domain methods, flush/commit |
| Deactivate many rows under a simple predicate | HQL bulk `UPDATE` with explicit audit/version policy |
| Delete root needing child cascades/callbacks | `EntityManager.remove(root)` per mapping |
| Purge large data with FKs handled and no callbacks needed | Bulk `DELETE` with transaction and schema policies |
| Advance version on bulk-updated rows | HQL `update versioned` or verified explicit increment |
| Update only if expected version still matches | Conditional DML `WHERE id + expectedVersion` and check count |
| Per-entity auditing required | Entity lifecycle or dedicated DB audit/CDC/SQL |
| Job-level auditing sufficient | Bulk DML + one audit summary record |
| Context already holds many loaded entities | Intentional flush; bulk; clear/refresh/reload |
| Project uses Spring Data JPA | `@Modifying` with explicit transaction boundaries |
| Optimize while keeping per-entity callbacks/versioning | Chunked managed-entity batching |
| Need DB-specific `RETURNING`/advanced mutations | Native SQL with known provider/dialect and cache control |

## 36. Practice Exercises

### Exercise 1: Stale State

`Product#10` currently has `active=true`. Within the same `EntityManager`:

```java
Product p = em.find(Product.class, 10L);

em.createQuery("""
    update Product x set x.active = false where x.id = 10
    """).executeUpdate();

System.out.println(p.isActive());
```

**Question:** Is this guaranteed to print `false`?

**Explanation:** No. `p` is an already-loaded managed instance; bulk queries do not update object fields in memory. It may still print `true`. Use `refresh(p)` or clear + reload to fetch fresh state from the database.

### Exercise 2: Unchanged Version

`Product#10` has version 3. Bulk query:

```sql
update Product p set p.price = 100 where p.id = 10
```

**Question:** Can you assume version becomes 4?

**Explanation:** No. Default bulk `UPDATE` does not apply per-entity version increments. Use HQL `update versioned` or set version intentionally if required.

### Exercise 3: Callbacks

Entity defines:

```java
@PreUpdate
void audit() { updatedAt = Instant.now(); }
```

Bulk query:

```sql
update Product p set p.active = false where p.active = true
```

**Question:** Is `updatedAt` guaranteed to update on every row?

**Explanation:** Not via JPA callbacks. Set the field explicitly in the query, or rely on a database trigger/other audit mechanism.

### Exercise 4: `CascadeType.REMOVE`

`Order` holds `OrderLine`s with `cascade = REMOVE`. Bulk delete runs:

```sql
delete from PurchaseOrder o where o.status = 'DRAFT'
```

**Question:** Does Hibernate call `remove(line)` and `@PreRemove` for each line?

**Explanation:** No. Bulk delete does not traverse the entity removal lifecycle. FKs or DB cascades determine physical deletion, and callbacks do not run.

### Exercise 5: Flush–Bulk–Clear

Inside a transaction:

```java
Product p = em.find(Product.class, 10L);
p.changePrice(new BigDecimal("200.00"));

em.createQuery("""
    update Product x set x.active = false where x.id = 11
    """).executeUpdate();

em.clear();
```

**Question:** Will `Product#10`'s new price be saved?

**Explanation:** It depends on whether the change was flushed before `clear()`. If still pending, `clear` detaches the entity and the edit can be lost. Flush explicitly before bulk/clear at the appropriate boundary when changes must be preserved.

### Exercise 6: Optimistic Conditional Update

```java
int n = em.createQuery("""
    update Product p
    set p.price = :price,
        p.version = p.version + 1
    where p.id = :id
      and p.version = :expectedVersion
    """)
    .setParameter("price", price)
    .setParameter("id", id)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();
```

**Question:** If `n == 0`, what can you conclude?

**Explanation:** Zero rows matched the predicate. Either the ID does not exist or the version changed. Handle via not-found/conflict policy; the query does not invoke `@PreUpdate`.

## 37. Workflow for Designing Safe Bulk DML

Before introducing bulk DML into a use case, clarify:

1. **Target:** which rows change, and by what criteria?
2. **Business rules:** are domain methods or per-entity validations required?
3. **Versioning:** must versions be incremented or expected versions checked?
4. **Callbacks:** do listeners update timestamps, audits, domain events, or cleanup?
5. **Cascades:** on deletion, must children be removed through entity lifecycles?
6. **Database constraints:** how do FKs, unique/check constraints, and triggers interact?
7. **Soft delete/tenant/filters:** is the query properly scoped?
8. **Persistence context:** are any entities already loaded or dirty in the transaction?
9. **Flush beforehand:** must pending managed edits reach the DB before bulk execution?
10. **Clear/refresh afterward:** will subsequent code use managed entities that could be stale?
11. **Caching:** do L2/query/custom caches or external writers require invalidation?
12. **Auditing/events:** how will row-level or job-level changes be recorded?
13. **Transactions:** does the bulk statement sit inside the proper atomic unit of work?
14. **Concurrency:** how are row locks, optimistic conflicts, deadlocks, and retries handled?
15. **Performance:** are `WHERE` columns indexed, is the SQL plan sound, and are batch sizes bounded?
16. **Tests:** have DB state, managed state, versions, callbacks, FKs, and rollbacks been verified on the real database?

A short query can modify millions of rows. Code brevity is no measure of low risk.

## 38. Key Takeaways

- **Bulk HQL/JPQL `UPDATE` and `DELETE` operate directly on the database**, not as an automatic loop over managed entities.
- **The persistence context does not auto-sync** after bulk DML: loaded managed objects can hold stale state even after the database updates.
- `find()` with the same ID in the same context usually returns the existing managed instance; refresh, clear + reload, or open a fresh context for current state.
- **Flush before bulk** when DML predicates depend on unsaved managed changes.
- **Clear after bulk** when stale managed state must not be reused; remember `clear` discards unflushed pending changes.
- **`@Version` does not auto-increment in default bulk updates** like managed entity updates; define an explicit versioning policy.
- Hibernate HQL offers the **`update versioned`** extension, yet it still skips entity callbacks and does not update the first-level cache.
- **Numeric version increments** plus `WHERE version = :expectedVersion` enable conditional bulk updates where supported by query/dialect.
- **`@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove` do not run per entity** in bulk DML.
- Lifecycle-based auditing like Hibernate Envers/listeners may not record per-row revisions for bulk mutations; design separate auditing.
- **Database triggers/constraints still apply** per actual SQL; they are distinct from JPA callbacks.
- **Cascade `REMOVE`, `orphanRemoval`, and domain methods do not run** like `remove(entity)` during bulk `DELETE`.
- **`ON DELETE CASCADE`** in the database deletes child rows without firing Java callbacks.
- **Bulk DML may emit multiple SQL statements** on multi-table inheritance mappings; affected counts need not equal total physical rows.
- **Second-level cache invalidation does not fix the first-level cache**. Native SQL/external writers require explicit synchronization policies.
- **Spring Data `@Modifying`** marks bulk queries; `flushAutomatically`/`clearAutomatically` implement flush–bulk–clear with context-wide side effects.
- **Soft delete, tenant filters, and authorization** must be verified on all DML paths, not only `SELECT` queries.
- Bulk DML fits simple set-based changes; the **managed entity path** fits when per-entity invariants, versions, callbacks, and cascades matter.
- All operations require proper **transaction boundaries**; successful bulk SQL does not mean committed.

**Conclusion:** Bulk DML is a powerful tool for large-scale writes, trading away many conveniences Hibernate provides on managed entities. Treat bulk updates and deletes as **a distinct data-modification path** with explicit policies for persistence context, versioning, callbacks, cascades, auditing, caching, and transactions. A safe design asks not only "does the `UPDATE` run fast?", but also "which entity-lifecycle guarantees were bypassed, and what mechanism replaces them?"
