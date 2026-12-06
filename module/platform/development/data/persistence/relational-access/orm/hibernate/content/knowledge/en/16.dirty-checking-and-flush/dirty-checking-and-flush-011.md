# Avoid Calling flush or clear Habitually Without a Clear Purpose

In Hibernate, a common design mistake is adding `entityManager.flush()` right after every `persist()`, `merge()`, or setter; or calling `entityManager.clear()` after every query thinking that "cleans the cache". Neither operation **is inherently wrong**. They only become harmful when developers do not clearly understand **the purpose, transaction boundaries, entity states, and consequences for pending changes**.

**`flush()`** instructs Hibernate to synchronize changes from the persistence context down to the database using the required SQL statements, without **committing the transaction**. **`clear()`** turns all entities in the persistence context into **detached** state and releases the corresponding management metadata; it **does not auto-flush beforehand** and can cause unsynchronized changes to no longer be written. Both intervene in **dirty checking** and **transactional write-behind** that Hibernate already coordinates automatically.

Proper code is usually shorter:

~~~java
@Transactional
public void changePrice(long productId, BigDecimal newPrice) {
    Product product = entityManager.find(Product.class, productId);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }
    product.changePrice(newPrice); // managed entity is dirty-checked
    // No need to call flush() or clear() out of habit.
}
~~~

At the end of the transaction, the transaction manager/Hibernate performs the appropriate flush and commits. That is the baseline usage to understand before optimizing or adding explicit flush/clear calls.

> **Scope:** Examples use `jakarta.persistence` and Hibernate ORM 6.x; with Hibernate 5, imports are typically `javax.persistence`. Spring examples are explicitly noted as Spring-managed, not mandatory JPA. Specifics of Hibernate flushing before queries, SQL batching, and auto-generated key timing depend on provider version, generator, flush mode, query API, and DB dialect. SQL statements in this article illustrate semantics, not the sole SQL form.

## 1. Five terms to keep separate

| Concept | Meaning | Does NOT mean |
|---|---|---|
| **Persistence context** | Set of managed entities, identity map, loaded state, and dirty/collection metadata. | Not a permanent shared cache across all sessions. |
| **Dirty checking** | Determines which managed state changed relative to baseline state or dirty metadata. | Not sending UPDATE immediately after every setter. |
| **Flush** | Synchronizes pending context changes into SQL within the transaction. | Does not confirm commit, close session, or detach entities. |
| **Clear** | Stops managing **all** entities in the context; references held in Java become detached. | Does not flush, roll back, delete DB rows, or clear second-level cache. |
| **Commit** | Confirms the database transaction per DB/transaction manager semantics. | Does not necessarily run only one SQL statement or detach Java objects right then. |

A quick view:

~~~text
find() / persist() / changePrice()
               |
               v
       Persistence Context
      (managed entity state)
               |
         Dirty Checking
               |
           flush()
               |
               v
       JDBC INSERT/UPDATE/DELETE
               |
          commit()
               |
               v
      DB transaction confirmed

clear()  --X--> managed state
           (detaches, does not auto-save)
~~~

While an entity remains managed, Hibernate has enough information to track it. Calling `clear()` intentionally breaks this management relationship. Calling `flush()` intentionally places a SQL synchronization point. Both should stem from concrete needs.

## 2. Running example model

Suppose a catalog management system has the table:

~~~sql
CREATE SEQUENCE product_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(15,2) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL
);
~~~

Entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "product")
@SequenceGenerator(
    name = "product_gen",
    sequenceName = "product_seq",
    allocationSize = 1
)
public class Product {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_gen"
    )
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 80)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Column(name = "unit_price", nullable = false, precision = 15, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "active", nullable = false)
    private boolean active = true;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Product() {}

    public Product(String sku, String displayName, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.displayName = Objects.requireNonNull(displayName);
        changePrice(price);
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public BigDecimal getUnitPrice() { return unitPrice; }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice);
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        unitPrice = newPrice;
    }

    public void rename(String name) {
        displayName = Objects.requireNonNull(name);
    }

    public void deactivate() { active = false; }
}
~~~

`@Version` provides optimistic locking: on an eligible entity update, Hibernate can use the loaded version to detect overwrites by another transaction. Here, having `@Version` helps explain why constraint or optimistic locking errors can surface at flush/commit, without changing the meaning of `flush()` and `clear()`.

## 3. Baseline scenario: edit managed entity only, call nothing extra

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product product = entityManager.find(Product.class, 42L);
if (product == null) {
    tx.rollback();
    throw new IllegalArgumentException("Product not found");
}

product.changePrice(new BigDecimal("120.00"));
tx.commit();
~~~

Assuming an application-managed `EntityManager` using a `RESOURCE_LOCAL` transaction. With a managed object, the logical flow is typically:

1. `find()` returns a managed entity (from persistence context, applicable cache, or SQL).
2. `changePrice()` updates the Java value; Hibernate retains loaded-state snapshot and dirty tracking info.
3. When the transaction commits, Hibernate flushes if needed, detects that price changed, and sends the SQL update.
4. The DB commits the transaction.

Illustrative SQL:

~~~sql
SELECT id, sku, display_name, unit_price, active, version
FROM product
WHERE id = 42;

UPDATE product
SET unit_price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

The update statement may include additional columns depending on `@DynamicUpdate`, metadata, and SQL shape. Key takeaway: **without any application call to `update()` or `flush()`, changes still save properly**.

### Why is there no need to flush right after a setter?

Because Hibernate is not designed so every setter = one SQL update. It collects final state in the context and synchronizes at flush boundaries. If the same entity is edited 3 times in a transaction:

~~~java
product.changePrice(new BigDecimal("110.00"));
product.rename("New Product Name");
product.changePrice(new BigDecimal("120.00"));
~~~

Hibernate usually only needs to update the **final state** at flush, not three updates corresponding to each Java line. Flushing after every setter forfeits coalescing and adds overhead.

## 4. What does `flush()` actually do?

`entityManager.flush()` requests synchronizing persistence context state with the database. Depending on mapping and pending operations, Hibernate can:

- Inspect loaded/current state and identify dirty fields on managed entities.
- Schedule/process insert/update/delete actions in Hibernate's `ActionQueue`.
- Write association/collection/join-table changes as needed.
- Perform optimistic-locking checks and let the database check applicable constraints at SQL execution time.
- Emit JDBC statements, possibly batched when eligible.
- Update internal tracking metadata after flush succeeds.

Example:

~~~java
tx.begin();
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("120.00"));

entityManager.flush();   // Can emit UPDATE here.

// Entity stays managed; transaction remains open.
product.rename("Updated Name");

tx.commit();             // May need another flush for the new name, then commits.
~~~

An explicit flush **does not close the door** on subsequent SQL. If code keeps modifying managed entities after flush, another flush may be needed before commit.

### Flush is not "sync everything to latest version"

Flush primarily flows **Java persistence context → database**. It does not pull fresh data from the database into all objects. To reload DB state into a managed entity when appropriate, use `refresh()`; to drop managed state, use `clear()`/`detach()`; each API has different consequences.

### Must flush always execute SQL?

No. If there are no pending changes needing synchronization, an explicit flush may send no updates, inserts, or deletes. Even so, it can still run inspection work and lifecycle hooks; do not add it as a "safety incantation" assuming zero cost.

## 5. Flush differs from commit: rollback after flush example

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("999.00"));

entityManager.flush(); // SQL UPDATE may have executed.
tx.rollback();          // UPDATE is undone in DB transaction.
~~~

After rollback, Java object `product` may still hold price `999.00`, yet the database row never committed that price. Do not take post-rollback object state as proof the DB persisted the data.

~~~text
Java state:  999.00
       |
     FLUSH
       |
DB transaction: UPDATE price=999.00 (uncommitted)
       |
    ROLLBACK
       |
Committed DB state: keeps old price
~~~

Thus, verifying transaction completion must rely on **commit outcome**, not "flush threw no exception". Errors can still occur at commit, such as deferred constraints, deadlocks, or connection drops rendering commit outcome uncertain.

### Transaction atomicity does not turn flush into a savepoint

Calling `flush()` and continuing with further operations does not mean the prior part committed "separately". To split transactions, design proper transaction boundaries. Flush does not create a nested commit unit, nor guarantee the ability to roll back only the later part by "undoing flush".

## 6. What does `clear()` actually do?

`entityManager.clear()` stops the persistence context from managing previously managed entities. Java references may still exist, yet those objects become detached from the current context.

~~~java
Product product = entityManager.find(Product.class, 42L);
System.out.println(entityManager.contains(product)); // true

entityManager.clear();

System.out.println(entityManager.contains(product)); // false
~~~

Entity/collection management tracking is released or detached from the context. Calling `find(Product.class, 42L)` after clear can make Hibernate return a different Java instance reloaded from DB/cache, rather than making the old `product` managed again.

### Clear is not a "delete data" operation

~~~java
entityManager.clear();
~~~

does not translate to:

~~~sql
DELETE FROM product;
~~~

Nor does it by default clear second-level cache or query cache. It affects only the **current persistence context**. Hence the name `clear()` can mislead if you do not know *what* it clears.

### Clear differs from close

`clear()` leaves the `EntityManager`/`Session` usable; `close()` terminates an application-managed `EntityManager`/`Session` per its semantics. In Spring/JTA, never call close manually on a framework-owned context.

## 7. Biggest risk: `clear()` before `flush()` discards changes

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("130.00"));

entityManager.clear(); // Detaches entity; unflushed changes may be dropped.
tx.commit();
~~~

Assuming no auto-flush occurred before clear, `product` changed its price in Java, yet because the entity became detached and the context no longer manages that pending dirty state, commit may emit no `UPDATE`. Developers observe "setter succeeded, transaction committed without error, yet DB did not update".

~~~text
Before:
  managed Product/42, DB price=100, Java price=100

Set price:
  managed Product/42, DB price=100, Java price=130

clear():
  detached Product/42, DB price=100, Java price=130

commit:
  no pending dirty update left for Product/42 to flush
~~~

### Practical rule

**If pending managed changes must be kept before clearing, ensure a proper synchronization boundary** — usually a successful `flush()` inside the transaction before `clear()`. However, do not turn that rule into "always call flush + clear after every operation": in normal CRUD flows, **clear is unnecessary**, so the pair is unnecessary too.

### Caution with newly `persist()`ed entities

~~~java
tx.begin();
Product newProduct = new Product(
    "SKU-NEW", "New Product", new BigDecimal("10.00")
);
entityManager.persist(newProduct);
entityManager.clear();
tx.commit();
~~~

With `SEQUENCE`, Hibernate may have assigned the ID before INSERT. Yet if the insert still sits in pending unflushed actions, clear can discard the pending operation. **`newProduct.getId() != null` does not guarantee the row was inserted or committed.** With `IDENTITY`, insert may run earlier to get the generated key, so observed outcome differs; do not generalize from one case that clear is safe.

## 8. Comparison table of easily confused APIs

| API | Sends pending SQL? | Entity still managed afterward? | Purpose |
|---|---|---|---|
| `flush()` | Yes, if changes exist | **Yes** | Synchronizes pending changes with DB inside transaction. |
| `clear()` | **Does not auto-flush** | **No**, all detached | Drops all managed state from context. |
| `detach(entity)` | Does not auto-flush | Specified entity is no longer managed | Detaches one entity; may cascade DETACH per mapping. |
| `refresh(entity)` | Re-reads DB state per provider semantics | **Yes** | Replaces managed state with reloaded DB data. |
| `merge(detached)` | Can lead to SQL on flush | **Returned managed instance** | Copies detached state into a managed instance. |
| `remove(managed)` | Schedules pending deletion, SQL at appropriate flush | Entity marked removed | Deletes entity per lifecycle/transaction. |
| `commit()` | Usually flushes before/at commit | Depends on scope/context ownership | Confirms transaction. |
| `close()` | Does not replace commit | Context ends | Releases resources/closes application-managed context. |

**Most common mistakes:** calling `flush()` instead of `commit()`, or calling `clear()` instead of `refresh()`. These two mix-ups lead to uncommitted data or silently dropped unflushed changes.

## 9. Hibernate can flush automatically: understand `AUTO` first

JPA has `FlushModeType.AUTO` and `FlushModeType.COMMIT`; native Hibernate has additional flush modes depending on API/version. Under `AUTO`, the provider must ensure queries needing pending changes see them consistently per JPA semantics. Hibernate usually evaluates overlap between **tables/query spaces** involved in the query and pending entity actions to decide whether to flush before the query.

~~~java
tx.begin();

Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("140.00"));

Long count = entityManager.createQuery(
    """
    select count(x)
    from Product x
    where x.unitPrice >= :minimum
    """,
    Long.class
).setParameter("minimum", new BigDecimal("120.00"))
 .getSingleResult();

tx.commit();
~~~

The query reads `Product`, where a pending update exists. Under the appropriate mode, Hibernate can flush before SELECT count so the result reflects required in-transaction state.

### Not every query flushes

Suppose in another mapping, pending updates touch only `product` while a query reads only `country_reference`:

~~~java
entityManager.createQuery(
    "select c from CountryReference c",
    CountryReference.class
).getResultList();
~~~

Hibernate may skip flushing pending Product changes before this query if there is no overlap. With native SQL via JPA `EntityManager`, flush rules can differ from native Hibernate `Session`; do not copy conclusions from one API blindly to all APIs.

### What is COMMIT flush mode?

`FlushModeType.COMMIT` can defer flushing until commit; per the JPA specification, the effect of pending changes on query results prior to flush can be unspecified in certain cases. Do not switch to COMMIT merely to suppress "too much SQL": verify query semantics remain correct.

### Do you need to manually flush before every query?

No. Using standard flush mode and proper transactions, Hibernate usually knows when to synchronize for queries. Explicit flushes can create unnecessary round trips before queries reading unrelated tables or before the unit of work finishes.

## 10. Why is "flush after every persist()" usually unnecessary?

Example with 100 new entities:

~~~java
tx.begin();
for (int i = 0; i < 100; i++) {
    Product p = new Product(
        "SKU-" + i,
        "Product " + i,
        new BigDecimal("10.00")
    );
    entityManager.persist(p);
}
tx.commit();
~~~

With a generator allowing pre-insert ID allocation, Hibernate can queue inserts in `ActionQueue` and execute statements appropriately at flush/commit. When batching is enabled, inserts sharing a SQL shape can be sent in JDBC batches.

If you add:

~~~java
for (int i = 0; i < 100; i++) {
    entityManager.persist(new Product(...));
    entityManager.flush(); // 100 sync points instead of one/batched.
}
~~~

the chance to batch inserts together is broken, dirty-checking/flush overhead multiplies, and constraints/callbacks run prematurely. That can be a substantial performance regression when many operations share one transaction.

**Intentional exception:** when detecting constraint violations at a specific point or needing SQL executed before a dependent DB operation, explicit flush can be right. Do not confuse that case with calling flush inside every repository method by habit.

## 11. Flushing too early can shift when errors appear

Suppose `product.sku` has a unique constraint. Two new entities share the same SKU:

~~~java
tx.begin();
entityManager.persist(
    new Product("DUP-001", "First", new BigDecimal("10.00"))
);
entityManager.persist(
    new Product("DUP-001", "Second", new BigDecimal("20.00"))
);

entityManager.flush(); // Can raise unique constraint violation.
tx.commit();
~~~

Without an explicit flush, the exception would occur at the commit-triggered flush. Early flushing surfaces the error sooner, yet **does not prove errors can only occur at flush**: deferred constraints and other DB checks can still fail at commit.

### Can you continue after a flush error?

Normally **you should not keep using a persistence context/transaction that hit a Hibernate/JDBC exception during flush**. The transaction may be marked rollback-only or the DB may be in an aborted transaction state. Roll back, end the unit of work, and restart with a fresh persistence context/transaction.

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    // write multiple entities...
    entityManager.flush();
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
    }
    throw failure;
}
~~~

This applies to `RESOURCE_LOCAL`. With Spring/JTA, the framework handles transactions; never manually invoke `entityManager.getTransaction()` and rollback on a container-owned context.

### Do not flush to "probe validity" and then keep going on a broken Session

If a constraint violation occurs, catching the exception and calling `clear()` to "clear the error" does not make the transaction valid again. `clear()` only detaches objects; it does not fix constraints, roll back the DB transaction, or clear the rollback-only flag.

## 12. `clear()` after every query breaks identity map benefits

~~~java
Product a = entityManager.find(Product.class, 42L);
entityManager.clear();
Product b = entityManager.find(Product.class, 42L);
~~~

Across these two finds, Hibernate no longer has the first-level managed object when the second runs. It may have to reload from the DB or second-level cache, causing redundant work. Meanwhile:

~~~java
System.out.println(a == b); // usually false
System.out.println(entityManager.contains(a)); // false
System.out.println(entityManager.contains(b)); // true
~~~

Within the same transaction, if code keeps holding reference `a` and continues modifying `a`, dirty checking no longer tracks it. This easily spawns bugs that developers blame on "Hibernate didn't update".

### Identity map benefits lost

The persistence context guarantees one managed instance per entity key within the context. It also:

- Avoids re-hydrating entities with the same ID across multiple points in the unit of work.
- Preserves object graph consistency when traversing associations along multiple paths.
- Tracks loaded state to schedule updates when needed.
- Preserves relationship changes/cascades within the unit of work.

Habitual clearing destroys those benefits without necessarily saving meaningful cost.

## 13. Do not use clear to "re-read fresh data" while pending writes exist

Suppose a transaction is modifying two products:

~~~java
Product p1 = entityManager.find(Product.class, 1L);
Product p2 = entityManager.find(Product.class, 2L);
p1.changePrice(new BigDecimal("100.00"));
p2.changePrice(new BigDecimal("200.00"));

entityManager.clear();
Product reloaded = entityManager.find(Product.class, 1L);
~~~

Without a flush beforehand, changes to both may go unwritten. The developer only wanted to reload product 1, yet caused **all managed entities** to become detached.

### Use refresh when wanting to sync one entity from the DB

~~~java
Product p = entityManager.find(Product.class, 42L);
entityManager.refresh(p);
~~~

`refresh()` re-fetches state from the DB for a managed entity; it can **overwrite pending edits on that entity**. Clarify intent: update from DB and accept losing local edits, or keep pending edits and commit?

### Use detach when wanting to unmanage just one entity

~~~java
entityManager.detach(p);
~~~

`detach(p)` affects only the specified entity (and entities cascaded by DETACH if mapped), narrower in scope than `clear()`. However, unflushed edits on the detached entity can still be lost. Choosing detach over clear does not solve losing pending changes; it merely **narrows the blast radius**.

## 14. Clear is not a "transaction reset"

If a transaction failed or was marked rollback-only:

~~~java
entityManager.clear();
~~~

does not turn a rollback-only transaction into a committable one. Likewise, clear does not:

- Roll back already-flushed SQL.
- Open a new transaction.
- Release held DB locks.
- Confirm or cancel a commit.
- Undo a violated constraint.

To handle a failed transaction, **roll back per ownership**, close the unsafe context, and create a new unit of work. After rollback, consider Java entity state and committed DB state separately; objects may still hold modified fields/IDs even though the DB never stored them.

## 15. When is explicit flush genuinely useful?

Valid scenarios:

| Specific need | Why flush helps | Conditions/warnings |
|---|---|---|
| **Check constraints at a specific point** | Forces pending inserts/updates to DB so statement-time constraints are checked. | Deferred constraints may wait until commit; errors must roll back. |
| **SQL must run before direct JDBC/native work** | Native code/triggers need DB to already see data in the same transaction. | Verify same connection/transaction; flush is not commit. |
| **Chunk large batches into write waves** | Sends SQL per chunk, optionally followed by clear to bound context size. | Clear only after successful flush; handle detached refs/cascades. |
| **Measure/test SQL at an intentional boundary** | Tests wanting to observe constraints or SQL immediately without waiting for commit. | Do not scatter in production just for tidy logs. |
| **Ensure pending SQL ran before DB-dependent logic** | E.g., a stored procedure in the same transaction must read the new row. | Verify flush/order/trigger semantics. |

Example of a same-transaction operation after creating an entity:

~~~java
tx.begin();
Product p = new Product(
    "EXT-001", "External product", new BigDecimal("10.00")
);
entityManager.persist(p);
entityManager.flush(); // Need row INSERTed before dependent native SQL.

Object result = entityManager.createNativeQuery(
    "select count(*) from product where id = :id"
).setParameter("id", p.getId())
 .getSingleResult();

tx.commit();
~~~

With JPA AUTO flush, native queries may auto-trigger flush in some setups; explicit flush in the example serves as an **intentional boundary** if the app must guarantee write order before another operation. Do not turn it into a rule that every native query requires a companion flush.

## 16. When is explicit clear genuinely useful?

Justified cases:

1. **Large batches:** after successfully flushing a chunk of work, detach managed entities to limit memory/dirty-check overhead.
2. **Bulk HQL/JPQL/native DML:** an operation outside entity state tracking updated the DB and the context may hold stale objects; after handling pending writes, clear/refresh as needed.
3. **Needing to discard stale state of the whole context:** the application genuinely wants to reload the full graph in the unit of work or transition to a different data phase.
4. **Controlled import/ETL pipelines:** when processed objects no longer need to stay managed.

In particular, **do not clear solely because `find` is called many times** without checking memory profile, transaction size, Hibernate's context behavior, and whether managed references are still needed.

### Can a new transaction replace clear?

Often **yes**. Designing short, clean units of work and letting the framework manage `EntityManager` per transaction keeps lifecycles cleaner than a huge context cleared arbitrarily. However, splitting transactions alters business atomicity; never break an atomic transaction merely to save RAM.

## 17. Batch processing: the classic case needing both flush and clear

When importing or updating tens of thousands of rows, the persistence context can accumulate excessive managed objects and loaded-state snapshots without chunk boundaries.

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

final int batchSize = 50;
for (int i = 0; i < rows.size(); i++) {
    ImportRow row = rows.get(i);
    Product product = new Product(
        row.sku(), row.name(), row.price()
    );
    entityManager.persist(product);

    if ((i + 1) % batchSize == 0) {
        entityManager.flush(); // Send pending INSERTs in batch.
        entityManager.clear(); // Drop processed managed state.
    }
}

entityManager.flush(); // Ensure trailing remainder is synchronized.
tx.commit();
~~~

This pattern works best when processed entities **no longer need managed state** in later iterations, and the domain lacks relationships/cascades depending on detached references.

### Do not confuse batch size with transaction boundary

In the code above, all chunks remain in **one transaction**. If the loop writes 10,000 rows and fails near the end, rollback can undo all data in the transaction (assuming tables participate in the same DB transaction), even though flush ran many times.

Committing each chunk requires designing **multiple transactions**, with the trade-off that earlier chunks may already be committed if a later chunk fails. That demands idempotency, restart/resume, error tracking, and business acceptance of partial progress.

### With Spring

In a Spring service with `@Transactional`, avoid manually invoking transaction begin/commit as in the `RESOURCE_LOCAL` example. You can call `entityManager.flush()/clear()` inside a Spring-managed transaction when a batch genuinely needs it, or use appropriate framework batch orchestration.

### With relationships

If a managed parent holds `List<Child>`, calling clear mid-way while building the graph detaches the parent; children added afterward will not cascade as when the parent was managed. Organize batches around independent aggregates, or use another strategy so an atomic graph is not fragmented.

## 18. Why can IDENTITY cause early SQL insert even without flush?

With:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

the database generates the key upon `INSERT`. Hibernate usually must execute the insert early to obtain the ID, even before explicit `flush()` is called; in some cases it may defer depending on context/API. With `SEQUENCE`, the ID is usually obtained beforehand and INSERT can wait for flush.

Therefore:

~~~java
entityManager.persist(product);
System.out.println(product.getId());
~~~

does not prove all SQL ran or the database committed. When studying performance or explaining why flush produced no extra inserts, inspect the **ID generation strategy** and SQL logs.

Another note: `IDENTITY` often restricts Hibernate's JDBC batching for entity inserts because each insert needs its generated key. Adding explicit flush/clear will not "unlock" batching limited by the generator.

## 19. Bulk HQL UPDATE: why is clear sometimes needed afterward?

Bulk JPQL/HQL DML does not synchronize individual managed entities like calling setters:

~~~java
tx.begin();
Product product = entityManager.find(Product.class, 42L);
// product.active in Java is still true.

int changed = entityManager.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

// Managed product may still hold active=true.
tx.commit();
~~~

The SQL bulk update modified the database, yet the entity object in context can stay stale. That is **stale managed state**.

### Intentional flow with bulk update

~~~java
tx.begin();

entityManager.flush(); // Only if pending changes must be written before bulk DML.

int changed = entityManager.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

entityManager.clear(); // Accept detaching whole context to avoid using stale state.

Product refreshedByReload =
    entityManager.find(Product.class, 42L);

tx.commit();
~~~

Here the flush/clear pair **has concrete justification**: flush protects pending writes before bulk DML, and clear prevents using stale objects afterward. Still, it has cost and context-wide blast radius; if only one entity is affected and full detachment is undesirable, `refresh(entity)` may fit better.

### Bulk update and @Version

Ordinary JPQL bulk updates do not automatically enforce optimistic version checks/increments the way Hibernate does when dirty-checking managed entities. If concurrency control is needed, design bulk updates with explicit conditions/version handling. Never call clear assuming optimistic locking was handled.

### Bulk DELETE is even trickier

If bulk delete removes a DB row while the context still holds a managed entity for that row, getters on the object can keep returning stale state; commit or subsequent operations can fail if the ORM tries to update/delete that row. Context boundaries around bulk DML must be explicitly managed.

## 20. Native SQL, stored procedures, and JDBC in the same transaction

A service may mix ORM with direct SQL:

~~~java
Product p = new Product(
    "MIX-001", "Mixed access", new BigDecimal("20.00")
);
entityManager.persist(p);

// At a later step, code wants to call a stored procedure or native SQL
// that needs the new row present in the DB within the same transaction.
~~~

If the stored procedure shares the exact same transaction/connection and needs to see the row Hibernate has not yet inserted, an explicit flush can be a sensible boundary:

~~~java
entityManager.flush();
entityManager.createNativeQuery(
    "select process_product(:id)"
).setParameter("id", p.getId())
 .getSingleResult();
~~~

**However, this does not make another DB connection see the row**: with an uncommitted transaction under normal isolation, other connections do not see uncommitted changes. Flush does not "publish data" outside the transaction.

### Transaction coordination is critical

If the application accidentally uses a different JDBC connection outside the transaction when calling the procedure, `flush()` cannot fix visibility or atomicity. Ensure operations share the same transaction boundary and connection enlistment.

### Native DML and stale state

Native `UPDATE`/`DELETE` statements do not automatically update managed fields in the context. After native DML, choosing `refresh` or `clear` must consider which entities were affected and whether pending writes remain.

## 21. Spring Data JPA: save(), saveAndFlush(), and flush()

In Spring Data JPA, beginners often replace every `repository.save(entity)` with `repository.saveAndFlush(entity)` thinking "save hasn't saved yet". In reality:

- `save(entity)` usually calls JPA `persist()` or `merge()` depending on entity state, registering/applying work in the persistence context.
- `saveAndFlush(entity)` invokes save and immediately requests flush; this can send SQL to the DB early **yet does not commit an open transaction**.
- `repository.flush()` synchronizes pending changes in the persistence context per JPA semantics.
- `saveAllAndFlush(entities)` flushes after processing the list; do not use it if you merely need to register multiple entities to commit together.

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void updatePrice(long id, BigDecimal newPrice) {
        Product product = repository.findById(id)
            .orElseThrow();
        product.changePrice(newPrice);
        // No need for saveAndFlush() since product is already managed.
    }
}
~~~

Within a transaction, Hibernate dirty checking handles the change at the end. `saveAndFlush()` makes sense when constraints/SQL side effects genuinely must take effect before a subsequent step. Do not use it as the default for every update.

### `@Modifying(clearAutomatically, flushAutomatically)`

Spring Data JPA supports:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query(
    "update Product p set p.active = false where p.id = :id"
)
int deactivateBulk(@Param("id") Long id);
~~~

This configuration can be helpful with bulk DML because it addresses two deliberate concerns: flushing pending changes before the bulk update and clearing the context afterward to avoid stale objects.

**In return**, `clearAutomatically = true` detaches **all managed entities in the context**, not only the updated `Product`. Understand the service workflow before enabling it, and do not place it on every method out of habit. It is a Spring Data extension, not a standard JPA annotation.

## 22. Read-only configuration and replacing with projections

If an endpoint only needs to view product information, not every read needs thousands of managed entities and dirty-checking metadata:

~~~java
public record ProductView(
    Long id, String sku, BigDecimal unitPrice
) {}
~~~

~~~java
List<ProductView> views = entityManager.createQuery(
    """
    select new com.example.dto.ProductView(
        p.id, p.sku, p.unitPrice
    )
    from Product p
    where p.active = true
    """,
    ProductView.class
).getResultList();
~~~

Assuming the record is in package `com.example.dto`. DTO projections return only the values needed by the API without creating managed `Product` entities for every row. This is usually far better than loading entities and immediately calling `clear()` after the query.

### Read-only mode

Native Hibernate provides `Session.setDefaultReadOnly(true)` and read-only hints. For read-only entities, Hibernate can reduce loaded-state snapshots/dirty checking for simple properties under supported semantics.

~~~java
try (Session session = sessionFactory.openSession()) {
    session.setDefaultReadOnly(true);
    Product p = session.find(Product.class, 42L);
    // Read-only, not expecting to write p's state.
}
~~~

Spring `@Transactional(readOnly = true)` is a hint/transaction setting that can optimize certain behaviors, yet does not guarantee all DB writes are blocked in every configuration. Do not substitute a `readOnly` flag for permissions/DB access rules.

**Conclusion:** if the goal is reducing read-path overhead, consider projections or an appropriate read-only mode first, instead of calling clear after every entity.

## 23. `flush()` does not fix N+1 or lazy loading

Example:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
~~~

If `lines` is a lazy collection, the code can emit an extra query per order (N+1). Calling `entityManager.flush()` before the loop will not make Hibernate fetch all `lines` more efficiently.

Options addressing N+1 include:

- JPQL `join fetch` when needing the collection and respecting pagination limits.
- Hibernate batch fetching via `@BatchSize` or default batch fetch size.
- DTO/projection/aggregate queries if only needing `count` or selected fields.
- A fetch plan tailored to the use case.

Likewise, calling `clear()` before accessing a lazy collection can cause `LazyInitializationException` or prevent loading through the original context; it is not a way to "refresh lazy" fields.

### Lazy loading after clear

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
entityManager.clear();

int count = order.getLines().size();
// If lines is uninitialized, can throw LazyInitializationException.
~~~

This is a direct consequence of detaching, not an `@OneToMany` bug. If code needs the collection, fetch it while the context still manages the entity, or return a DTO already containing the required data.

## 24. Clear can break graphs and cascades mid-operation

Suppose:

~~~java
@Entity
class PurchaseOrder {
    @Id @GeneratedValue Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    List<OrderLine> lines = new ArrayList<>();
}
~~~

Service:

~~~java
tx.begin();
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, orderId
);

// Step A: add or edit child, requiring cascade/dirty tracking.
entityManager.clear();

// Step B: keep editing order held in the Java variable.
// Yet order is now detached!
tx.commit();
~~~

Without flushing before clear, Step A may not be saved. Step B after clear is not dirty-checked automatically. With uninitialized lazy collections, accessing them may also fail.

### `orphanRemoval` does not protect against clear

If you remove a child from a managed collection intending to delete the orphan, yet call `clear()` before Hibernate synchronizes the action, the deletion may never happen. `orphanRemoval = true` does not turn every `List.remove` into an immediately committed SQL DELETE.

### Is calling clear after flush completely safe?

No. Flush then clear keeps already-sent SQL within the transaction, yet the references are now detached. If code subsequently modifies parent/child, relies on cascades, accesses lazy fields, or calls remove on a detached object, semantics no longer match managed behavior. Plan a **clean completion point for the graph** before clearing.

## 25. Clear and optimistic locking

`@Version` helps Hibernate detect conflicts when updating a managed entity. However:

~~~java
Product p = entityManager.find(Product.class, 42L);
entityManager.clear();
p.changePrice(new BigDecimal("155.00"));
~~~

has no dirty checking on `p` after clear. Without a SQL update, there is no optimistic-locking check attached to that change.

Conversely, if the application merges a detached object with a stale version into a new context, Hibernate can detect the stale state at merge/flush/commit depending on mapping and version. That is a separate workflow — **clear is not a version-reset switch**.

### The "flush early to avoid lost updates" trap

Flushing early does not replace optimistic locking or transaction isolation. Transaction A flushes price 120 without committing; Transaction B can read/update per isolation and locking rules. Use `@Version`, DB constraints, locking, or atomic SQL to protect invariants, rather than relying on early flushes to "win" against other transactions.

## 26. Difference between clear and evict/detach

Native Hibernate API has `Session.evict(entity)`, while JPA uses `EntityManager.detach(entity)`. Both represent detaching a specific entity from the context, subject to cascade/context rules. `clear()` affects the entire context.

~~~java
Product p1 = entityManager.find(Product.class, 1L);
Product p2 = entityManager.find(Product.class, 2L);

entityManager.detach(p1);
System.out.println(entityManager.contains(p1)); // false
System.out.println(entityManager.contains(p2)); // true
~~~

If you only want to stop managing `Product#1`, `detach` is narrower than `clear`. Still, ensure any edits on `p1` meant to be kept were flushed beforehand. In Hibernate, detaching a parent with collections/cascades requires understanding the effect on the graph.

### Evicting second-level cache is not clearing first-level cache

Hibernate provides APIs to invalidate second-level cache such as `SessionFactory.getCache().evictEntityData(...)`. That is distinct from `Session.clear()`. If an external system modifies the DB, refreshing data may require coordinating first-level context, second-level cache, and transaction isolation; calling clear alone does not ensure freshness when the second-level cache holds stale state.

## 27. Flush timing affects triggers, generated values, and constraints

The database may have triggers or generated columns:

~~~sql
-- Schema idea:
-- Product INSERT fires a DB trigger updating statistics or an audit row.
~~~

When `persist()` only registers an insert without sending SQL yet, the trigger has not run. A `flush()` can execute the INSERT so the trigger executes inside the transaction. However:

1. Data created by the trigger may still be uncommitted.
2. The Java Hibernate entity does not automatically receive every trigger-updated value unless the mapping declares appropriate generated/readback settings.
3. SQL on other connections may not yet see uncommitted changes.
4. Constraints deferred until commit can still fail after flush.

If business logic needs DB-generated values, inspect generated-attribute mappings, `refresh`/returning support, or suitable APIs rather than adding flush and expecting all Java fields to update magically.

### When SQL can execute early due to ID generators

With `IDENTITY`, INSERT usually must run immediately to obtain the generated key; `SEQUENCE` can allocate IDs before INSERT; table generators run their own SQL work. Thus "did not call flush" does not mean "definitely no SQL ran before commit".

## 28. Measure performance before optimizing flush/clear

Metrics to observe:

| Symptom | Hypothesis | Verification |
|---|---|---|
| Multiple SQL UPDATEs for one entity | Multiple flushes between setters or callback/query triggers | Per-transaction SQL logs, Hibernate statistics. |
| Many individual INSERTs | IDENTITY restricts batching, varied SQL shapes, explicit flush per item | JDBC batch metrics, ID generator, driver logs. |
| Memory grows with imported rows | Persistence context retains many managed entities/snapshots | Heap profile and managed entity count, chunked flush/clear. |
| High CPU at commit | Dirty checking many managed objects or large collection graphs | Profiling, transaction size, read-only/projections. |
| Repeated SQL selects for same ID | Calling clear or creating contexts needlessly | Cache hit logs, Session lifecycle. |
| `LazyInitializationException` after clear | Entity/collection became detached before access | Fetch plan and clear placement. |
| DB not updating despite setters running | Entity detached after clear/detach, read-only/immutable | `contains()`, SQL logs, transaction boundaries. |

You can enable:

~~~properties
# Spring Boot / Hibernate 6 example in a test environment:
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
hibernate.generate_statistics=true
~~~

Logger names and statistics configuration may vary by version/framework. Logging bind values can expose sensitive data; do not enable TRACE uncontrolled in production.

### An important note

The number of SQL logger lines printed **does not always equal network round trips**; JDBC batching, driver rewriting, and database protocols can differ. When tuning batches, inspect statistics, throughput, and JDBC/DB metrics rather than only counting log lines.

## 29. Anti-pattern: repository always calls `flush()` after every method

Example to avoid by default:

~~~java
@Repository
class ProductRepositoryCustom {
    @PersistenceContext
    private EntityManager em;

    public void changePrice(long id, BigDecimal price) {
        Product p = em.find(Product.class, id);
        p.changePrice(price);
        em.flush(); // Forces an unnecessary SQL boundary on the caller.
    }
}
~~~

If the caller runs:

~~~java
@Transactional
public void updateManyProducts(List<PriceChange> changes) {
    for (PriceChange change : changes) {
        repository.changePrice(change.id(), change.price());
    }
}
~~~

then flush runs on every repository call, forfeiting Hibernate's ability to coalesce changes in the transaction. The repository also inadvertently dictates when constraints are checked and SQL side effects occur, even though the service owns the transaction.

A clearer design:

~~~java
public void changePrice(long id, BigDecimal price) {
    Product p = em.find(Product.class, id);
    if (p == null) throw new IllegalArgumentException("Missing product");
    p.changePrice(price);
    // Caller/transaction manager controls the flush boundary.
}
~~~

If a method genuinely needs SQL executed before returning, express that requirement clearly in its name/API and explain why; do not sprinkle flush into every write method.

## 30. Anti-pattern: `flush(); clear();` after every save

~~~java
@Transactional
public void saveProduct(Product product) {
    entityManager.persist(product);
    entityManager.flush();
    entityManager.clear();
}
~~~

At first glance it looks like "save and free memory". Yet:

- Loses SQL coalescing across the caller's transaction.
- Detaches all other managed entities, not just `product`.
- Callers may hold references and keep modifying them without dirty checking.
- Lazy associations may stop loading.
- A larger transaction may end up reloading the same entity multiple times.
- Flush is not commit, so `product` is not guaranteed permanently saved even after the method returns.

In a normal service transaction, usually `persist()` or mutating managed state is enough, letting the transaction manager handle flush/commit. The flush/clear pair belongs to **batch processing or specialized state-management workflows**, not standard CRUD.

## 31. Anti-pattern: `clear()` to dodge optimistic-locking exceptions

Suppose Transaction A loads `Product#42` at version 2, while Transaction B commits an update to version 3. A modifies and flushes, hitting an optimistic-locking exception.

Wrong:

~~~java
try {
    entityManager.flush();
} catch (OptimisticLockException ex) {
    entityManager.clear();
    // continue committing the old transaction - DO NOT DO THIS
}
~~~

`clear()` does not change row version in the DB, does not clear rollback-only status, and does not establish a conflict resolution strategy. After the error:

1. Roll back/end the current unit of work per framework.
2. Perform bounded, idempotent retries if business rules allow.
3. In a fresh transaction, load fresh state.
4. Check merge/conflict rules and reapply the operation when valid.

Do not "swallow" an optimistic-locking error and assume everything committed.

## 32. Anti-pattern: forcing flush to get an ID without understanding the generator

~~~java
entityManager.persist(product);
entityManager.flush();
Long id = product.getId();
~~~

With `SEQUENCE`, Hibernate can usually assign the ID right inside `persist()`, so flushing just to get the ID may be unnecessary. With `IDENTITY`, Hibernate usually inserts to obtain the key, so the ID can appear before explicit flush depending on context. With assigned IDs/UUIDs, the ID is already populated at object construction.

What matters is understanding the **entity's ID generation strategy** and actual requirement:

- Need the ID to wire associations in the same persistence context? The ORM usually manages insert order and FKs.
- Need the row actually present in the DB for native SQL in the same transaction to reference it? Flush may be needed.
- Need the row committed for another service to read it? Flush **is not enough**; commit and proper isolation/communication are required.

Habitually flushing to get an ID can appear harmless under one generator while causing overhead and muddying transaction boundaries.

## 33. Distinguishing flush from `savepoint` and retries

Some DBMSs support transaction savepoints. Hibernate flush **does not create a savepoint**; it only sends SQL.

~~~text
BEGIN TX
  persist(A)
  flush()          <-- SQL INSERT(A) ran in transaction
  persist(B)
  flush()          <-- SQL INSERT(B) may fail
ROLLBACK
~~~

Rolling back the whole transaction leaves neither A nor B committed. Partial rollback to a savepoint requires a dedicated transaction/JDBC strategy and resolving divergence between the persistence context and the DB on savepoint rollback. Do not assume rolling back SQL at a savepoint automatically reverts all Java managed state/snapshots in Hibernate.

### Retrying after an exception

If a transaction hits a SQL error, the safe path is usually ending the failed context and rerunning business logic in a fresh transaction; never call `clear()` and retry partial SQL on a context/transaction in an indeterminate state.

## 34. Resources and persistence context lifetime

In applications using request/transaction-scoped `EntityManager`s, a transaction typically has a short lifetime:

~~~text
HTTP request
  |
  +-- service @Transactional
        |
        +-- find / persist / mutate
        +-- lazy loading while transaction active
        +-- flush at needed boundary / commit
        |
      transaction ends
~~~

When the context closes promptly, manual clearing is rarely needed. Conversely, extended persistence contexts or long-running batch jobs keeping a Session open a long time can accumulate managed state, calling for deliberate flush/clear/detach planning or splitting transactions.

### Do not confuse OSIV with needing clear

Open Session in View can keep the persistence context open during response rendering, allowing lazy loading in views at the cost of trade-offs such as SQL firing outside service transactions and unpredictable query counts. Calling clear at the end of a controller does not fix fetch/transaction design; it is usually cleaner to assemble complete DTOs inside the service and close transactions at proper boundaries.

## 35. Writing services with clean boundaries without scattering flush/clear

Example of a multi-product price update requiring **atomicity**:

~~~java
@Service
public class PriceService {
    private final EntityManager entityManager;

    public PriceService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void applyChanges(List<PriceChange> changes) {
        for (PriceChange change : changes) {
            Product product = entityManager.find(
                Product.class, change.productId()
            );
            if (product == null) {
                throw new IllegalArgumentException(
                    "Unknown product: " + change.productId()
                );
            }
            product.changePrice(change.newPrice());
        }

        // No explicit flush or clear needed.
        // The transaction manager handles commit/rollback.
    }
}

public record PriceChange(long productId, BigDecimal newPrice) {}
~~~

Benefits:

- The business transaction covers all changes.
- If validation fails before flush, no need to "undo individual updates".
- Hibernate can plan SQL updates per unit of work.
- All entities remain managed throughout the method.
- Callers do not need to know flush mode or detached state details.

If the requirement changes to **committing one transaction per 100 rows**, that is a **different business/processing contract** that must be explicitly designed (per-chunk outcomes, retries, idempotency), not merely adding `flush(); clear()` inside the loop.

## 36. Testing the effects of deliberate flush

### Test A — Managed update needs no explicit flush

In a test transaction:

~~~java
tx.begin();
Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("125.00"));
tx.commit();

entityManager.clear();
Product reloaded = entityManager.find(Product.class, 42L);
assert reloaded.getUnitPrice()
    .compareTo(new BigDecimal("125.00")) == 0;
~~~

In real tests, use JUnit/AssertJ instead of Java `assert` in case `-ea` is off, and prepare clear data/transaction teardown. The goal is demonstrating that commit-triggered flush writes state without the app calling flush after setters.

### Test B — Flush then rollback does not persist

~~~java
tx.begin();
Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("500.00"));
entityManager.flush();
tx.rollback();
~~~

In a new transaction/context, query the DB and verify the price did not commit. Do not use the `p` object itself after rollback as evidence of DB state.

### Test C — Clear before flush discards changes

~~~java
tx.begin();
Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("550.00"));
entityManager.clear();
tx.commit();
~~~

Reload in a new context; under normal mapping, there is no UPDATE for the detached edit. This test clarifies that clear is neither commit nor flush.

### Test D — Early flush surfaces constraint errors earlier

~~~java
tx.begin();
entityManager.persist(
    new Product("DUP-SKU", "A", new BigDecimal("10.00"))
);
entityManager.persist(
    new Product("DUP-SKU", "B", new BigDecimal("20.00"))
);
entityManager.flush(); // Expect unique violation at flush or DB.
~~~

After the exception, roll back/end the context. Do not swallow the exception and continue running more tests on that Session.

## 37. Testing the effects of deliberate clear

### Test E — Clear detaches all entities

~~~java
tx.begin();
Product first = entityManager.find(Product.class, 1L);
Product second = entityManager.find(Product.class, 2L);

entityManager.clear();

assert !entityManager.contains(first);
assert !entityManager.contains(second);

tx.rollback();
~~~

To detach just one entity, try `detach(first)` to compare; `second` stays managed unless cascaded by detach per mapping.

### Test F — Bulk UPDATE creates stale managed state

~~~java
tx.begin();
Product p = entityManager.find(Product.class, 42L);

entityManager.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

// p may still hold the old active field.
entityManager.refresh(p); // Reload DB state per mapping/isolation.

tx.commit();
~~~

Repeat using `clear()` followed by a fresh `find()` inside a controlled transaction. The goal is observing why refresh/clear is genuinely needed after bulk DML, rather than treating clear as mandatory after every query.

### Test G — Batch and managed count

Import several thousand entities in two ways:

1. `persist()` all in one transaction, committing only at the end.
2. `persist()` in chunks of 50, `flush()` then `clear()` at the end of each chunk.

Monitor heap memory, SQL statements, JDBC batching, and total duration. Test data must match the schema; keep generator/dialect/connection pool identical for a meaningful comparison. The experiment is not meant to prove Option 2 is always faster; it illustrates the trade-off between memory, flush overhead, and batch execution.

## 38. Self-question checklist before calling

**Before writing `flush()`**, answer:

1. Does **SQL genuinely need to be sent to the database right at this line**? Why?
2. Does the ORM/transaction manager already auto-flush before queries/commit enough for the requirement?
3. Is this a unit of work where early flushing fragments batching opportunities?
4. If flush throws an exception, are proper rollback/error boundaries in place?
5. Are you confusing "SQL executed" with "transaction committed"?

**Before writing `clear()`**, answer:

1. Do you truly want to **detach every managed entity** in this context?
2. Have all pending changes that must be kept already been flushed/committed at the right boundary?
3. Will subsequent code still use those entity references to edit fields, cascade, lazy-load, or remove?
4. Would `detach(entity)` or `refresh(entity)` with narrower scope work instead?
5. If the goal is reducing RAM, have you measured context size/heap and picked a suitable batch size?
6. If the goal is avoiding stale state after bulk DML, have you identified affected entities and transaction semantics?

If you cannot answer with a direct reason, **omitting the explicit call and letting Hibernate/the transaction manager handle it** is usually the safer starting point.

## 39. Quick decision table for common scenarios

| Scenario | Need explicit flush? | Need explicit clear? | Preferred approach |
|---|---|---|---|
| Edit a field on a managed entity in `@Transactional` | **Usually no** | **No** | Let dirty checking and commit handle it. |
| `persist()` a new entity | Usually no | No | Let transaction handle flush/commit; know your ID generator. |
| `persist()` many small entities in one transaction | Usually no | No | Coalesce in unit of work, consider batching when needed. |
| Import hundreds of thousands of rows, context grows too large | **Possibly**, per chunk | **Possibly**, after flush | Clear batch boundaries; handle detached state. |
| Native SQL in the **same transaction** needs to see pending INSERT | **Possibly needed** | Usually no | Flush before dependency; verify same connection. |
| Want DB constraints checked before next step | **Possibly needed** | No | Explicit flush then handle errors/rollback. |
| Normal HQL/JPQL SELECT with AUTO flush | Usually no | No | Let provider decide appropriate flush. |
| Bulk HQL UPDATE/DELETE leaves managed entities stale | Possibly **before** bulk | Possibly **after** bulk | Flush pending writes; scoped clear/refresh. |
| Want to reload **one** managed entity | Not for reloading | Not required | `refresh(entity)` if appropriate. |
| Want to stop managing **one** entity | Not automatically | No | `detach(entity)`; remember pending changes. |
| Want to "reduce SQL SELECT count" | No | **No** | Fetch plans, projections, batch fetching, identity map. |
| Hit Hibernate/JDBC exception at flush | Do not blindly retry | Clear does not fix errors | Roll back and start a fresh unit of work. |
| Already flushed but not committed | Done | Not a commit step | Commit/roll back per transaction. |

These are intent-based guidelines, not a mandatory checklist of calls to insert. Projects with extended persistence contexts, `MANUAL` flush mode, or custom infrastructure need specific rules, yet the principle of **explicit purpose** remains the same.

## 40. Final mental model

~~~mermaid
flowchart TD
    A["Want to call flush() or clear()?"] --> B{"What is the goal?"}
    B -- "Just normal edits on managed entities" --> C["Do not call out of habit; let transaction/dirty checking handle it"]
    B -- "Need SQL executed now in transaction" --> D["Intentional flush(); remember not committed yet"]
    B -- "Free managed state in batches" --> E["Successful flush() then clear() when managed refs are no longer needed"]
    B -- "Unmanage a single entity" --> F["detach(entity) instead of clearing whole context"]
    B -- "Re-read DB state" --> G["refresh(entity) or new transaction/context"]
    B -- "Bulk DML left stale context" --> H["Handle pending writes, then scoped refresh/clear"]
    B -- "Hit flush exception" --> I["Roll back, end unit of work; clear does not heal transaction"]
    C --> J["Verify SQL/transaction behavior against workload"]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
~~~

**Most important practical rule:** `flush()` and `clear()` are not a "save and clean" pair to call after every Hibernate operation. For managed entities inside a normal transaction, Hibernate already has a **persistence context, dirty checking, write-behind, and flushing at necessary boundaries**. Explicit flush should only be placed when pending SQL must be guaranteed at a specific point; explicit clear should only be used when you genuinely intend to drop the context's managed state, fully understanding unflushed data and detached consequences.

If the goal is optimizing performance, measure SQL, batching, context memory, and transaction duration. If the goal is resolving stale data, distinguish refresh, detach, clear, and new transactions. If the goal is handling errors, roll back at the proper boundary — **never use clear as an exception-eraser**. When every `flush()` or `clear()` call has a concrete justification, code becomes simpler and avoids subtle bugs involving lost updates, delayed writes, lazy loading failures, and broken transaction atomicity.
