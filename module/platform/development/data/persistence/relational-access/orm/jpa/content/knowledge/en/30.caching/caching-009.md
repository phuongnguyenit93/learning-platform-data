# Evaluating Interactions Between Cache, Transactions, and Isolation Levels in JPA

When an application uses Jakarta Persistence (JPA), the data observed by a block of Java code does not depend solely on what currently sits in database tables. Results are also shaped by:

- The **persistence context**, commonly called the **first-level cache (L1)**, where JPA manages entity instances by identity.
- The **shared cache**, commonly called the **second-level cache (L2)**, shared across persistence contexts when supported by the provider and configuration.
- **Query caches** or query result caches, typically a **provider-specific** feature distinct from L2 entity caching.
- Open **transactions**, the timing of `flush`/`commit`/`rollback`, and how the transaction manager manages `EntityManager`.
- **Isolation levels** together with the database's MVCC/locking mechanisms.
- Other writers: JPA sessions, native SQL, stored procedures, batch jobs, other services, or administrators editing tables directly.

A common scenario:

```text
Transaction A                     Transaction B
---------------------------------------------------------
find(Product#42) -> price=100

                                  update Product#42
                                  price=120
                                  COMMIT

find(Product#42) again
-> may still see price=100
   within the same EntityManager A
---------------------------------------------------------
```

That outcome **does not necessarily prove the database is running REPEATABLE READ**. Even under database **READ COMMITTED**, the second `find` can return **the same managed entity** in A's persistence context without sending SQL to re-read. In other words, **database isolation and JPA-managed state are two different layers**.

Conversely, calling `em.clear()` or using the cache hint `BYPASS` **does not turn a REPEATABLE READ transaction into READ COMMITTED**. A fresh query remains bounded by the database's snapshot/locking semantics.

This lesson belongs to the **Caching** chapter of the *Data Persistence Relational Access ORM JPA* module. Its goal is to build a mental model to **accurately evaluate freshness, consistency, isolation levels, and performance** when JPA caches interact with transactions.

> **Core principle:** To know whether a read result is "fresh" and "consistent," you must ask simultaneously: **is the entity already in the persistence context; is shared/query caching involved; what isolation level is the transaction using; and has another transaction committed?**

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish persistence context/L1, L2 shared entity cache, and query cache.
2. Explain why calling `EntityManager.find` multiple times may generate no new SQL.
3. Analyze what data two transactions see after one side updates and commits.
4. Avoid confusing **identity map repeatability** with **database REPEATABLE READ guarantees**.
5. Understand READ COMMITTED, REPEATABLE READ, and SERIALIZABLE along with DB-specific caveats.
6. Understand how `flush` differs from `commit` and why flushing does not make data "committed for other transactions."
7. Use `refresh`, `clear`, `detach`, and `CacheRetrieveMode`/`CacheStoreMode` for the right goals.
8. Evaluate the impact of `@Version`, optimistic locking, pessimistic locking, and bulk DML on caching.
9. Know why native SQL or applications outside JPA can leave cached data stale.
10. Design cache strategies for reference data, product catalogs, inventory, orders, and multi-tenant data.
11. Build integration tests using two `EntityManager`s and real transactions to verify freshness/consistency.
12. Separate correctness choices from performance choices, never substituting TTL for transaction semantics.

## 2. Big Picture Diagram: Which Layers Does an Entity Read Traverse?

A conceptual diagram:

```text
Application / Repository
          |
          v
       EntityManager
          |
          +-----------------------------+
          | Persistence Context / L1    |
          | Managed entity identity map |
          +-----------------------------+
          |
          | If entity state needs resolving
          v
    Shared Entity Cache / L2
    (optional; provider-managed)
          |
          | Cache miss / bypass / refresh
          v
      JDBC / SQL query
          |
          v
   Database transaction layer
       +--------------------+
       | Isolation + MVCC   |
       | Locks + constraints|
       +--------------------+
          |
          v
       Committed / visible rows
```

This is solely a **conceptual model**, not a mandatory execution order of every SQL/query across all providers. For example:

- A JPQL query may still run SQL to fetch an ID list even when entity instances already sit in L1.
- L2 cache may store only partial entity/association state.
- Query caches may store identifiers/scalars depending on provider.
- Flushing before a query may emit SQL DML.
- Loading with locks, refresh, or vendor-specific hints can alter the path.
- JPA providers may optimize differently based on mappings and configuration.

Still, this model suffices to prevent a very common misconception: **"Isolation level directly controls every field read on a Java entity."** No. A managed Java object holds its own state; database isolation governs database operations inside transactions.

## 3. Four Kinds of "Freshness" Often Conflated

When business says "we need the latest data," clarify which sense of "fresh" is meant.

| Concept | Meaning | Example |
|---|---|---|
| **Managed-object freshness** | Does the Java entity reflect the DB state we expect? | Is `product.getPrice()` still the old price? |
| **Database read visibility** | Which commits may a transaction observe per isolation? | READ COMMITTED can see B's commit on a subsequent statement |
| **Shared-cache freshness** | Do L2/query caches keep up with committed changes? | External writer updates price while L2 keeps old price |
| **Business consistency** | Do values read together satisfy invariants? | Do price + stock + promotion belong to one consistent decision? |

Do not try to solve all four with a single switch like `CacheRetrieveMode.BYPASS`, `@Transactional`, or `@Version`.

### 3.1. Freshness Is Not Serializability

A single read can be fresher while a set of reads/writes still violates multi-row invariants without the right transaction isolation/locking/constraints.

### 3.2. Repeatable Value Is Not Always Repeatable Database Read

A managed entity can return the same value twice because the Java object was not refreshed even though the database changed. That is the **identity map**, not proof the database enforced repeatable read.

### 3.3. A Cache Hit Is Not a Transaction Commit

A value sitting in cache does not prove the transaction producing it committed to the source of truth, unless the provider/cache strategy provides appropriate transaction synchronization guarantees.

---

## 4. Entity Models Used in This Lesson

We use two contrasting data types:

- **ProductCategory**: category name changes infrequently, typically a candidate to consider for shared caching.
- **InventoryItem**: stock quantity is written concurrently by many transactions, requiring strict concurrency control.

### 4.1. ProductCategory — Cacheable Reference Data

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "product_category")
@Cacheable(true)
public class ProductCategory {

    @Id
    private Long id;

    @Column(name = "category_name", nullable = false)
    private String name;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected ProductCategory() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Name must not be blank"
            );
        }
        this.name = newName;
    }
}
```

`@Cacheable(true)` expresses the intent that the entity may participate in the **shared entity cache**, when allowed by the persistence unit's shared-cache mode and provider. This annotation **does not force every provider to keep every ProductCategory pre-populated in L2 at all times**.

### 4.2. InventoryItem — High-Contention Data

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "inventory_item")
@Cacheable(false)
public class InventoryItem {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "sku", nullable = false)
    private String sku;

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

    public String getTenantId() {
        return tenantId;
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
                "Insufficient stock"
            );
        }
        availableQuantity -= quantity;
    }
}
```

With `@Cacheable(false)`, the intent is **not sharing this entity state via L2** under modes supporting selective exclusion. Still, **the L1 persistence context persists**. Turning off L2 does not make `find` go straight to the DB every time within the same EntityManager.

### 4.3. Illustrative Schema

```sql
CREATE TABLE product_category (
    id BIGINT PRIMARY KEY,
    category_name VARCHAR(200) NOT NULL,
    row_version BIGINT NOT NULL
);

CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(128) NOT NULL,
    available_quantity INTEGER NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT uq_inventory_tenant_sku
      UNIQUE (tenant_id, sku),
    CONSTRAINT ck_inventory_not_negative
      CHECK (available_quantity >= 0)
);
```

Assumed example:

```text
ProductCategory#10: name="Books", version=3
InventoryItem#42: tenant="shop-a", sku="BOOK-JPA",
                  availableQuantity=10, version=7
```

`@Version` protects entity-level stale writes when the provider manages updates; it does not keep all L1/L2 values fresh on every getter call.

## 5. Persistence Context (L1 Cache): The Most Important Starting Point

Each persistence context manages entity instances by persistent identity. Within a single context, JPA guarantees **one managed entity instance representing a given persistent identity**, per the identity map contract.

```java
ProductCategory first =
    em.find(ProductCategory.class, 10L);

ProductCategory second =
    em.find(ProductCategory.class, 10L);

System.out.println(first == second); // true in the same context
```

As long as the entity stays managed without `clear`/`detach`, both references normally point to the exact same Java object.

### 5.1. L1 Is Not a Simple "Cache On/Off" Toggle

The persistence context is JPA's core mechanism:

- Manages managed entities.
- Preserves consistent identity.
- Tracks dirty state per provider.
- Coordinates flushes.
- Returns the same instance when accessing the same entity within the context.

Do not view L1 as merely a performance optimization that can be turned off like L2.

### 5.2. @Cacheable(false) Does Not Turn Off L1

```java
@Cacheable(false)
@Entity
class InventoryItem {
    // ...
}
```

Even without L2 applying, two calls:

```java
InventoryItem a = em.find(InventoryItem.class, 42L);
InventoryItem b = em.find(InventoryItem.class, 42L);
```

can still satisfy `a == b` within the same persistence context and skip a second SQL `SELECT`.

### 5.3. Getters Are Not Database Reads

```java
int quantity = item.getAvailableQuantity();
```

reads a field on a Java object. It does not fire SQL asking whether the database just changed quantity. Lazy fields/associations may trigger a query on first access, yet **never assume every getter queries to refresh current entity state**.

### 5.4. L1 Ensures Identity Consistency, Not a Whole-DB Snapshot Claim

One context might hold entity A loaded earlier in an extended context alongside newly loaded entity B. They do not necessarily reflect a single DB snapshot if transaction boundaries and read paths are unmanaged.

That is why "same persistence context" must never be equated with "all data enjoys snapshot isolation."

---

## 6. Timeline 1: READ COMMITTED Yet EntityManager Still Reads Old State

Suppose the database runs READ COMMITTED. Two independent `EntityManager`s:

```text
Initial Database:
  Category#10 name="Books", version=3

Transaction A                       Transaction B
-----------------------------------------------------------
BEGIN
find(Category#10)
-> "Books" (managed in L1 A)

                                    BEGIN
                                    find(Category#10)
                                    rename("Programming")
                                    COMMIT
                                    DB: version=4

find(Category#10) again
-> same managed instance A
-> may still be "Books"

COMMIT
-----------------------------------------------------------
```

Many expect the second `find` to return "Programming" because READ COMMITTED lets later statements see new commits. However, **a new SQL statement is not guaranteed to run**: L1 already has the managed entity.

### 6.1. Which Part Belongs to Database Isolation?

If Transaction A **actually executes a fresh SQL SELECT** after B commits, READ COMMITTED typically allows seeing the new state per DB semantics. Yet `em.find` served from L1 does not force a SELECT.

### 6.2. Is This a JPA Bug?

No. JPA retains one managed instance per entity identity in a context so code has consistent lifecycle/dirty checking. If every `find` overwrote Java objects from the DB, unflushed application edits could vanish unexpectedly.

### 6.3. Takeaway

**Do not treat a long-managed entity as proof of the DB's "latest" value.** Define proper transaction/context scopes and refresh actions.

## 7. Timeline 2: Re-Reading After clear Under READ COMMITTED

If A has not edited the entity and wants a fresh lookup:

```java
ProductCategory oldValue =
    em.find(ProductCategory.class, 10L);

em.clear();

ProductCategory reloaded =
    em.find(ProductCategory.class, 10L);
```

After `em.clear()`:

- Existing managed instances are **detached**.
- L1 no longer holds a managed entry for that identity in the context.
- The next `find` must resolve entity state from L2 or the database.

**Yet `reloaded` is still not guaranteed to come from the database**, because L2 might hold state. And if DB isolation is REPEATABLE READ, a fresh SQL query may still see the old snapshot.

### 7.1. Want to Avoid L2 on Reload?

Use the shared-cache retrieve hint:

```java
ProductCategory freshAttempt = em.find(
    ProductCategory.class,
    10L,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

`BYPASS` requests **skipping the shared cache when retrieving entity state** per hint semantics; it is neither an L1 bypass switch for already-managed entities nor a way past DB isolation.

### 7.2. Beware clear When Pending Changes Exist

If A ran:

```java
category.rename("New Books"); // managed, unflushed
em.clear();
```

`clear` detaches the entity and unsynchronized edits can be lost without auto-flushing. Only `clear` when pending changes are understood; to save edits, decide `flush`/commit or rollback per workflow.

### 7.3. Never "clear Everywhere" to Fight Stale Data

Clearing the entire persistence context detaches all managed entities, risks losing dirty edits, increases SQL, and breaks service assumptions. It is not a default choice whenever a fresh attribute read is desired.

## 8. Timeline 3: REPEATABLE READ Keeps the Old Snapshot Even When Caches Are Bypassed

Suppose the DB enforces transaction-level snapshots under a REPEATABLE READ implementation (details vary by DBMS):

```text
Database: Category#10 = "Books"

Transaction A                            Transaction B
----------------------------------------------------------------
BEGIN (REPEATABLE READ)
SELECT Category#10 -> "Books"
                                      UPDATE -> "Programming"
                                      COMMIT
A clears L1, bypasses L2
A SELECTs Category#10 again
-> DB may keep returning "Books"
   from A's snapshot
COMMIT
----------------------------------------------------------------
```

**Disabling caches does not alter database snapshots.**

### 8.1. Why?

Transaction isolation is enforced by the database per query. With MVCC snapshot-style REPEATABLE READ, a transaction holds a logical snapshot anchored at a point in time. A new query still sees the snapshot prior to B's commit.

### 8.2. Databases Are Not Identical

- PostgreSQL has its own snapshot-based REPEATABLE READ behavior.
- MySQL/InnoDB distinguishes consistent reads from locking reads.
- SQL Server offers multiple locking/versioning isolation choices.
- Oracle has distinct read-consistency semantics.

Hence never treat a conceptual isolation table as an exact specification for every query on every DBMS.

### 8.3. Want to See New Commits After an Old Snapshot?

Normally you must end the old transaction and open a new transaction with appropriate isolation. **No portable JPA cache hint forces a database to break an active transaction's isolation snapshot.**

## 9. Comparing READ COMMITTED, REPEATABLE READ, and SERIALIZABLE

| Isolation Level | General Idea | Notable Interaction with JPA Caching |
|---|---|---|
| READ UNCOMMITTED | May permit certain dirty reads per DB; many DBs upgrade/alter semantics | L1 still retains managed instances |
| READ COMMITTED | Does not read uncommitted data; later statements can see new commits | `find` from L1 does not necessarily send a later statement |
| REPEATABLE READ | Increases read stability; snapshot/locking depends on DB | Clearing/bypassing L2 does not break DB snapshots |
| SERIALIZABLE | Aims for outcomes equivalent to a serial execution order; may abort transactions requiring retry | Caching does not replace DB serialization checks; external cache data may fall outside the snapshot |

### 9.1. Anomalies to Distinguish

| Phenomenon | Summary |
|---|---|
| Dirty read | Reading uncommitted changes from another transaction |
| Non-repeatable read | Two reads of the same row in one transaction return different values due to a concurrent commit |
| Phantom | Querying the same predicate yields a different row set due to concurrent inserts/deletes |
| Lost update | A write from stale state overwrites or ignores another update |
| Write skew | Transactions modify disjoint rows and violate a multi-row invariant |
| Read skew | Reading rows from inconsistent points in time |

**L1 can mask non-repeatable reads for one managed entity**, yet does nothing to prevent phantom inserts, write skew, or multi-row anomalies.

### 9.2. Does SERIALIZABLE Require Retries?

Potentially. Many databases detect serializability conflicts by aborting one transaction. A failed transaction must roll back; if retryable, re-run the **entire unit of work** inside a fresh transaction/context.

### 9.3. Never Take the Isolation Name as Proof Alone

Seeing `Isolation.REPEATABLE_READ` in code is insufficient. Verify:

- Does the transaction manager actually apply that setting to the JDBC connection?
- Does the database support it?
- Did the method join an already-open transaction?
- Are L1/L2 caches involved?
- Is the query locking or a snapshot read?
- What SQL/optimizations does the provider emit?

Accurate assessment requires testing against the real stack.

---

## 10. Persistence Context Lifetime: One Transaction or Multiple Transactions?

By default in many Spring/JPA applications, a transactional EntityManager binds to a request/service transaction. Yet JPA also supports **extended persistence contexts**, and web frameworks may enable Open-EntityManager-in-View (OSIV).

### 10.1. Transaction-Scoped Persistence Context

```text
Request 1:
  txA + EM_A
  load category -> managed in EM_A
  commit/close context

Request 2:
  txB + EM_B
  load category -> managed in EM_B
```

When each request gets its own context, stale L1 across requests poses less risk. Even so, the L2 shared cache can still participate in subsequent loads.

### 10.2. Extended Persistence Context

A context spanning multiple transactions can keep old managed instances:

```text
EM_extended:
  Transaction 1: load Product#42
  --> context keeps holding Product#42
  Transaction 2: keep working on Product#42
  --> may use stale managed state
```

Extended contexts fit certain conversational workflows, provided `refresh`/conflict checks, `@Version`, and detached/request boundaries are explicit. Never assume a long-lived context automatically detects external updates.

### 10.3. OSIV Is Not an Isolation Strategy

Open Session/EntityManager in View allows the persistence context to stay alive through web view rendering/serialization. This enables late lazy loads, yet triggers queries in unexpected places and hides fetch-plan flaws.

OSIV **does not** guarantee entities inside a response reflect a consistent business snapshot. Clear fetch plans/DTOs + explicit transaction boundaries are needed.

### 10.4. Never Share an EntityManager Across Threads

`EntityManagerFactory` is designed for appropriate shared usage; `EntityManager` is not thread-safe for concurrent requests. Never try to "save cache" by reusing one EntityManager across threads.

---

## 11. Flush, Commit, and Rollback: Never Confuse the Three Moments

Transaction A example:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();

InventoryItem item =
    em.find(InventoryItem.class, 42L);

item.reserve(2);

em.flush();

tx.commit();
```

Here:

1. `reserve(2)` mutates the managed entity in memory.
2. `flush()` requests syncing pending changes down to the database **inside the transaction**.
3. `commit()` is what confirms the database accepted the transaction.

### 11.1. Flush Does Not Publish Committed Data

Transaction B under READ COMMITTED normally **must not see uncommitted changes** from A, even after A calls `flush()`.

```text
A: BEGIN
A: qty = 8
A: FLUSH (SQL UPDATE sent)
B: SELECT qty (READ COMMITTED)
   -> may still see qty=10 per committed state
A: COMMIT
B: next SELECT -> may see qty=8 if actually querying DB
```

Blocking/waiting behavior depends on SQL/DB/locking, yet flush **never** equals commit.

### 11.2. Flush Can Trigger Automatically

Under `FlushModeType.AUTO`, the provider ensures relevant pending changes are accounted for when executing queries where required by contract; the provider may flush before a query to keep results consistent.

```java
em.setFlushMode(FlushModeType.AUTO);
```

This means a "read-only" JPQL query can emit SQL UPDATEs beforehand if dirty managed entities sit in the context.

### 11.3. FlushModeType.COMMIT

```java
em.setFlushMode(FlushModeType.COMMIT);
```

Can defer flushing until commit, and whether pending updates appear in pre-commit query results is not guaranteed as with AUTO in all cases. Do not assume queries always see local pending edits in SQL results when using COMMIT.

### 11.4. Rollback Does Not Auto-Restore Java Objects to Clean State

If a transaction mutates an entity and rolls back, never keep using the old persistence context/managed instances as if they were cleanly reset to initial state. Entity state, generated values, and caches typically require a fresh context/`clear`/`close` per lifecycle.

A safe rule in application services: **rollback → end attempt → open a fresh transaction/persistence context on retry**.

### 11.5. Caches After Rollback

A sound provider/cache strategy coordinates transactional updates per supported semantics; never write application code that updates a shared cache manually before commit hoping JPA rollback will revert it.

If you mix Redis/local application caches outside JPA, rolling back a JPA transaction **does not roll back Redis writes**.

---

## 12. When Does a JPQL Query Read Fresh State While EntityManager.find Does Not?

Suppose A holds managed ProductCategory#10 named "Books". B updates it to "Programming" and commits.

Then A executes a JPQL query:

```java
List<ProductCategory> categories = em.createQuery(
    """
    select c
    from ProductCategory c
    where c.id = :id
    """,
    ProductCategory.class
)
.setParameter("id", 10L)
.getResultList();
```

JPA may send SQL to the DB to find rows, yet when materializing ProductCategory#10, the persistence context already holds a managed instance for that identity. The provider typically returns that managed instance per identity semantics; **do not assume entity fields were refreshed**.

### 12.1. Scalar Projections Can Differ from Managed Entity State

```java
String currentName = em.createQuery(
    """
    select c.name
    from ProductCategory c
    where c.id = :id
    """,
    String.class
)
.setParameter("id", 10L)
.getSingleResult();
```

If the query actually reads the database (unmasked by query caches or snapshots), `currentName` can be "Programming", while:

```java
category.getName()
```

in L1 stays "Books".

This **is not JPA contradicting itself**; the two values come from two distinct layers/queries governed by distinct semantics.

### 12.2. Query Result Cache Complicates Matters Further

If a provider enables query caching, scalar queries may serve from cache depending on invalidation strategy. Then even scalar projections do not guarantee executing fresh SQL.

### 12.3. Never Use "Re-Query the Same Entity" Instead of Refresh

When you genuinely need to sync a **managed object**, use `em.refresh(entity)` appropriately or a fresh context, while accounting for active database isolation.

---

## 13. EntityManager.refresh: Reloading Managed Entity State

```java
ProductCategory category =
    em.find(ProductCategory.class, 10L);

em.refresh(category);
```

`refresh` requests syncing managed entity state from the database per JPA semantics, rather than returning the L1 managed instance like a normal `find`.

### 13.1. Useful Situations

- Need to observe changes committed by another transaction when DB isolation permits.
- A stored procedure/native SQL modified the row and the managed entity may be stale.
- Database triggers/server-generated columns changed in ways the mapping did not auto-sync.
- A workflow must re-verify current state before deciding.
- Need to reload state after a DB operation outside the persistence context.

### 13.2. Risk: Losing Local Changes

```java
category.rename("Books for Developers");

// If not flushed yet:
em.refresh(category);
```

Refresh can overwrite `name` with DB state, losing the local edit. Never treat `refresh` as an "always harmless" call.

### 13.3. Refresh Remains Bound by Database Isolation

If the database transaction runs in a REPEATABLE READ snapshot, refresh cannot arbitrarily observe commits outside that snapshot. Verify on your specific database/isolation level.

### 13.4. Refreshing an Entity Differs from Refreshing Query Caches

`em.refresh(category)` does not imply all related aggregate/report/query caches auto-invalidate as the application might wish. L2/query-cache invalidation requires understanding provider strategy.

### 13.5. Refresh with Locking

When locking is needed on reload:

```java
em.refresh(
    category,
    LockModeType.PESSIMISTIC_WRITE
);
```

Requires a valid transaction and control over local pending changes. This is not a general pattern for reading reference data; use only when a workflow truly requires a write lock.

---

## 14. clear, detach, and close: How Do They Differ?

| Operation | Effect |
|---|---|
| `em.clear()` | Detaches all managed entities in the persistence context |
| `em.detach(entity)` | Detaches one specific entity |
| `em.close()` | Closes EntityManager; managed entities are no longer managed by that context |
| `em.refresh(entity)` | Reloads state for one managed entity per JPA semantics |
| `em.flush()` | Synchronizes pending changes from persistence context to DB transaction |
| `emf.getCache().evict(...)` | Evicts entries from **shared cache**, without removing managed L1 instances |

### 14.1. clear Is Not flush

```java
item.reserve(1);
em.clear();
```

can lose unflushed local changes. To prevent that:

```java
em.flush();
em.clear();
```

yet **flush does not commit** and is not automatically safe if domain side effects/constraints remain unhandled. The `flush→clear` pattern belongs to batch processing with explicit transactions, not arbitrary business services.

### 14.2. Detaching One Entity

```java
em.detach(category);
```

The entity becomes detached; the next `find` can resolve a fresh managed instance. Still, if L2 retains stale state or the DB snapshot is old, stale-read risks remain.

### 14.3. Evicting L2 Does Not Detach L1

```java
emf.getCache().evict(ProductCategory.class, 10L);
```

does not make an already-managed `category` inside an open EntityManager rename itself. Both caches have separate scopes.

### 14.4. close After Rollback

After a rollback/critical failure, end the persistence context/transaction attempt and open a fresh context rather than trying to "clean up" a broken context with arbitrary refresh calls.

## 15. Shared Cache (L2): Living Outside One EntityManager

L1 belongs to a persistence context. **L2 shared cache** is shared across contexts if supported/enabled by provider configuration.

```text
EntityManager A -> L1 A ----+
                             |
                             v
                        Shared L2
                             ^
                             |
EntityManager B -> L1 B ----+
                             |
                             v
                          Database
```

Example:

1. EM_A loads ProductCategory#10 from DB.
2. Provider may put state into L2.
3. EM_A closes.
4. EM_B loads ProductCategory#10.
5. If cache policy allows, provider can resolve state from L2 without sending SQL to load the entity.

### 15.1. L2 Typically Stores Entity State, Not Identically Shared Java Instances

Providers generally cache data/snapshots rather than letting two EntityManagers share a mutable managed Java object. In each context:

```java
ProductCategory a = emA.find(ProductCategory.class, 10L);
ProductCategory b = emB.find(ProductCategory.class, 10L);
```

`a` and `b` are normally **two separate Java instances**, each managed by its own context. Do not equate L2 sharing with object sharing.

### 15.2. L2 Should Never Be Treated as Absolute Truth

The DB holds persisted truth; L2 is an optimization with a consistency/invalidation policy. It helps rarely changing reference entities yet does not guarantee external writers are detected instantly.

### 15.3. Providers Still Manage Entry Lifecycles

Not every `find` hits L2, and one load does not mean entries stay cached forever. L2 can evict due to memory pressure, TTL, policy, or update/transaction synchronization.

---

## 16. Configuring Shared Cache in Jakarta Persistence

JPA provides `SharedCacheMode` with key options:

| Mode | Intended Meaning |
|---|---|
| `ALL` | Suggests all entities be shared-cached |
| `NONE` | Do not use shared cache for entities |
| `ENABLE_SELECTIVE` | Only entities selected with `@Cacheable(true)` participate |
| `DISABLE_SELECTIVE` | Cache entities except those excluded with `@Cacheable(false)` |
| `UNSPECIFIED` | Let provider choose default semantics |

An illustrative `persistence.xml`:

```xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.0">
    <persistence-unit name="shopPU">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>com.example.shop.domain.ProductCategory</class>
        <class>com.example.shop.domain.InventoryItem</class>
        <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
    </persistence-unit>
</persistence>
```

This XML only illustrates declaring the mode; real projects need datasources, transaction types, providers/classpath, and matching configs. Do not assume JPA shared-cache mode alone equips the provider with a production-ready cache backend.

### 16.1. What Does @Cacheable(true) Mean Under ENABLE_SELECTIVE?

`ProductCategory` is permitted to cache. `InventoryItem` is not opted into the shared cache under this selective mechanism.

### 16.2. Does @Cacheable(false) Work Under Every Mode?

Annotations are interpreted in the context of shared-cache mode. For example, `DISABLE_SELECTIVE` honors explicit exclusions, whereas `ALL` directs caching all entities. Never pick a mode randomly assuming annotations have identical effect independent of mode.

### 16.3. SharedCacheMode Does Not Configure Query Cache

Query caching is a separate, usually vendor-specific mechanism. Turning on L2 does not mean JPQL `COUNT/SUM` reports get result-cached.

### 16.4. Cache Backends Must Be Configured Separately

In Hibernate, beyond `@Cacheable`, actual L2 behavior depends on version, region factory, cache provider/backend, entity concurrency strategy, and configuration. Those details **fall outside Jakarta Persistence's portable API** and must be verified for your running Hibernate version.

---

## 17. L2 Cache and Transaction Commit

A provider can coordinate L2 updates/invalidations on transaction commit based on its cache concurrency strategy. Yet never assume "L2 always holds the latest data at every instant."

### 17.1. Timeline When Only the JPA Provider Manages Writes

```text
EM_A / Tx A                  Shared L2                  EM_B / Tx B
-------------------------------------------------------------------
load Category#10 ----------> cache load
rename("Programming")
flush / commit
                             provider synchronizes/
                             updates/evicts entry
                                                        load Category#10
                                                        per cache policy
-------------------------------------------------------------------
```

Here, a provider with an appropriate strategy can update or invalidate L2, maintaining its supported consistency contract.

**What not to assume:** that all providers/strategies update at the exact same moment, in the same way, across all nodes, and for all query/bulk DML forms.

### 17.2. Transaction A Not Yet Committed

If A mutates an entity, EM_B must not "see dirty data" simply because A dirtied L1. Sound cache strategies avoid exposing uncommitted versions per their consistency policy; with provider extensions or external caches, verify exact transaction synchronization semantics.

### 17.3. Multiple Application Instances?

If each instance uses a separate local cache, other instances may remain uninvalidated when one writes to the DB, unless the cache provider uses a cluster replication/invalidation protocol or matching strategy.

Never infer that "same persistence unit" means all JVMs share one synchronized cache.

### 17.4. Distributed Caches Still Do Not Replace Transaction Isolation

Even with Redis/Infinispan/Hazelcast or provider-specific clustered caches, cache consistency does not make DB transactions serializable or enforce cross-row invariants.

## 18. L2 Concurrency Strategies Are Provider-Specific

Some providers, notably Hibernate, support strategies like:

- Read-only.
- Read-write.
- Non-strict read-write.
- Transactional (backend/strategy dependent).

These names are **provider-ecosystem examples**, not standard Jakarta Persistence enums for shared cache modes.

### 18.1. Read-Only Reference Data

A read-only region can perform well for entities that domain rules **never modify** after creation. If code still updates rows via JPA/native SQL, read-only caching is unsuitable.

### 18.2. Read-Write Strategy

Supports caching mutable entities with coordination/invalidation to curb stale reads per provider contract. Overhead is typically higher than read-only caching.

### 18.3. Non-Strict Read-Write

Typically tolerates a bounded stale-data window. Unsuitable when a stale value can violate critical financial/inventory invariants.

### 18.4. Transactional Cache

Select only when the cache backend/provider/transaction manager supports the exact transactional mechanism and consistency needed. Never treat "transactional L2" as proof all services/databases run serializably.

### 18.5. Choose Cache Strategy by Business Contract

Never enable the "fastest" strategy for Account balances or Inventory quantities before running correctness tests. **Stale-data tolerance is a business requirement, not merely a performance knob.**

---

## 19. Query Cache: Distinct from L2 Entity Cache

L2 typically concerns cached entity state by identity. **Query cache** concerns query results by parameters/order/shape.

Suppose:

```jpql
select c.id
from ProductCategory c
where c.name like :prefix
order by c.id
```

A provider-specific query cache can store ID lists or query results in its own way.

### 19.1. A Query Cache Hit Does Not Guarantee an Entity Cache Hit

If the query cache holds IDs while L2 entity cache lacks entity states, the provider may still have to load each entity ID from the DB.

### 19.2. An L2 Hit Does Not Guarantee a Query Cache Hit

When running JPQL predicates/ordering, the provider may still need SQL to locate IDs, then use L2 to materialize entity state.

### 19.3. Aggregate Query Caches Are Sensitive to Stale Data

Example:

```jpql
select sum(o.totalAmount)
from SalesOrder o
where o.tenantId = :tenant
  and o.status = :paid
```

A cached result `"revenue=500000"` goes stale after a new Order, refund, or bulk/native update. Understand query cache invalidation dependencies and staleness policies.

### 19.4. Does Jakarta Persistence Have a Standard Query Cache?

There is no portable universal API matching all vendor query-result-cache features. Query cache config is generally a **provider extension**. Hibernate has its own query cache config/hints; verify property/annotation names against your exact version.

### 19.5. Never Confuse @Cacheable with Caching JPQL Queries

`@Cacheable` on an entity does not mean `select count(...)` caches automatically or `where` skips SQL.

## 20. JPA Cache Retrieval and Store Modes

Jakarta Persistence defines:

```java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
```

Two axes:

- **Retrieve mode:** allow reading entity state from shared cache?
- **Store mode:** store/refresh data into shared cache per policy?

| Mode | Intent |
|---|---|
| `CacheRetrieveMode.USE` | Allow using shared cache when appropriate |
| `CacheRetrieveMode.BYPASS` | Request not reading entity state from shared cache |
| `CacheStoreMode.USE` | Use shared cache normally when storing state |
| `CacheStoreMode.BYPASS` | Skip placing data into shared cache per hint |
| `CacheStoreMode.REFRESH` | Request refreshing cache state per refresh semantics |

### 20.1. Reading While Bypassing L2

```java
ProductCategory category = em.find(
    ProductCategory.class,
    10L,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

Remember: **if the same entity is already managed in L1, bypassing L2 does not auto-refresh it**. Use `refresh` or a fresh context to reload managed state, while factoring in DB isolation.

### 20.2. Skipping Storing into L2

```java
ProductCategory category = em.find(
    ProductCategory.class,
    10L,
    java.util.Map.of(
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
```

This adjusts store policy for the operation, without turning off all cache backends/query caches globally.

### 20.3. Requesting Refresh of L2 State

```java
ProductCategory category = em.find(
    ProductCategory.class,
    10L,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
```

Intent is skipping cached entity state on retrieve and refreshing the shared cache. **Final freshness still depends on DB transaction visibility.**

### 20.4. Hints on JPQL Queries

```java
List<ProductCategory> categories = em.createQuery(
    """
    select c
    from ProductCategory c
    where c.id >= :fromId
    order by c.id
    """,
    ProductCategory.class
)
.setParameter("fromId", 1L)
.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
)
.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
)
.getResultList();
```

Cache hints on queries tune **shared entity cache semantics** per JPA and provider. Never treat them as a universal switch disabling vendor-specific query caches or discarding the L1 identity map.

### 20.5. Namespace Depends on JPA Version

Modern Jakarta Persistence uses `jakarta.persistence.*`. Legacy `javax.persistence.*` projects use `javax.persistence.cache.retrieveMode`/`storeMode`. Never mix namespaces when code and dependencies span two generations.

---

## 21. Shared Cache Management API: EntityManagerFactory.getCache()

JPA provides:

```java
Cache cache = emf.getCache();
```

Common operations:

```java
boolean contains =
    cache.contains(ProductCategory.class, 10L);

cache.evict(ProductCategory.class, 10L);
cache.evict(ProductCategory.class);
cache.evictAll();
```

### 21.1. What Does contains Mean?

It checks whether the entity has an eligible entry in the shared cache **at call time**, per implementation. It **does not** guarantee:

- The entry holds the latest DB value.
- The next `find` will hit cache.
- An entity with the same ID isn't managed in L1.
- No other transaction is updating it.
- Query caches hold the same state.

### 21.2. Evicting One Entity ID

```java
emf.getCache().evict(
    ProductCategory.class,
    10L
);
```

helps when an external operation modifies a row and the exact affected identity is known.

However, eviction **does not refresh already-managed Java objects**, and does not automatically invalidate local caches on other application nodes if the backend is not shared.

### 21.3. Evicting an Entire Entity Class

```java
cache.evict(ProductCategory.class);
```

can fit after a batch mutating all Categories, though cache miss cost is higher than ID-based eviction.

### 21.4. EvictAll Is Aggressive

```java
cache.evictAll();
```

can trigger a stampede when thousands of requests reload reference entities simultaneously. Never treat whole-cache eviction as a default way to "ensure fresh data."

### 21.5. Evict Has No Automatic Transaction Rollback

If you call eviction before the corresponding update transaction commits and that transaction rolls back, cache entries were removed needlessly. Consider transaction lifecycle/after-commit policies instead of treating `Cache.evict` like a SQL command that rolls back with the transaction.

## 22. Reading Data in Read-Only Transactions

```java
@Transactional(readOnly = true)
public ProductCategoryView getCategory(long id) {
    ProductCategory category =
        em.find(ProductCategory.class, id);

    return new ProductCategoryView(
        category.getId(),
        category.getName()
    );
}
```

In Spring, `readOnly = true` is a **transaction hint/optimization** depending on transaction manager/provider, not a portable JPA guarantee that the DB rejects all UPDATEs or that cached reads are "fresher."

### 22.1. Read-Only Does Not Mean Fresh

A read-only method may obtain a managed entity from L1 or L2. If caches are stale under app policy, read-only does not fix it.

### 22.2. Read-Only Does Not Mean Request-Wide Consistent Snapshot

If a service calls multiple repository methods across separate transactions or outside transactions, there is no shared snapshot automatically. Conversely, sharing one transaction carries specific isolation/managed-state semantics.

### 22.3. Using DTO Projections to Avoid Entity Hydration

A list screen needing only ID, name, and status:

```jpql
select new com.example.shop.api.CategoryRow(
    c.id, c.name
)
from ProductCategory c
order by c.id
```

DTO projections avoid managing full entity state, yet **do not strengthen DB isolation**. If a vendor query cache is on, evaluate it separately.

### 22.4. Read Replica Data Sources

If the app reads from a read replica, the replica can **trail primary** due to replication lag. Disabling L2 and setting READ COMMITTED on the replica still gives no read-your-writes guarantee across primary/replica without appropriate routing/waiting mechanisms.

---

## 23. Cache and Transaction Boundaries: Naming Consistency Guarantees Properly

In business systems, we commonly want:

- **Read-your-writes:** after your own write succeeds, subsequent reads see your result.
- **Monotonic reads:** a client never sees data versions "step backward" over time.
- **Repeatable reads:** reading the same item inside a transaction yields stable state per isolation semantics.
- **Atomic visibility:** never observing partial edits from an uncommitted transaction.
- **Cross-entity invariant consistency:** rows read/written together satisfy shared business rules.

### 23.1. L1 Can Support Re-Reading Local Changes

Within a transaction:

```java
InventoryItem item =
    em.find(InventoryItem.class, 42L);

item.reserve(1);

int current = item.getAvailableQuantity();
```

`current` reflects the field modified in the managed object, even before flush. This is local object state, not proof other transactions can observe it.

### 23.2. Read-Your-Writes Across HTTP Requests

If request A commits to primary while request B hits a lagging replica or different local cache, B can still see stale data. Guaranteeing read-your-writes after commit requires **architecture-wide** routing/invalidation/version tokens, not just JPA L1.

### 23.3. Monotonic Reads Across Multiple Nodes

A client reads price=120 on Node A then routes to Node B holding stale L2 price=100; without synchronization/version-aware routing, the client sees prices "go backward."

### 23.4. Cross-Entity Consistency Does Not Come Automatically from Caching

A view displaying:

```text
Order.status = SHIPPED
Payment.status = PENDING
```

may combine reads taken at different times across caches/queries/DBs. If business requires a consistent snapshot, design transactions/isolation/reporting models or event-versioned read models accordingly.

---

## 24. @Version: Detects Stale Writes, Does Not Guarantee Fresh Reads

A versioned entity:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

When JPA updates a managed entity, the provider checks version per optimistic locking semantics, typically intending SQL like:

```sql
UPDATE inventory_item
SET available_quantity = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

If state from stale L1 was modified and committed by another transaction, a managed update can raise `OptimisticLockException` on flush/commit.

### 24.1. Yet Reading Stale State Before Writing Still Has Consequences

```java
InventoryItem item =
    em.find(InventoryItem.class, id);

int seenQuantity = item.getAvailableQuantity();

// Another transaction updates qty and commits.

if (seenQuantity >= requestedQuantity) {
    sendExternalConfirmation(); // Wrong: external side effect before commit.
    item.reserve(requestedQuantity);
}
```

Version can block the stale DB write, yet **cannot unsend the email/payment** already dispatched. Proper transaction workflows and outbox/idempotency are needed.

### 24.2. Optimistic Locking Does Not Replace Multi-Row Isolation

A `@Version` on Account#1 does not protect a combined invariant across Account#1 and Account#2 when two transactions edit separate rows. DB constraints, locks, serializable isolation, or aggregate design may be needed.

### 24.3. @Version Does Not Keep L2 Always Fresh

Providers may use versions in cache concurrency strategies, yet out-of-band writers failing to bump version or invalidate caches cause stale state. **Shared-cache correctness still depends on all writers and provider integration.**

### 24.4. When Users Edit a Form for Several Minutes

Never hold a DB transaction open while a user fills out a form. A sound pattern:

1. GET returns DTO + expected version.
2. User edits outside any transaction.
3. PATCH/PUT sends `expectedVersion` or ETag/If-Match.
4. Update transaction verifies version and authorization.
5. On conflict, return conflict outcome per API contract.

L1/L2 caching does not replace concurrency tokens in long workflows.

## 25. Pessimistic Locking and Caching: Locks Must Reach the Database

When business logic must serialize writes:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

JPA must execute locking semantics compatible with the database/provider. **You cannot read a value from L2 and pretend you hold a DB row lock.**

### 25.1. Do Not Preload Stale State Then Rely on Lock Later

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id
);

int beforeLock = item.getAvailableQuantity();

em.lock(
    item,
    LockModeType.PESSIMISTIC_WRITE
);

if (beforeLock >= requestedQuantity) {
    // Deciding from pre-lock stale value is risky.
}
```

To read current state under a lock, load-with-lock from the start or refresh appropriately under the lock. `em.lock` does not by default refresh all managed fields.

### 25.2. Locks Do Not Replace Business Validation

Even after acquiring a lock, still verify `availableQuantity`, `status`, `tenant`, `quota`, and domain preconditions under the protected state.

### 25.3. Locking One Entity Does Not Make L2 Query Caches Protect Aggregates

Locking one InventoryItem does not serialize a `SUM` query over orders or a counter in another table. Lock the right resource/invariant.

### 25.4. An Active Transaction Is Required

Pessimistic locks carry transaction requirements. Without an active transaction, the API may throw `TransactionRequiredException`.

---

## 26. Bulk JPQL/Criteria DML: A Major Cause of Stale Caches

Example:

```java
int updated = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = :newQuantity
    where i.id = :id
    """
)
.setParameter("newQuantity", 25)
.setParameter("id", 42L)
.executeUpdate();
```

Bulk JPQL UPDATE executes directly against the database per query, **without updating managed objects already sitting in L1**.

### 26.1. Stale L1 Timeline

```text
EM_A:
  find InventoryItem#42 -> quantity=10
  bulk update #42 -> quantity=25
  item.getAvailableQuantity() -> may still be 10
```

There is no rule that "because the query ran from EM_A, the managed entity auto-updates."

### 26.2. Bulk DML and @Version

Bulk JPQL UPDATE **does not automatically apply entity-level optimistic version management**. When versioning is needed, explicitly increment/check numeric versions or use managed entity updates.

```jpql
update InventoryItem i
set i.availableQuantity = :qty,
    i.version = i.version + 1
where i.id = :id
  and i.version = :expectedVersion
```

That condition is a **manual conditional update**, not JPA auto-detecting stale state across an entity loop.

### 26.3. Bulk DML and L2/Query Cache

Providers may detect affected entities/tables and evict/invalidate some cache entries on bulk JPQL/Criteria DML. Yet scope, timing, and effectiveness **depend on provider**, query shape, cache backend, and strategy.

Never stake application correctness on "every bulk update definitely invalidated all caches" without verifying.

### 26.4. Persistence Context After Bulk Update

A structured pattern:

```java
em.flush(); // If pending managed edits must sync first.

int changed = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = :qty,
        i.version = i.version + 1
    where i.id = :id
    """
)
.setParameter("qty", 25)
.setParameter("id", 42L)
.executeUpdate();

em.clear(); // Detaches all managed entities; must be intentional.
```

This is a technical pattern only when the workflow fits. `flush` does not commit, `clear` can drop unflushed edits, and bulk updates on other entities still have side effects. In ordinary services, isolate bulk jobs into short dedicated transactions/contexts to avoid mixing state.

### 26.5. CriteriaUpdate Behaves Similarly

`CriteriaUpdate` does not turn bulk DML into managed entity dirty checking. Apply the same scrutiny to versioning, cache/context state, and domain callbacks.

## 27. Native SQL, Stored Procedures, and Writers Outside JPA

An admin job:

```sql
UPDATE inventory_item
SET available_quantity = 100
WHERE id = 42;
```

If run via JDBC outside JPA, the JPA provider **does not necessarily know** the row changed. States held in:

- L1 of open EntityManagers.
- Local/shared L2 caches.
- Vendor-specific query caches.
- Application/Redis caches.

may all remain stale.

### 27.1. For L1

A second `find` can return the old managed instance. Use `refresh` or a fresh context under appropriate transaction isolation when fresh state is needed.

### 27.2. For L2

You may need:

```java
emf.getCache().evict(
    InventoryItem.class,
    42L
);
```

yet this eviction affects only the invoked shared cache instance/backend per provider semantics. An external writer may run on another host without emitting invalidation signals.

### 27.3. For Query Cache

Query caches may need separate invalidation. Evicting an L2 entity entry does not necessarily evict cached scalar aggregates or cached query ID lists.

### 27.4. Version Must Be Managed Consistently

If a native writer updates a row without bumping `row_version`, the app can lose expected optimistic concurrency protection. A manual conditional update may use:

```sql
UPDATE inventory_item
SET available_quantity = ?,
    row_version = row_version + 1
WHERE id = ?
  AND row_version = ?;
```

Yet this convention must be agreed upon across all writers, not only the JPA service.

### 27.5. Long-Term Integration Approaches

- Centralize data ownership in one service/repository.
- Use outbox/change-data-capture to emit invalidation events on writes.
- Use cache versions/TTLs if business tolerates staleness.
- For values that must not be stale, read authoritative DB / disable L2 for that domain.
- Decouple DB transactions and external events with idempotent coordination.

Calling `evictAll` on every UPDATE is not a sustainable design for large systems.

---

## 28. Cache Consistency in Multi-Instance Systems

Suppose there are two application nodes:

```text
Node A: L2_A                  Node B: L2_B
    |                            |
    +------------+---------------+
                 |
               Database
```

Node A edits Category#10 and commits. If caching is **local-only**:

- Node A can invalidate/update L2_A.
- Node B may keep stale L2_B.
- DB holds the new state while Node B's cache remains unaware.

### 28.1. Options

| Option | Pros | Trade-Offs |
|---|---|---|
| Do not cache mutable entities | Simple, clear source of truth | Higher DB reads |
| Shared/distributed cache provider | Nodes observe shared cache regions per backend | Complexity, network latency, distinct consistency guarantees |
| Invalidation events | Supports local caches across nodes | Delivery/order/retry gaps |
| Short TTL | Partially bounds stale window | Does not guarantee immediate read-after-commit |
| Versioned cache keys | Easy to distinguish old/new if token is known | Needs reliable version source and invalidation |
| Read authoritative DB on critical paths | Raises correctness for vital decisions | Higher DB load/latency |

### 28.2. TTL Does Not Create Strong Consistency

With a 30-second TTL, users can still see stale data for 30 seconds (or longer depending on stale policies). When "never oversell stock" is an invariant, TTL cannot replace atomic updates/locks.

### 28.3. Invalidation Events Can Arrive Late

A commits to DB then crashes before publishing invalidation. Without outbox/CDC/retries, Node B can hold stale cache indefinitely until another eviction. Event-driven invalidation requires durability, ordering, and idempotency.

### 28.4. Multi-Region/Replica Lag Is a Separate Layer

Data on a DB replica may lag behind primary. Even with instant cache invalidation, queries hitting replicas still return old state. Define end-to-end system consistency SLAs.

## 29. Multi-Tenancy: Cache Keys and Authorization

A shared cache can live long and serve many tenants. If entity IDs or natural/business keys are not properly namespaced, wrong cache keys can cause **severe data leaks**.

### 29.1. IDs Must Uniquely Identify Entities Within the Persistence Unit

If Product#42 belongs to `shop-a` and another Product#42 belongs to `shop-b` while both share a single global entity ID mapping on one schema without reflecting tenant, identity design is broken. Depending on model:

- Globally unique IDs.
- Composite keys including tenant ID.
- Provider-specific multi-tenancy tenant discriminators.
- Separate schemas/databases per tenant.

Never use `Cache.contains(Product.class, 42L)` as an authorization check.

### 29.2. Query Caching by Tenant

```jpql
select o from SalesOrder o
where o.tenantId = :tenant
```

Query caching, if enabled, must distinguish parameters/tenant context accurately per provider. If application cache code builds keys using only query name `"orders"` and omits tenant, data leaks across tenants.

### 29.3. Always Enforce Authorization at Service/Request Boundaries

A cache hit does not prove the current user is allowed to read the entity. Roles, tenant memberships, and permissions can change independently of entity state. Rely on trusted security policies, never on a cache lacking matching consistency contracts.

### 29.4. Sensitive Data Should Generally Limit Caching

Customer PII, balances, tokens, secrets, and invoice details may need dedicated cache policies or no caching based on risk/privacy/retention rules. Do not enable L2 merely because `@Cacheable(true)` exists.

## 30. Query Cache and Transaction Isolation: A Subtle Scenario

Suppose Transaction A needs a report of paid orders:

```jpql
select count(o)
from SalesOrder o
where o.tenantId = :tenant
  and o.status = :paid
```

If the provider's query cache stores the count result:

1. A retrieves count=50 from cache.
2. Transaction B commits a new PAID order; database count=51.
3. A re-runs the query.
4. If the cache has not invalidated/refreshed per strategy, A can still receive count=50.

Asking "Is A running READ COMMITTED or REPEATABLE READ?" **is not enough**. You must know whether the query actually executed SQL.

### 30.1. Do Not Expect the Database to Fix Stale Cached Aggregates

Without a second SQL execution, DB isolation does not directly govern a scalar value served from the query cache.

### 30.2. Query Invalidation May Operate by Table/Query-Space

Some providers mark affected table/entity spaces and auto-invalidate on updates they know about. Yet external native SQL or other query transformations can evade detection. Verify provider-specific behavior.

### 30.3. Which Source of Truth Do Financial Reports Need?

For settlement reports, consider snapshots/read models/ledgers with explicit cutoffs, appropriate DB transactions, and report versions. Never put a TTL on a query cache and label the numbers "accurate as of right now."

## 31. Entity Association Collections and Caching

A `ProductCategory` may have `@OneToMany` Products. Provider caches can include:

- `ProductCategory` state.
- Individual `Product` states.
- Collection membership / foreign keys.
- Query results holding Product IDs.

These are distinct cache regions/logical resources depending on the provider.

### 31.1. Caching Parent Does Not Cache the Whole Collection

`@Cacheable(true)` on Category does not mean `category.getProducts()` skips the DB completely or caches all child entities.

### 31.2. Adding a New Product Can Make Collection Cache Stale

If an external writer INSERTs a new Product, the parent Category row may stay untouched. If collection membership is cached, the provider may remain unaware of the new child.

### 31.3. Collection Cache Invalidation Is Provider-Specific

When JPA updates associations via managed entities, the provider can invalidate the right collection region. Native/bulk DML or foreign writers can bypass detection. Never equate entity cache eviction with collection/query cache invalidation.

### 31.4. Fetch Plan Differs from Freshness

`JOIN FETCH` loads associations to prevent N+1 in a use case; it **does not** guarantee the newest snapshot in every transaction or fix cache invalidation policies.

### 31.5. Lazy Loading Outside Transaction Boundaries

If a lazy association is touched after the context closes, provider lazy-loading exceptions can occur. Enabling L2 does not guarantee proxies safely read cache outside a persistence context. Design DTOs/fetch plans inside transactions.

---

## 32. READ COMMITTED + L1: The "Re-Read" Problem Inside One Request

Suppose a service:

```java
@Transactional
public void process(long itemId) {
    InventoryItem item =
        em.find(InventoryItem.class, itemId);

    callAnotherServiceWithinSameTransaction();

    InventoryItem again =
        em.find(InventoryItem.class, itemId);

    // again == item; do not assume state was refreshed.
}
```

If `callAnotherServiceWithinSameTransaction` runs bulk/native SQL, or another writer commits between the two calls, `again` can hold old state.

### 32.1. What If Another Transaction Commits Mid-Execution?

The second `em.find` does not prove you see that commit. Use an explicit re-read strategy if required by business rules.

### 32.2. What If Code Mutates item in Between?

L1 lets the service continue seeing its own local edit:

```java
item.reserve(1);
int qty = again.getAvailableQuantity();
```

This is desirable. If `find` always reloaded from DB, local edits would be lost.

### 32.3. When Is a New Transaction Required?

If business requires "seeing the exact latest state after another job finishes," end the current transaction and open a new one reading the authoritative DB, or require locks/consistency tokens. Repeatedly calling `find` in the same context is insufficient.

## 33. Extended Persistence Contexts and Long-Running Edit Forms

A screen opens when Category#10 is named "Books". The user edits it to "Programming" over 3 minutes. Meanwhile, another admin renames it to "Technical Books".

Never hold a DB transaction and pessimistic row lock while the user types into a form. A sensible approach:

```text
GET:
    read DTO + version=3

User edits:
    no long-running transaction open

PATCH:
    receives expectedVersion=3
    fresh transaction
    load/check version
    if DB version=4 -> conflict
    if still 3 -> apply + commit
```

### 33.1. L2 Can Serve GET, Yet Updates Need Authoritative Checks

If GET returned a stale version from cache, PATCH must validate against authoritative state/optimistic versions when writing. Decide conflict/reload UX.

### 33.2. Avoid Merging Stale Detached Entities Blindly

`em.merge(detached)` copies persistent fields from a detached snapshot into a managed instance. With versions, JPA can catch optimistic conflicts; without versions or clear DTO boundaries, unedited fields risk being overwritten.

### 33.3. DTO expectedVersion Does Not Replace Authorization

The client's version is a precondition, not proof of permission to edit Category. The server still must check identity/tenant/role.

## 34. Native DB Triggers, Generated Columns, and Refresh

Suppose a database trigger updates `last_modified_at` on row changes.

JPA code:

```java
category.rename("Programming");
em.flush();
```

The managed entity may not yet reflect the DB-generated value unless mapping/provider auto-synchronizes it.

### 34.1. Refresh After Flush

```java
em.flush();
em.refresh(category);
```

can reload generated state inside the transaction, if provider/isolation and mapping fit.

### 34.2. Flush Before Refresh When Preserving Edits

Calling refresh **before flush** can overwrite local pending changes. Define the data flow clearly.

### 34.3. After Commit in a Fresh Context

Many use cases are cleaner if you commit first and re-read in a fresh transaction when confirmed generated values are truly needed. Weigh round trips against consistency needs.

### 34.4. Triggers and @Version

A trigger auto-incrementing version while JPA also increments version causes conflicts. If DB-generated versions are chosen, use provider-supported mappings/strategies—never mix both blindly.

---

## 35. Cache-Aside Outside JPA: Adding Another Consistency Layer

Many applications also have Redis/application-level caches:

```text
Controller
    |
    +--> Application cache / Redis
    |
    +--> JPA EntityManager
             |
             +--> L1
             +--> L2
             +--> Database
```

Cache-aside example:

```java
ProductView cached = redisCache.get(productKey);

if (cached != null) {
    return cached;
}

ProductView loaded = repository.getProductView(id);
redisCache.put(productKey, loaded);
return loaded;
```

With this pattern, `refresh`/`CacheRetrieveMode.BYPASS` in JPA **has zero effect** if the request returns directly from Redis before reaching the repository.

### 35.1. Update Then Invalidate Redis

A common pattern is committing DB updates then invalidating the cache key. Still, a race/crash window exists between commit and invalidation. Stronger consistency requires versioned keys/outbox/CDC or another architectural contract.

### 35.2. Cache Stampede

When a popular category entry expires, many requests miss concurrently and hit the DB. That is a performance issue, not transaction isolation. Request coalescing/single-flight/soft TTLs may be used if designed properly, yet never serve stale values when business forbids it.

### 35.3. System-Wide Cache Coherence

Never report "JPA caching is disabled" and assume every response reads the DB. Inventory all cache layers: CDN, gateway, Redis, L2, query caches, L1, and read replicas.

## 36. Selecting Cache Strategies by Data Type

| Data Type | Characteristics | Evaluation Direction |
|---|---|---|
| Low-churn product catalog | Read-heavy, brief staleness tolerable | Consider L2 + invalidation |
| Country/province/region codes | Rarely changing reference data | Shared/read-only caching fits if versioning is clear |
| Flash-sale product price | Mutable, staleness causes wrong charges | Authoritative pricing/versioning & very cautious TTL |
| Stock quantity | Hot writes, high contention | Usually avoid L2 for critical decisions; atomic DML/locking |
| Account balance | Consistency is critical | Read authoritative state, explicit transactions/locking/constraints |
| User profile | Moderate edits, contains PII | Cache per privacy/permission/invalidation contract |
| Dashboard aggregates | Expensive queries, eventual consistency possible | Query/report cache per freshness SLA |
| In-flight order status | Contended state transitions | Versions/locks + scoped queries, clear cache coherence |
| Session/authorization state | Permissions can be revoked | Dedicated cache policy, reliable invalidation |
| Audit ledger | Accuracy/immutability | Append-only design, authoritative queries/snapshots |

### 36.1. Caching Is a Business Decision

Ask: "How long can a user see an old value without causing a wrong decision?" If the answer is "never," do not turn on stale-friendly L2/query caching hoping races stay rare.

### 36.2. Enable Caching Based on Measurement

Before enabling L2 for an entity class:

1. Measure SQL counts and database load.
2. Profile miss/hit behavior.
3. Measure write frequency.
4. Define an invalidation strategy.
5. Test consistency across concurrency cases.
6. Monitor p95/p99 latency and memory.
7. Prepare a rollback plan if caching causes stale business data.

---

## 37. Transaction Isolation Is Not a Parameter of EntityManager.find

Portable JPA has no generic `em.setIsolationLevel(READ_COMMITTED)` for every transaction.

In Spring:

```java
@Transactional(
    isolation = Isolation.REPEATABLE_READ,
    readOnly = true
)
public ReportView loadReport(...) {
    // ...
}
```

is **Spring transaction manager configuration**, not a standalone standard JPA annotation.

### 37.1. Propagation Can Affect Effective Isolation

If a method joins an already-open caller transaction (e.g., `REQUIRED`), an isolation setting on the inner method does not necessarily start a new transaction or alter the active connection's isolation.

### 37.2. Connection Pools and Drivers

The transaction manager configures JDBC connection isolation; the database and driver decide final semantics. Never infer behavior from annotations alone.

### 37.3. "Read Only" Does Not Mean Database Serializable

`readOnly=true` hints optimizations and can change provider flush behavior, yet it does not raise isolation or guarantee consistent snapshots per business contract.

### 37.4. Test After Configuring

Verify on the real stack: database, dialect, transaction propagation, cache backend, L2 enabled/disabled, query cache status, and connection settings.

## 38. Consistency Between Two Reads of Different Entities

A service:

```java
Account account = em.find(Account.class, accountId);
PaymentSummary payment = em.find(
    PaymentSummary.class, paymentId
);
```

If Account was already in L1 from earlier while PaymentSummary just loaded from DB, the two objects may belong to different logical points in time.

### 38.1. Repeating One Entity Read Does Not Prove a Full-Set Snapshot

L1 can keep Account stable in memory while PaymentSummary is newer. If business needs both states consistent together, design appropriate transactions/isolation/locking and/or snapshot read models.

### 38.2. SERIALIZABLE with Stale L2 Requires Separate Evaluation

If a provider returns entity state from L2 detached from the current DB transaction's snapshot/locking expectations, queries do not prove all info shares one serializable snapshot. Provider cache concurrency strategies must align with consistency demands.

For high-risk use cases, **bypass shared/query caches, use DB reads/locks, and test**, rather than assuming every cache strategy behaves like a serializable DB query.

### 38.3. A New Transaction Does Not Wipe All Caches Automatically

A fresh EntityManager gets a fresh L1, yet may still consult the provider's L2/query cache. Authoritative reads require both a fresh transaction **and** a matching shared-cache policy.

---

## 39. Example Read Service Requiring Controlled "Freshness"

Suppose an admin screen needs the freshest possible stock view in a READ COMMITTED database.

```java
@Service
public class InventoryReadService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public InventorySnapshot readCurrent(
            long itemId,
            String authorizedTenantId
    ) {
        List<InventoryItem> rows = em.createQuery(
            """
            select i
            from InventoryItem i
            where i.id = :id
              and i.tenantId = :tenant
            """,
            InventoryItem.class
        )
        .setParameter("id", itemId)
        .setParameter("tenant", authorizedTenantId)
        .setHint(
            "jakarta.persistence.cache.retrieveMode",
            CacheRetrieveMode.BYPASS
        )
        .getResultList();

        if (rows.isEmpty()) {
            throw new ItemNotFoundException(itemId);
        }

        InventoryItem item = rows.get(0);

        return new InventorySnapshot(
            item.getId(),
            item.getAvailableQuantity(),
            item.getVersion()
        );
    }
}
```

DTO:

```java
public record InventorySnapshot(
    Long itemId,
    int availableQuantity,
    Long version
) { }
```

### 39.1. Crucial Limitation of This Example

If the EntityManager already has `InventoryItem#42` managed in the same persistence context, a JPQL query—even with L2 BYPASS—can still return that managed entity. For clear freshness semantics, **design short transactions/persistence contexts without preloading entities**, or refresh intentionally when fitting.

### 39.2. "Freshness" Is Not Transaction Serializability

Right after the service finishes reading, another writer can update stock. The returned DTO is only a point-in-time snapshot, not a promise stock stays unchanged when the user clicks buy 2 seconds later.

### 39.3. Critical Writes Must Re-Verify

Checkout must use atomic conditional updates, pessimistic locks, or optimistic versions to revalidate current stock rather than trusting a GET's `InventorySnapshot` as truth.

---

## 40. Example Write Service with Optimistic Versioning

```java
@Transactional
public void reserve(
        long itemId,
        String authorizedTenantId,
        int quantity
) {
    InventoryItem item = em.createQuery(
        """
        select i
        from InventoryItem i
        where i.id = :id
          and i.tenantId = :tenant
        """,
        InventoryItem.class
    )
    .setParameter("id", itemId)
    .setParameter("tenant", authorizedTenantId)
    .getSingleResult();

    item.reserve(quantity);

    // Do not setVersion: @Version is managed by JPA
    // during entity-level dirty checking/flush.
}
```

When two transactions load the same version:

```text
A: qty=10 v7 -> reserve(6)
B: qty=10 v7 -> reserve(6)
A: commits qty=4 v8
B: updates against v7 -> optimistic conflict
```

If B receives `OptimisticLockException`, roll back, and retry if business rules permit:

1. Fresh transaction.
2. Load qty=4 v8.
3. Validate `reserve(6)` → insufficient stock.
4. Return business rejection rather than replaying qty=4 from the old snapshot as success.

### 40.1. Versioning Does Not Eliminate All Cache Staleness

If an initial load gets stale cached data under a loose strategy, the provider still enforces versioned write checks on update. However, for pre-commit logic/side effects, stale state can still cause bad decisions. Critical workflows need strict concurrency policies.

### 40.2. Under High Contention

Consider `PESSIMISTIC_WRITE` or atomic conditional UPDATEs instead of optimistic retries depending on workload. Never rely on cache TTLs to prevent overselling.

## 41. Example Atomic Update Avoiding Stale Entity Decisions

When only deducting stock:

```java
@Transactional
public boolean reserveAtomically(
        long itemId,
        String tenant,
        int quantity
) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    int count = em.createQuery(
        """
        update InventoryItem i
        set i.availableQuantity =
                i.availableQuantity - :q,
            i.version = i.version + 1
        where i.id = :id
          and i.tenantId = :tenant
          and i.availableQuantity >= :q
        """
    )
    .setParameter("q", quantity)
    .setParameter("id", itemId)
    .setParameter("tenant", tenant)
    .executeUpdate();

    return count == 1;
}
```

Here, the JPQL bulk update performs a **manual numeric version increment**, bypassing managed-entity lifecycle.

### 41.1. No Need to Load/Cache the Entity Before Deciding

The `availableQuantity >= q` predicate is evaluated atomically by the DB alongside the update, reducing reliance on cached Java fields.

### 41.2. What If count=0?

Either the item doesn't exist, wrong tenant, or insufficient stock. Pick responses per security/business rules and query further if needed.

### 41.3. Beware Stale L1

If the same EntityManager previously loaded `InventoryItem#42`, that object does not auto-update. Isolate bulk operations into suitable transactions/contexts or refresh/clear intentionally.

### 41.4. Do Not Forget Extra Business Conditions

If `Item.status` must be ACTIVE, include that predicate in the query. Atomic UPDATEs are accurate only when **every required invariant lives inside WHERE/SET/constraints**.

---

## 42. Process for Evaluating Cache–Transaction–Isolation for a Use Case

A structured approach:

**Step 1. Identify the source of truth.**

Where are writes persisted? Primary DB, read replica, another service, or Redis?

**Step 2. Identify consistency requirements.**

- Are a few seconds of staleness tolerable?
- Is read-your-writes required?
- Is a transactionally consistent cross-entity snapshot needed?
- Are there unbreakable financial/inventory invariants?

**Step 3. Inventory all caches.**

- L1 persistence context.
- L2 entity cache.
- Query cache.
- Application Redis/cache.
- CDN/gateway.
- Read replicas (not a JPA cache, yet introduces lag).

**Step 4. Identify actual transaction scope and isolation.**

- Is a transaction open?
- How long does the persistence context live?
- Is OSIV/extended context active?
- What transaction manager propagation applies?
- Which database isolation actually runs?

**Step 5. Identify all writers.**

- JPA managed updates.
- Bulk JPQL/CriteriaUpdate.
- Native SQL.
- Triggers/stored procedures.
- Admin scripts.
- Other services/nodes.

**Step 6. Design the read path.**

- Can L2/query cache be accepted?
- Are BYPASS/REFRESH needed?
- Should projections be used?
- Can replicas be read?
- Is a consistent snapshot required?

**Step 7. Design the write path.**

- `@Version` or pessimistic locks?
- Atomic conditional DML?
- Database constraints?
- Outbox/invalidation?
- Retries/idempotency?

**Step 8. Verify with concurrent integration tests.**

Use two EntityManagers/transactions; measure SQL, cache hits/misses, final state, and business outcomes. Test on target database/provider.

## 43. Decision Flowchart for a Read Request

```text
           Need to read entity?
                 |
                 v
        Managed instance already
        in persistence context?
           /              \
         Yes               No
          |                 |
          v                 v
    Need fresh state?     L2/query cache
       /       \           permitted?
     No        Yes         /       \
      |          |       Yes        No
      v          v        |          |
   Use L1    refresh /    v          v
              fresh     Cache path  SQL DB
              context     |          |
               |          +----+-----+
               |               |
               v               v
        Does DB isolation expose
          the new commit?
            /            \
          Yes             No
           |                |
           v                v
       Use reloaded     End old TX /
       result           open fresh TX or
                        revise consistency design
```

This flowchart is only a mental guide. Not every read/query passes through L2 in this exact sequence; query caches and entity caches can follow different paths.

## 44. Common Pitfalls

### 44.1. Thinking READ COMMITTED Forces a Second find to Issue SQL

L1 can return the old managed instance. Understand persistence context identity maps.

### 44.2. Thinking REPEATABLE READ Is Provided by L1

Database isolation and managed object repeatability are separate mechanisms. L1 does not stop phantoms or write skew.

### 44.3. Thinking Clearing L1 Reads Fresh DB

L2 can still return cached state; DB transactions can still hold old snapshots.

### 44.4. Thinking Bypassing L2 Bypasses Every Cache

It does not drop entities already managed in L1 or external caches like Redis/CDNs.

### 44.5. Thinking @Cacheable(false) Disables the Persistence Context

L1 still manages entity identity and dirty checking.

### 44.6. Thinking @Cacheable(true) Caches Every JPQL Query

Entity caches and query-result caches are two distinct things.

### 44.7. Thinking em.refresh Always Sees New Commits Under Any Isolation

Database snapshots/locks can restrict visibility; refresh can also discard local edits.

### 44.8. Thinking flush Equals commit

Flush sends DML inside the transaction without publishing committed state.

### 44.9. Thinking Rollback Resets Java Objects to Clean DB State

After failure, open a fresh transaction/persistence context per workflow; never reuse stale state carelessly.

### 44.10. Evicting L2 Then Reading the Old Managed Entity

Evict does not detach/refresh objects held in L1.

### 44.11. Enabling L2 on Hot Inventory Without Consistency Policies

A stale cached quantity can mislead reads; critical writes must re-check authoritative state.

### 44.12. Claiming @Version Keeps All Reads Fresh

Versioning detects stale writes; it does not auto-refresh reads.

### 44.13. Reusing Managed Entities After Bulk JPQL UPDATE

Bulk DML skips per-entity state sync; L1 can go stale.

### 44.14. Native SQL Writers Failing to Increment Version

Breaks the optimistic concurrency contract, beyond cache invalidation issues.

### 44.15. Expecting Native SQL Outside the Provider to Invalidate L2

There is no automatic guarantee of that.

### 44.16. Thinking Local L2 Across Nodes Auto-Synchronizes

Requires a backend/cluster invalidation mechanism.

### 44.17. Relying Solely on TTL to Protect Money/Inventory

TTL does not replace transactional constraints/atomic operations.

### 44.18. Treating @Transactional(readOnly=true) as an UPDATE Blocker

It is generally a hint/optimization, not a universal validation/security/constraint guarantee.

### 44.19. Treating Cached Count Queries as "Strictly Up-to-Date"

Aggregate reports have distinct freshness requirements; query caches can go stale.

### 44.20. Locking One Entity Assuming All Associations Are Fresh/Locked

Fetch plans, cache state, and lock scopes differ.

### 44.21. Calling em.lock After Already Using Stale State

A lock does not auto-update local fields; reload/refresh fresh state.

### 44.22. Confusing Read Replica Lag with Stale JPA Cache

Same stale-price symptom, completely different fix.

### 44.23. Wiping the Entire Shared Cache When One Row Changes

Causes stampedes and spikes DB load; prefer targeted invalidation where correctness allows.

### 44.24. Sharing an EntityManager Across Threads to Share Cache

Not thread-safe; breaks transaction ownership.

### 44.25. Using a Single EntityManager in Concurrency Tests

Fails to model two independent persistence contexts/snapshots.

### 44.26. Counting Only SQL Queries Without Measuring Cache Hits, DB Locks, and Freshness

Fewer SQL statements do not imply correct data or low latency.

### 44.27. Assuming Session/Entity Caches Cannot Hold PII

Cached entity state can contain personal data; enforce security/privacy policies.

### 44.28. Cache Keys Missing Tenant Context

Can leak data across tenants if cache/application keys are misdesigned.

### 44.29. Non-Persistent Idempotency Keys

Two HTTP retries can duplicate side effects even when DB caches and locks work properly.

### 44.30. Inferring Serializability from Cached Reads Without DB Transactions

A cache hit does not fully participate in database transaction serialization checks.

---

## 45. Testing Strategy: Do Not Check Only Query Counts

Different tests serve different objectives:

| Test | What to Verify |
|---|---|
| L1 identity | Two `find`s in one context share the same managed instance |
| Stale L1 after external commit | B commits, A's second `find` can still hold old state |
| Refresh | State reloads per DB isolation; local pending edits handled properly |
| Clear | Entities detach and next load resolves from L2/DB |
| L2 enabled | Fresh context can hit shared cache per provider |
| L2 bypass | Hint-configured query/find skips shared cache per supported semantics |
| Bulk DML | Old managed entities do not auto-sync |
| Native writer | Cache invalidation/versioning behavior verified |
| Versioned update | Stale writes detected |
| Transaction rollback | Zero partial DB commits |
| READ COMMITTED | Fresh SQL statements see commits per DB semantics |
| REPEATABLE READ | DB snapshot behavior matches target DB |
| SERIALIZABLE | Serialization failures/retries handled |
| Multi-node cache | Invalidation/TTL meets SLA |
| Multi-tenant | Zero cross-tenant cache leaks |
| Query cache | Cached aggregates follow invalidation/freshness contracts |
| Read replica | Read-your-writes routing/lag policy |

### 45.1. L1 Identity Test

```java
EntityManager em = emf.createEntityManager();
try {
    ProductCategory a =
        em.find(ProductCategory.class, 10L);

    ProductCategory b =
        em.find(ProductCategory.class, 10L);

    assertSame(a, b);
} finally {
    em.close();
}
```

This tests **persistence context identity**, not database isolation.

### 45.2. Two-Transaction READ COMMITTED Test

A scenario:

```text
T1 / EM_A:
  begin
  load Category#10 name="Books"

T2 / EM_B:
  begin
  load Category#10
  rename("Programming")
  commit

T1:
  find Category#10 again
  -> may still hold managed old state

T1:
  refresh entity or clear/bypass L2, re-query
  -> per DB/isolation/provider visibility

T1:
  commit
```

For reliable conclusions, verify exactly whether L2 is enabled and which DB isolation runs.

### 45.3. Bulk Update Test

```java
InventoryItem item =
    em.find(InventoryItem.class, 42L);

int before = item.getAvailableQuantity();

em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = 25
    where i.id = 42
    """
).executeUpdate();

int inMemory = item.getAvailableQuantity();
```

If `item` was already managed without refresh, `inMemory` usually stays equal to `before`. Tests must not rely on provider-specific L2 effects to mask L1 differences.

### 45.4. Cross-EntityManager Read Test

```java
EntityManager a = emf.createEntityManager();
EntityManager b = emf.createEntityManager();

try {
    ProductCategory categoryA =
        a.find(ProductCategory.class, 10L);

    EntityTransaction txB = b.getTransaction();
    txB.begin();

    ProductCategory categoryB =
        b.find(ProductCategory.class, 10L);

    categoryB.rename("Programming");
    txB.commit();

    // A still holds the managed instance of that identity.
    String oldOrCurrent =
        categoryA.getName();

    // Do not assume the getter auto-queried the DB.
} finally {
    a.close();
    b.close();
}
```

Illustrative resource-local transaction scenario. To verify isolation, wrap A in a corresponding transaction, enforce ordering with latches/barriers, and check SQL/caches.

### 45.5. Concurrency Tests Need Two Separate Contexts

Never share one `EntityManager` across threads. Use two EMs, two transactions, and synchronization with timeouts. Avoid `Thread.sleep` as absolute proof one thread committed before another.

### 45.6. Test on the Target DB/Provider

H2/in-memory DBs can differ from PostgreSQL/MySQL/SQL Server/Oracle on isolation, MVCC, write conflicts, and locking. When correctness matters, test against the production database/version, such as via Testcontainers.

### 45.7. These Snippets Are Not Content QA

The code snippets above are educational illustrations in this lesson. Authoring Markdown in STEP 4 does not imply unit tests, Gradle, or documentation QA were executed.

## 46. Integrated Scenario: Cache + Transaction + Isolation with a Resolution Plan

Suppose an application uses:

- Spring + Hibernate JPA.
- PostgreSQL READ COMMITTED.
- L2 enabled for `ProductCategory`, disabled for `InventoryItem`.
- Query cache enabled only for certain reports.
- An external nightly JDBC job modifying `ProductCategory.name`.

Problem:

```text
Previous day: category name = "Books"
Nightly job: UPDATE name = "Programming"
Next morning: some nodes still return "Books"
```

### 46.1. Isolate the Stale Source

Do not jump straight to blaming DB transaction isolation.

Ask in order:

1. Did the job **commit**?
2. What does querying the primary DB directly return?
3. Did requests return from Redis/CDN before entering JPA?
4. Is the entity sitting in L1 of a long-lived persistence context?
5. Is local L2 on the node holding old state?
6. Is the query cache holding old results?
7. Is the node reading primary or a lagging replica?
8. Did the job emit an invalidation/CDC event?

### 46.2. Short-Term Mitigation

Evict the exact `ProductCategory` entity entries after the job and use fresh contexts/cache bypass for verification reads. Yet **only after knowing the blast radius**, possibly evicting across all nodes or the shared cache backend.

### 46.3. Long-Term Fixes

- Coordinate invalidation with the external writer (outbox/CDC/events).
- Revisit cache backend and consistency mode.
- Define a freshness SLA for reference data.
- Disable caching where staleness is unacceptable.
- Update multi-layer debugging runbooks instead of "restart service to clear cache."

### 46.4. Why Raising Isolation Does Not Solve It?

Local L2 can return old values **without querying the DB**. Switching database isolation from READ COMMITTED to REPEATABLE READ does not invalidate L2; stronger snapshots can even prevent SQL inside a transaction from seeing new commits as expected.

---

## 47. Questions to Ask When Investigating "Stale Data"

1. What is currently stored in the primary DB?
2. Who modified the data—JPA, bulk SQL, triggers, or an external service?
3. When did the writer transaction commit?
4. Does the reader request have a transaction? When did it start?
5. What isolation level is the reader using, and does it actually query the DB?
6. Is the entity identity already managed in L1?
7. Is L2 entity caching active? Under which shared-cache mode is the entity cached?
8. Is there a provider query cache or Redis/non-JPA cache?
9. Did the load use `CacheRetrieveMode.BYPASS`/`refresh`?
10. Are read replicas or CDN caches involved?
11. Does caching synchronize across multiple nodes?
12. Was a cache invalidation event dropped or delayed?
13. Do all writers increment the version column properly?
14. Does business require the latest value or a consistent snapshot at a fixed point?
15. Is this simply a data race prior to commit/rollback?

Answering these questions cleanly beats immediately throwing `em.clear()` into every repository method.

## 48. Practice Exercises

### Exercise 1 — Two `find` Calls

```java
ProductCategory a = em.find(ProductCategory.class, 10L);
ProductCategory b = em.find(ProductCategory.class, 10L);
```

**Question:** Are two SQL SELECTs guaranteed?

**Hint:** Not required; the same context typically returns the same managed instance from L1.

### Exercise 2 — `@Cacheable(false)`

`InventoryItem` has `@Cacheable(false)`. Call `em.find` twice in the same context.

**Answer:** L1 still operates; `@Cacheable(false)` does not disable the persistence context.

### Exercise 3 — READ COMMITTED and Managed State

A loads Category#10 "Books", B commits renaming to "Programming", A calls `find` again.

**Hint:** A can still see "Books" due to L1; insufficient to conclude DB isolation is REPEATABLE READ.

### Exercise 4 — `clear`

A calls `em.clear()` then loads Category#10.

**Question:** Is reading from the primary DB guaranteed?

**Hint:** No; L2 may participate, and DB replicas/isolation still apply.

### Exercise 5 — `clear` While Dirty

```java
category.rename("Programming");
em.clear();
```

**Question:** What is the risk?

**Hint:** Unflushed pending edits may be discarded.

### Exercise 6 — `refresh`

Need to update a managed entity's state from the DB.

```java
em.refresh(category);
```

**Hint:** Understand that refresh can overwrite local unflushed edits.

### Exercise 7 — REPEATABLE READ Snapshot

A already holds an old transaction snapshot; B commits an update. A clears/bypasses caches then re-queries.

**Hint:** SQL can still see the old snapshot per DB semantics; cache hints do not override isolation.

### Exercise 8 — Flush and Commit

A calls `flush` after an UPDATE without committing. B (READ COMMITTED) queries the row.

**Hint:** B must not see A's uncommitted data as committed; flush is not commit.

### Exercise 9 — Rollback

A flushes an UPDATE, then rolls back.

**Question:** Should A keep using the old managed state to write in a new transaction?

**Hint:** No; open a fresh context/transaction after failure.

### Exercise 10 — L2 Entity Cache

EM_A loads Category#10 and closes; EM_B loads again. Can the provider skip SQL?

**Answer:** Yes, if L2 is enabled, the entry exists, and policy permits.

### Exercise 11 — Java Identity Across EntityManagers

`categoryA == categoryB` with `a` and `b` from two independent EMs?

**Hint:** Never expect the same managed Java instance solely due to shared L2 cache.

### Exercise 12 — Query Cache

Does `@Cacheable(true)` automatically cache `select count(c)`?

**Answer:** No; query caching is another layer and generally provider-specific.

### Exercise 13 — `SharedCacheMode`

Want to cache only entities explicitly marked `@Cacheable(true)`.

**Answer:** Use `SharedCacheMode.ENABLE_SELECTIVE` and matching provider config.

### Exercise 14 — `DISABLE_SELECTIVE`

Want most entities cached, yet exclude `InventoryItem`.

**Hint:** `DISABLE_SELECTIVE` + `@Cacheable(false)` per mode semantics and provider configuration.

### Exercise 15 — `BYPASS`

```java
em.find(
    ProductCategory.class,
    id,
    Map.of(
      "jakarta.persistence.cache.retrieveMode",
      CacheRetrieveMode.BYPASS
    )
);
```

**Question:** What does it bypass?

**Hint:** Shared cache retrieval; it does not bypass L1 or database isolation.

### Exercise 16 — `CacheStoreMode.REFRESH`

**Question:** What remains unguaranteed when wanting to read a new commit?

**Hint:** If DB transaction isolation does not expose that commit yet, refresh cache mode does not break the snapshot.

### Exercise 17 — `evict`

```java
emf.getCache().evict(ProductCategory.class, 10L);
```

**Question:** Does an already-managed entity in EM_A rename itself automatically?

**Answer:** No.

### Exercise 18 — `evictAll`

One Category changes; the service calls `evictAll` on all cache entries.

**Hint:** Can cause a cache stampede; targeted invalidation is usually preferable.

### Exercise 19 — JPQL Scalar vs. Managed Entity

A holds a managed Category with the old name and runs `select c.name` after B commits.

**Hint:** The scalar query can read the new DB value under READ COMMITTED while the managed object stays old. Consider query cache/provider.

### Exercise 20 — Bulk Update

An `InventoryItem` is already managed. Run a JPQL bulk UPDATE changing quantity.

**Hint:** L1 does not auto-sync per-entity state. Apply appropriate context/refresh strategies.

### Exercise 21 — `@Version`

T1 holds Item version 7, T2 commits version 8, T1 edits and flushes.

**Hint:** Optimistic locking can detect stale writes; however, `@Version` does not make T1's earlier getter see version 8.

### Exercise 22 — Native Writer

A JDBC job edits a row without bumping version.

**Hint:** Can break the optimistic concurrency contract and leave caches stale.

### Exercise 23 — Redis Before JPA

Controller returns a response from Redis before calling the repository.

**Question:** Does `CacheRetrieveMode.BYPASS` in JPA help?

**Answer:** No, for requests already returning at the Redis layer.

### Exercise 24 — Multi-Node L2

Node A invalidates its local cache; Node B retains the entry.

**Hint:** Need a shared cache/invalidation propagation or an acceptable stale SLA.

### Exercise 25 — Read Replica

A commits to primary; B reads a replica right away and sees stale state.

**Hint:** Replica lag is not necessarily JPA cache staleness; apply routing/lag policies for read-your-writes.

### Exercise 26 — Aggregate Query Cache

A revenue report uses a cached SUM; external SQL INSERTs new transactions.

**Hint:** Query results can go stale if invalidation misses the change.

### Exercise 27 — `@Transactional(readOnly=true)`

**Question:** Does it guarantee zero stale reads?

**Answer:** No.

### Exercise 28 — `SERIALIZABLE`

**Question:** Does a serializable transaction always commit?

**Hint:** No. The database may detect a serialization anomaly and require rollback/retry.

### Exercise 29 — Pessimistic Lock

A service already loaded a stale `InventoryItem` before calling `em.lock(item, PESSIMISTIC_WRITE)`.

**Hint:** Locking does not auto-refresh managed fields; consider load-with-lock or refresh.

### Exercise 30 — Cache and Quota

Two different Orders consume the last remaining quota, which is cached in L2.

**Hint:** Cache does not enforce invariants; use atomic counter updates/locks/DB constraints/isolation on the right resource.

### Exercise 31 — Multi-Tenant Cache

Application cache key is just `productId`, while IDs collide across tenants.

**Hint:** Design identity/tenant namespaces; prevent cross-tenant data leakage.

### Exercise 32 — PII

User profiles hold PII with shared L2 enabled.

**Hint:** Audit security, privacy, invalidation, and retention; cache hits never replace authorization.

### Exercise 33 — OSIV

OSIV is enabled so the serializer can read lazy relations late.

**Question:** Does that guarantee data consistency within one snapshot?

**Answer:** No.

### Exercise 34 — `FlushModeType.COMMIT`

Unflushed managed changes exist and a query runs before commit.

**Hint:** Do not assume the query always sees pending state as under AUTO; semantics follow spec/provider.

### Exercise 35 — L2 + Collection Cache

External SQL adds a Product to Category. Parent Category's cache entry remains valid.

**Hint:** Membership in the Products collection/query cache can be stale even though parent fields stayed unchanged.

### Exercise 36 — Price Data

Displayed prices tolerate 5-second staleness, while checkout must use authoritative prices.

**Hint:** Separate display freshness SLAs from write/commit validation.

### Exercise 37 — Concurrency Test

Design a test with two EMs: A reads, B updates/commits, A re-reads, then refreshes.

**Hint:** Separate assertions for L1, DB isolation, and L2 state. Test with cache on/off to isolate data sources.

### Exercise 38 — Cache Hit Metrics

L2 hit rate increases and SQL count drops, yet users see old prices.

**Hint:** Good performance is insufficient; measure stale-read rates and consistency SLAs.

### Exercise 39 — Retrying on Stale Data

An optimistic conflict occurs after the service computes a new quantity from stale state.

**Hint:** Retry in a fresh transaction and rerun business validation; never replay the stale value.

### Exercise 40 — Disabling L2

Shared entity caching is completely off, yet a method still sees old values after B commits.

**Hint:** Inspect L1/persistence context, transaction snapshots, and read replicas; never blame L2 for every stale read.

---

## 49. Implementation and Operations Checklist

When designing a cached JPA service, verify:

- [ ] Is the entity reference/read-mostly or mutable/hot-write?
- [ ] Does business tolerate staleness? For how long at most?
- [ ] Are read-your-writes, monotonic reads, or consistent snapshots required?
- [ ] Does the persistence context live for one transaction, one request, or an extended workflow?
- [ ] Is OSIV extending managed entity lifetimes?
- [ ] Can the L1 identity map return stale managed instances?
- [ ] Are `SharedCacheMode` and `@Cacheable` appropriate?
- [ ] Are L2 provider/backend/concurrency strategies explicitly configured?
- [ ] Is query caching enabled; how is it invalidated?
- [ ] Are Redis/CDN/application caches sitting in front of JPA?
- [ ] Are reads hitting replicas with replication lag?
- [ ] Does the transaction manager actually enforce database isolation?
- [ ] Are authoritative DB queries, L2 bypass, or refreshes needed?
- [ ] Can `clear`/`refresh` discard pending edits?
- [ ] Does code clearly distinguish `flush` from `commit`?
- [ ] Are bulk JPQL/Criteria/native SQL managed for versioning/invalidation?
- [ ] Do all writers outside JPA share the same concurrency contract?
- [ ] Do caches across multiple nodes invalidate/replicate consistently?
- [ ] Are rollbacks/retries handled in fresh transactions?
- [ ] Are database constraints, optimistic/pessimistic locks, or atomic DML guarding critical invariants?
- [ ] Are tenant IDs/authorization enforced properly in cache keys and queries?
- [ ] Are cache hits/misses, stale incidents, SQL counts, lock waits, and DB load monitored?
- [ ] Are integration tests run with multiple EntityManagers, multiple transactions, and the target database?
- [ ] Is there an invalidation/cache-disable plan when stale incidents occur?

## 50. Quick Reference Table

| What Do You Need? | API or Approach |
|---|---|
| Read entity by identity | `em.find(Entity.class, id)` |
| Same entity in L1 | Identity map of the persistence context |
| Configure shared cache mode | `SharedCacheMode` / `<shared-cache-mode>` |
| Opt entity into L2 | `@Cacheable(true)` per mode |
| Exclude entity from L2 | `@Cacheable(false)` per mode |
| Skip shared-cache retrieval | `CacheRetrieveMode.BYPASS` |
| Skip shared-cache storage | `CacheStoreMode.BYPASS` |
| Request refreshing shared-cache entry | `CacheStoreMode.REFRESH` |
| Access shared cache API | `emf.getCache()` |
| Evict one entity ID from L2 | `cache.evict(Entity.class, id)` |
| Evict whole entity class from L2 | `cache.evict(Entity.class)` |
| Evict all L2 entries | `cache.evictAll()` |
| Reload managed entity | `em.refresh(entity)` |
| Detach one entity | `em.detach(entity)` |
| Detach all entities in context | `em.clear()` |
| Sync pending edits to DB transaction | `em.flush()` |
| Finalize DB transaction | `commit()` / transaction manager |
| Undo transaction | `rollback()` |
| Detect stale managed write | `@Version` optimistic locking |
| Read/edit under pessimistic lock | `LockModeType.PESSIMISTIC_WRITE` |
| Atomic conditional update | `UPDATE ... WHERE condition` |
| Transaction isolation in Spring | `@Transactional(isolation = ...)` |
| Query cache | Provider-specific config/hints |
| Query reading a DTO | JPQL constructor/Criteria DTO projection |
| Protect uniqueness | Database `UNIQUE` constraint |
| Handle external cache invalidation | Events/outbox/CDC/cache strategy |
| Verify cache/isolation | 2 EMs, SQL logging, integration tests |

## 51. Summary

Key takeaways:

1. **The L1 persistence context manages entity identity** in JPA; it is not merely an optional performance cache.
2. **The L2 shared cache is optional/provider-managed** and can reuse entity state across EntityManagers, yet never keeps data automatically fresh.
3. **Query caches differ from entity caches**; `@Cacheable` does not default to caching all JPQL results.
4. **READ COMMITTED does not force a second `find` to emit SQL** while the entity stays managed in L1.
5. **REPEATABLE READ snapshots can keep returning old state even after clearing/bypassing caches**; that is database isolation, not a cache bug.
6. **`flush` is not `commit`**; other transactions must not treat pending edits as committed.
7. **`refresh` reloads managed entities per JPA semantics yet can overwrite local edits**; observing new commits still depends on DB visibility.
8. **`clear` and L2 eviction have distinct effects**; evicting shared caches does not update managed Java objects.
9. **`CacheRetrieveMode.BYPASS` only addresses shared cache retrieval**, not every cache layer, and never breaks DB isolation.
10. **`@Version` detects stale writes without guaranteeing fresh reads**; critical decisions still require sound transaction/concurrency policies.
11. **Bulk JPQL/native SQL can leave L1/L2/query caches stale**, requiring explicit versioning/invalidation/refresh strategies.
12. **Multiple instances, read replicas, and Redis/CDNs** raise consistency complexity beyond JPA's scope.
13. **Never substitute caches/TTLs for database constraints, atomic updates, locking, or serializable isolation** when invariants cannot bend.
14. **Verify correctness with concurrent integration tests**, never solely via SQL counts or cache hit rates.

**Conclusion:** To accurately assess interactions among **caching, transactions, and isolation levels** in JPA, trace the path of data from **managed entities in the persistence context**, through **shared/query caches**, to the **database transaction snapshot**. A "faster" read is not necessarily "fresher"; an "unchanged" result does not prove REPEATABLE READ; and a flush does not mean data committed. Once each layer is cleanly separated, transaction boundaries are controlled, cache policies match tolerable staleness, writers coordinate, and tests run on the real stack, an application can both **harvest cache performance** and **protect business data consistency**.
