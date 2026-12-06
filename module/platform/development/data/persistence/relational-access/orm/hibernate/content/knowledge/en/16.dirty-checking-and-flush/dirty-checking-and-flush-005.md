# Flush Timing Before Queries or at Transaction Completion in Hibernate ORM

When an entity managed by Hibernate changes, Hibernate does not necessarily run an `UPDATE` statement at the moment the setter is called. The ORM typically retains changes in the **persistence context**, then synchronizes them with the database at an appropriate point using a **flush** operation.

This raises two important questions:

1. **Why does modifying an entity, without calling `commit()`, cause a query right afterward to make Hibernate run `INSERT`/`UPDATE`/`DELETE`?**
2. **If no query runs, when are changes sent to the database?**

The answer lies in **dirty checking**, **flush mode**, **the scope of tables a query uses**, and **transaction lifecycle**. In Hibernate, under the common `AUTO` mode, flushing is typically considered **before a query that may be affected by unsynchronized changes** and **when a transaction ends by committing**.

This lesson focuses on explaining those exact timings, why Hibernate sometimes skips flushing before a query, the difference between JPQL/HQL and native SQL, and how to control flushing without sacrificing data correctness.

## 1. Foundational mindset: in-memory changes vs. database data

Consider the `Product` entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {
    }

    public Product(String name, BigDecimal price) {
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
```

If we call:

```java
Product product = entityManager.find(Product.class, productId);

product.changePrice(new BigDecimal("199.00"));
```

the value `product.price` in Java has changed. Yet Hibernate has not necessarily sent:

```sql
UPDATE products SET price = 199.00 WHERE id = ...;
```

Hibernate can wait until flush time to detect that the entity changed and schedule SQL. The absence of SQL immediately after a setter **does not mean** the change was ignored: the object is in the **managed** state, so the persistence context is responsible for synchronizing according to the transaction and flush-mode contract.

### State layer diagram

```text
Java application
    |
    | product.changePrice(...)
    v
Managed entity in persistence context
    |
    | modified (dirty) state
    | Hibernate checks / records change
    v
Flush / auto-flush when needed
    |
    | INSERT / UPDATE / DELETE via JDBC
    v
Database transaction (not necessarily committed)
    |
    | successful COMMIT
    v
Data confirmed per transaction
```

Do not conflate the three milestones—**object modification**, **SQL flush**, and **transaction commit**—into one.

## 2. How does dirty checking work?

**Dirty checking** is Hibernate's ability to detect changes to managed entities in order to generate update SQL when needed.

When an entity is loaded into the persistence context, Hibernate may retain the initial state (*loaded state/snapshot*) of tracked attributes. At flush, the ORM compares or uses change-tracking metadata to determine which entities need an `UPDATE`.

Example:

```java
Product product = entityManager.find(Product.class, 10L);
// Loaded state: price = 100.00

product.changePrice(new BigDecimal("120.00"));
// Current state: price = 120.00

// SQL UPDATE is not triggered solely by changePrice().
entityManager.flush();
// Hibernate synchronizes changes at flush if entity is still managed
// and an update operation is needed.
```

The implementation can rely on snapshots or **bytecode enhancement** with change-tracking capabilities. Depending on mapping, Hibernate also evaluates updatable attributes, read-only entities, `@Immutable`, interceptors, and versioning details.

The key point is that **dirty checking is tied to managed entities**:

- **Transient**: newly created object, not yet managed; modifying it does not automatically produce SQL.
- **Managed**: tracked by the persistence context; changes can be flushed.
- **Detached**: no longer tracked by the current context; editing the object does not automatically produce SQL.
- **Removed**: entity requested for deletion; deletion is handled per persistence lifecycle.

### No need for `save()` after every setter

For an already managed entity:

```java
Product product = entityManager.find(Product.class, id);
product.changePrice(new BigDecimal("120.00"));

// Inside a transaction, no need to call persist(product) again.
```

If the transaction commits normally with an appropriate flush mode, Hibernate synchronizes the changes. In Spring applications using `@Transactional`, a service typically just loads the entity, calls domain methods, and ends the transaction.

Conversely, for a detached entity, the new EntityManager's dirty checking does not apply automatically. You must use a managed instance or a deliberate `merge` workflow.

## 3. What flush is and is not

**Flush** is the process of synchronizing managed persistence changes with the database using the necessary SQL operations within an **active transaction**.

Typically it can involve:

- `INSERT`ing newly persisted entities.
- `UPDATE`ing managed entities with attributes needing writes.
- `DELETE`ing entities marked as removed.
- Operations on collection/join tables or foreign keys when relationships change.
- Synchronizing versions, constraints, and corresponding lifecycle/callback behavior.

Those operations are organized and executed by Hibernate through its internal action queue and dependency mechanism; **SQL order is not necessarily the same as setter/persist/remove order in Java**.

### Flush does not mean commit

| Concept | What does it do? | Has the transaction ended? |
|---|---|---|
| **Modify managed entity** | Changes state in persistence context | No |
| **`flush()`** | Pushes pending changes to the database via SQL | No, if not yet committed |
| **`commit()`** | Requests the database to confirm the transaction | Yes, if commit succeeds |
| **`rollback()`** | Discards database changes belonging to the transaction per transaction semantics | Yes, in rollback direction |

Example:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("120.00"));

em.flush(); // SQL UPDATE may have executed.

tx.rollback(); // UPDATE does not become committed data.
```

After `flush()`, SQL has been sent and may have satisfied or violated constraints checked by the database at that point. However, whether other transactions see the new value depends on **transaction isolation**, commit status, and database mechanics.

**An entity having an ID or an UPDATE statement appearing in logs does not prove the transaction committed.**

### Avoid calling `flush()` outside a transaction

In typical JPA applications, calling `EntityManager.flush()` requires an active transaction; without one, `TransactionRequiredException` may be thrown. Some native Hibernate paths and legacy configurations behave differently, but application logic should not be built around flushing outside a transaction.

## 4. When does Hibernate flush?

In a normal transactional application, notable flush trigger points include:

1. **Explicit flush:** code calls `entityManager.flush()` or `session.flush()`.
2. **Auto-flush before queries:** in `AUTO` mode, a query may need to see changes not yet sent to the database.
3. **Flush at commit:** before a transaction commits, Hibernate normally synchronizes pending changes.
4. **Certain special execution paths:** fetching `IDENTITY` IDs, certain native SQL operations, lifecycle events, or custom configurations can cause SQL to execute early; **not every early SQL statement is a full flush of the entire persistence context**.

Diagram:

```text
begin transaction
       |
       v
persist / edit / remove
       |
       +----> flush() called by application
       |
       +----> query that may need newly changed state
       |              |
       |              v
       |          AUTO flush when appropriate
       |
       +----> commit transaction
                      |
                      v
             synchronize pending changes
                      |
                      v
                   COMMIT
```

Point 2 needs careful explanation: **`AUTO` does not mean Hibernate always flushes before every JPQL/HQL query**.

## 5. Flush mode: policy governing synchronization timing

Jakarta Persistence defines two public `FlushModeType` values:

- **`AUTO`**: default in common JPA usage; the provider must ensure changes in the persistence context that could affect query results are reflected when processing queries per contract.
- **`COMMIT`**: allows deferring flush mostly until commit; the effect of unflushed changes on queries is specified such that strict pre-commit consistency cannot be assumed.

Native Hibernate also supports `FlushMode` with finer granularity, typically `ALWAYS`, `AUTO`, `COMMIT`, and `MANUAL`. Exact semantics and integration can depend on version/framework.

| Mode | Common practical meaning | Key caution |
|---|---|---|
| **JPA `AUTO` / Hibernate `AUTO`** | Flushes before a query if changes may affect the query; flushes at commit | Do not assume every query forces SQL flush |
| **JPA `COMMIT` / Hibernate `COMMIT`** | Defers flush until commit in normal cases | Pre-commit queries may not see pending changes in the DB |
| **Hibernate `ALWAYS`** | Flushes before every query execution under native Hibernate policy | Can be expensive if running many consecutive queries |
| **Hibernate `MANUAL`** | Flushes only when explicitly requested under this policy | Commit may not auto-synchronize pending changes; easy to lose updates unintentionally |

**Important:** JPA `FlushModeType` has only `AUTO` and `COMMIT`; `ALWAYS`/`MANUAL` are native Hibernate concepts. Do not mix Hibernate-specific values into Jakarta Persistence `FlushModeType`.

### Setting mode on EntityManager

```java
import jakarta.persistence.FlushModeType;

em.setFlushMode(FlushModeType.AUTO);
```

Setting for a single query:

```java
List<Product> products = em.createQuery("""
    select p from Product p
    where p.price >= :minPrice
    """, Product.class)
    .setParameter("minPrice", new BigDecimal("100.00"))
    .setFlushMode(FlushModeType.AUTO)
    .getResultList();
```

Query flush mode can adjust how that query is synchronized compared to the persistence context's default. When using `COMMIT`, do not expect queries to necessarily reflect all unflushed state.

### Setting mode on Hibernate Session

Native API example:

```java
import org.hibernate.FlushMode;
import org.hibernate.Session;

Session session = em.unwrap(Session.class);
session.setHibernateFlushMode(FlushMode.AUTO);
```

These native configurations should be used at infrastructure boundaries; avoid changing flush mode across business layers and forgetting to restore it. A framework transaction manager may adjust the mode to suit read-only transactions or its own policies.

## 6. Why might Hibernate flush **before** a query?

Suppose the `products` table currently holds:

| id | name | price |
|---:|---|---:|
| 10 | Bút | 10.00 |
| 11 | Sổ | 50.00 |

Inside a transaction, the application changes the pen's price to `120.00`:

```java
Product pen = em.find(Product.class, 10L);
pen.changePrice(new BigDecimal("120.00"));
```

Then queries:

```java
Long count = em.createQuery("""
    select count(p)
    from Product p
    where p.price >= :minimum
    """, Long.class)
    .setParameter("minimum", new BigDecimal("100.00"))
    .getSingleResult();
```

If the query went straight to the database **before relevant changes were synchronized**, the database would still see `price = 10.00` for row 10 and return a result not reflecting the managed change.

In `AUTO`, Hibernate usually detects that the query reads the `products` table and has a pending update on that table, so it flushes the `UPDATE` before executing `SELECT count(...)`:

```text
Java: pen.price = 120.00 (managed, no UPDATE yet)
       |
       v
JPQL: count(Product where price >= 100)
       |
       v
Hibernate sees pending change involving products table
       |
       +--> UPDATE products SET price = 120.00 WHERE id = 10
       |
       +--> SELECT COUNT(*) FROM products WHERE price >= 100
       |
       v
Query reflects flushed change within the transaction
```

This keeps the query result compliant with JPA `AUTO` semantics as needed.

### JPA requirement and Hibernate's implementation

JPA specifies that query results must observe changes capable of affecting the query; the provider **may flush or use another mechanism** to satisfy the contract. Hibernate ORM commonly inspects **query spaces** (tables involved in the query) against pending operations to decide whether an auto-flush is needed.

Thus, distinguish two levels:

- **Query contract:** the query must reflect relevant changes under `AUTO` flush mode.
- **Execution strategy:** Hibernate can choose to flush based on involved tables, without necessarily flushing whenever any managed entity is modified.

Hibernate does not have to run a SQL `UPDATE` for an entity that has not genuinely changed simply because a query ran. Dirty checking can determine there is nothing to write.

## 7. Overlapping tables and query spaces: when does AUTO flush, when does it not?

An important optimization mechanism is **comparing the tables a query reads with the tables pending actions may write**.

### Case A: query and pending change touch the same table

```java
Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("900.00"));

List<Product> expensive = em.createQuery("""
    select p
    from Product p
    where p.price > :limit
    """, Product.class)
    .setParameter("limit", new BigDecimal("500.00"))
    .getResultList();
```

Both the change and the query involve `products`, so an AUTO flush usually occurs before the query if SQL needs synchronizing.

This ensures the query result does not miss the newly repriced row.

### Case B: query reads a different table unrelated to the pending change

Suppose there is another entity `AuditEvent` mapped to table `audit_events`. Code:

```java
Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("900.00"));

Long totalEvents = em.createQuery("""
    select count(a)
    from AuditEvent a
    """, Long.class)
    .getSingleResult();
```

If Hibernate determines the query only reads `audit_events` and the pending change only involves `products`, the `AuditEvent` query **usually does not need to flush** the Product update beforehand.

```text
Pending update: products
Query reads:    audit_events
               |
               v
        no intersecting tables
               |
               v
        AUTO can skip flush
```

This mechanism avoids unnecessary SQL before every query.

### Case C: query has a join or subquery to the affected table

```java
List<AuditEvent> events = em.createQuery("""
    select a
    from AuditEvent a
    where exists (
        select p.id
        from Product p
        where p.id = a.productId
          and p.price > :min
    )
    """, AuditEvent.class)
    .setParameter("min", new BigDecimal("500.00"))
    .getResultList();
```

Even though the result entity is `AuditEvent`, the query also uses the `products` table. If there is a pending change on `products`, checking query spaces can show that a flush is needed before the query.

**Do not look only at the returned entity type** to conclude whether auto-flush will occur. Inspect all tables/entities participating in joins, subqueries, and mappings.

### Case D: pending action is on a join table

If the application modifies a many-to-many collection, Hibernate may need to update the join table rather than only the root entity table. A query referencing that join table can also make an AUTO flush necessary.

Query spaces are derived from SQL/mapping, not simply the class name on which a setter was called.

### There can be a flush check without an UPDATE

Even when a query is evaluated as needing an auto-flush, after dirty checking Hibernate may realize the state did not meaningfully change or there is no pending SQL for that table. Observing "presence/absence of an `UPDATE` statement" in logs does not always reveal all internal auto-flush activity.

## 8. Complete example: query-triggered flush before commit

The following example uses `EntityManager` with a **resource-local transaction**, not JTA:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

public void changePriceAndQuery(
        EntityManagerFactory emf,
        Long productId) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Product product = em.find(Product.class, productId);
        if (product == null) {
            throw new IllegalArgumentException("Unknown product");
        }

        product.changePrice(new BigDecimal("150.00"));

        // em.flush() has not been called yet.

        Long count = em.createQuery("""
            select count(p)
            from Product p
            where p.price >= :min
            """, Long.class)
            .setParameter("min", new BigDecimal("100.00"))
            .getSingleResult();

        System.out.println("Matching products: " + count);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

In a typical `AUTO` configuration, Hibernate may execute:

```sql
-- Before SELECT count, when pending update involves products:
UPDATE products SET price = ? WHERE id = ? AND version = ?;

-- Then:
SELECT COUNT(*)
FROM products
WHERE price >= ?;

-- Finally:
COMMIT;
```

The SQL is illustrative only: Hibernate may also update the `version` column, use different aliases/syntax, and choose synchronization timing based on mapping/version.

**Main takeaway:** the `UPDATE` statement can appear **before the `SELECT` statement**, even though the code has not called explicit `flush()` and the transaction has not committed yet.

## 9. With only in-memory changes, what about `EntityManager.find()`?

Another source of confusion:

```java
Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("120.00"));

Product same = em.find(Product.class, 10L);
System.out.println(same.getPrice()); // 120.00
```

Within the same persistence context, Hibernate usually returns the **exact existing managed instance** via its identity map, without needing a new SELECT. Thus, `same.getPrice()` seeing `120.00` **does not prove a SQL UPDATE was sent to the database**.

`EntityManager.find` on an already-managed entity, DB-backed JPQL queries, and native SQL are different retrieval paths. When verifying flush timing, do not use a second `find` as sole proof that the DB received the change.

A closer test is inspecting SQL logs or running a JPQL aggregate/filter query that can be affected by pending changes in a transaction.

## 10. Flush at commit: the normal synchronization path

If the application only loads and modifies an entity, then finishes the transaction without running queries:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();

Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("1000.00"));

// No query called, no explicit flush.

tx.commit();
```

In `AUTO` or `COMMIT` in a normal Hibernate/JPA environment, Hibernate synchronizes pending changes as part of completing the transaction before the commit is confirmed by the database.

```text
begin transaction
    |
    v
find(Product)
    |
    v
changePrice(...)
    |
    | no immediate UPDATE needed
    v
commit()
    |
    +--> flush pending changes
    |       |
    |       +--> dirty checking
    |       +--> UPDATE products ...
    |
    +--> database COMMIT
    |
    v
transaction ends
```

Do not say "Hibernate only flushes right when commit is called", because **AUTO flush before a query** or explicit flush can happen earlier. However, **commit is a natural synchronization point** for pending managed changes.

### What if there are no actual changes?

```java
Product product = em.find(Product.class, id);
String name = product.getName();

tx.commit();
```

Hibernate may go through the flush/check step without emitting any `UPDATE`, because there are no changes to write. `commit` does not mean SQL DML is always generated.

### When the transaction is managed by Spring

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PriceService {

    private final EntityManager em;

    public PriceService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void changePrice(Long id, BigDecimal price) {
        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Not found");
        }

        product.changePrice(price);
        // No need for em.persist(product) or manual em.flush().
    }
}
```

Assuming this is a Spring-managed bean, calls pass through transaction interception and proper JPA/Hibernate configuration. The transaction manager handles committing; Hibernate synchronizes managed changes according to the active flush policy.

If the method is invoked from the same object bypassing the proxy (self-invocation in standard Spring AOP proxies), `@Transactional` may not apply as expected. In that case, you cannot infer flush/commit timing solely from the annotation's presence.

## 11. `FlushModeType.COMMIT`: what can a pre-commit query see?

With `COMMIT` mode:

```java
em.setFlushMode(FlushModeType.COMMIT);

Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("999.00"));

Long count = em.createQuery("""
    select count(p)
    from Product p
    where p.price > :threshold
    """, Long.class)
    .setParameter("threshold", new BigDecimal("500.00"))
    .getSingleResult();
```

Hibernate can typically defer `UPDATE products` until commit; the aggregate query may read the **un-updated** value in the database and return a result that does not reflect the managed change in memory.

Per JPA, the effect of unflushed updates on queries when flush mode is `COMMIT` **is not guaranteed in the same way as `AUTO`**. Therefore, do not write business logic assuming:

> "Even after switching to COMMIT, every JPQL query in the transaction still always sees all setters just called."

### When to consider COMMIT?

- A workflow needs to reduce flushes across multiple queries, and **it is explicitly designed** so intermediate queries do not depend on pending changes.
- A batch task with controlled synchronization points.
- A special integration configuration where the transaction manager owns synchronization primarily.

Do not switch `AUTO` to `COMMIT` just to reduce SQL counts in logs without checking query semantics. An inventory check, order count, quota check, or business invariant may depend on pending changes and produce wrong results if unflushed.

### Explicit flush when a query needs the latest state

In a transaction using `COMMIT` where a query must see changes pushed to the DB:

```java
product.changePrice(new BigDecimal("999.00"));

em.flush(); // Explicitly synchronize SQL.

Long count = em.createQuery("""
    select count(p)
    from Product p
    where p.price > :threshold
    """, Long.class)
    .setParameter("threshold", new BigDecimal("500.00"))
    .getSingleResult();
```

An explicit flush call makes the dependency clear, though it carries a cost. Consider whether querying the database right then is truly needed or if it can be computed correctly in memory.

## 12. `FlushMode.MANUAL`: maximum control, high responsibility

Native Hibernate supports `FlushMode.MANUAL`:

```java
import org.hibernate.FlushMode;
import org.hibernate.Session;

Session session = em.unwrap(Session.class);
session.setHibernateFlushMode(FlushMode.MANUAL);
```

With this mode, Hibernate normally synchronizes changes only when code explicitly calls `flush()`. **Do not assume commit automatically flushes all managed changes.**

Dangerous example:

```java
session.setHibernateFlushMode(FlushMode.MANUAL);

Product product = session.find(Product.class, id);
product.changePrice(new BigDecimal("777.00"));

transaction.commit();
// Without an appropriate explicit flush,
// UPDATE may not be executed.
```

The bug here does not necessarily throw an exception: the transaction may commit **without writing updates** sitting in the persistence context.

### When is MANUAL used?

It can be useful when infrastructure understands and controls the Session lifecycle, such as certain read-only transactions or specialized processing pipelines. However, using it in ordinary business layers has many traps:

- Forgetting an explicit `flush` before commit.
- Queries reading stale data because pending changes were not synchronized.
- A third piece of code changing the Session flush mode without restoring it.
- Helpers or frameworks assuming `AUTO` mode.

If flush mode must be changed temporarily, save the old mode and restore it in `finally` with appropriate logic:

```java
FlushMode previous = session.getHibernateFlushMode();

try {
    session.setHibernateFlushMode(FlushMode.MANUAL);
    // Perform tightly controlled work.
} finally {
    session.setHibernateFlushMode(previous);
}
```

In applications using a transaction manager, consider letting the framework manage flush mode rather than changing it from a repository.

## 13. `FlushMode.ALWAYS`: why is it not the default choice?

In native Hibernate, `ALWAYS` requests flushing before every query under Hibernate's policy. It can simplify certain assumptions about synchronized data before queries, but typically increases cost:

```text
set A
SELECT ...
set B
SELECT ...
set C
SELECT ...
```

Each `SELECT` becomes a point requiring dirty checking and synchronization, reducing SQL coalescing and increasing round-trips.

For most applications, `AUTO` is a better balance: Hibernate flushes before a query only when needed based on the information the ORM has.

Do not choose `ALWAYS` merely to ensure native queries see changes when you can control query spaces or place an explicit flush in the right spot.

## 14. JPQL/HQL and native SQL have different auto-flush behavior

Hibernate understands the entity and table structure of JPQL/HQL, so it can usually determine the relevant **query spaces**.

JPQL example:

```java
List<Product> products = em.createQuery("""
    select p
    from Product p
    where p.price > :min
    """, Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

Hibernate knows the query touches the `Product` mapping and related tables; it can compare them against pending actions.

Native SQL, by contrast, is a SQL string supplied by the application. Hibernate may not fully determine all affected tables, especially with stored procedures, views, CTEs, or database functions.

### 14.1. Native queries via `EntityManager`

Example:

```java
Object total = em.createNativeQuery("""
    SELECT COUNT(*) FROM products
    """).getSingleResult();
```

In common Hibernate versions, native queries executed through `EntityManager` in `AUTO` usually trigger a flush to ensure relevant updates are reflected, even when Hibernate does not parse the entire SQL precisely. **Exact behavior must be checked against the Hibernate version and API in use.**

Do not infer: "Because the query is native rather than JPQL, it definitely will not flush."

### 14.2. Native queries via Hibernate `Session`

The native `Session` API has historical and version-specific differences regarding auto-flush for native SQL when affected tables are not declared. In configurations where `Session` does not auto-flush unsynchronized native queries, the query may read stale database state despite pending updates.

A clear way to express the dependency is registering the entity/table the native query involves on `NativeQuery`:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery("""
    SELECT COUNT(*) FROM products
    """);

query.addSynchronizedEntityClass(Product.class);

Object count = query.getSingleResult();
```

Synchronization metadata tells Hibernate that the native query relates to the table mapped by `Product`. Exact flush mechanics and outcomes depend on the native API and version in use.

When a query touches a table not mapped by an entity, Hibernate also has APIs to declare query spaces directly, such as `addSynchronizedQuerySpace(...)` in supported versions. Consult the version documentation before using.

### 14.3. Explicit flush before native SQL when certainty is needed

If a workflow requires native SQL to read results **after all relevant pending changes have been sent to the database**, you can flush explicitly:

```java
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("300.00"));

em.flush();

Object count = em.createNativeQuery(
    "SELECT COUNT(*) FROM products WHERE price >= 300"
).getSingleResult();
```

Here the intent is explicit: entity updates are synchronized within the transaction **before** the native SQL statement. However, explicit flush has cost and does not replace understanding isolation, triggers, other transactions, or DB behavior.

**In summary:** with native SQL, distinguish `EntityManager` vs. `Session`, the specific query API, and declaring synchronized query spaces. Do not apply a single absolute rule to all Hibernate versions.

## 15. Bulk JPQL update/delete and the persistence context

Bulk JPQL DML such as `UPDATE Product p SET p.price = ...` is a special case.

Example:

```java
int affected = em.createQuery("""
    update Product p
    set p.price = :newPrice
    where p.id = :id
    """)
    .setParameter("newPrice", new BigDecimal("500.00"))
    .setParameter("id", id)
    .executeUpdate();
```

Bulk DML executes directly at the database layer and **does not synchronize individual managed entities in the persistence context like normal setters + dirty checking**.

Suppose before the bulk update, `Product(id)` was already loaded:

```java
Product managed = em.find(Product.class, id);
BigDecimal before = managed.getPrice();

em.createQuery("""
    update Product p set p.price = :price where p.id = :id
    """)
    .setParameter("price", new BigDecimal("500.00"))
    .setParameter("id", id)
    .executeUpdate();

// managed.getPrice() may still hold the old value.
```

Here, distinguish:

1. **Auto-flush before executing the bulk query:** Hibernate may need to synchronize relevant pending changes.
2. **The bulk update itself:** runs directly in the DB without modifying fields of already-loaded managed entities.
3. **State in the persistence context after the bulk update:** can be stale and need `clear()`/`refresh()`/workflow redesign.

Example if re-reading is needed:

```java
em.flush(); // Synchronize pending managed changes if needed.
int affected = em.createQuery("""
    update Product p set p.price = :price where p.id = :id
    """)
    .setParameter("price", new BigDecimal("500.00"))
    .setParameter("id", id)
    .executeUpdate();

em.clear(); // Detach all managed entities.

Product fresh = em.find(Product.class, id);
```

**Warning:** `clear()` can discard unflushed changes on other entities. Use it only when boundaries are clear and required changes have already been synchronized.

Bulk updates also have distinct semantics for `@Version` and lifecycle callbacks; they do not automatically replace dirty checking/optimistic locking of normal updates.

## 16. Flush with new entities: `persist`, `SEQUENCE`, and `IDENTITY`

The timing of SQL `INSERT` is not always identical, because identifier generation affects whether Hibernate must send SQL early.

### 16.1. `SEQUENCE`: ID can be available before INSERT

```java
Product product = new Product(
    "Chuột không dây",
    new BigDecimal("350.00")
);

em.persist(product);

Long id = product.getId(); // Usually already assigned with SEQUENCE.
```

Hibernate can obtain an ID from a sequence or an allocated pool, assign it to the entity, and **let the INSERT wait until flush**.

```text
persist(Product)
    |
    +--> generate ID from sequence / pool
    |
    +--> schedule INSERT
                  |
                  v
             flush later
                  |
                  v
           INSERT products
```

Because the ID is known beforehand, INSERTs can be grouped into a JDBC batch when other conditions permit.

### 16.2. `IDENTITY`: may have to INSERT early to obtain ID

If:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

the database usually generates the ID during INSERT. Hibernate often must execute `INSERT` to receive the generated key, even before a normal flush/commit.

This is **early SQL caused by the ID generation strategy**, not meaning all pending updates in the persistence context were flushed or the transaction committed. In some cases Hibernate supports delayed identity insertion, depending on version and transaction state.

Therefore, do not conclude "Hibernate always defers all INSERTs until flush" or "persist never executes SQL".

### 16.3. Flush is not JDBC batching

`hibernate.jdbc.batch_size` determines the ability to batch compatible JDBC statements; `flush` determines when the ORM synchronizes pending actions. The two mechanisms are related but not identical.

Flushing too frequently, such as after every `persist`, usually limits batching opportunities:

```java
for (Product product : products) {
    em.persist(product);
    em.flush(); // Should not be done by default for every row.
}
```

A common approach in batch processing is flushing/clearing in chunks; see the next section.

## 17. Impact of auto-flush on performance

Suppose a transaction creates hundreds of products, yet every few persists runs a query touching the `products` table.

```java
for (int i = 0; i < products.size(); i++) {
    em.persist(products.get(i));

    if (i % 10 == 0) {
        em.createQuery("""
            select count(p) from Product p
            """, Long.class).getSingleResult();
    }
}
```

If the query touches `products` and Hibernate must flush pending inserts before it, the transaction gets split into many early synchronization waves. This increases dirty-checking/SQL-execution count and can shrink batch sizes.

### 17.1. Query only when genuinely needed

If the query is only to display the number of objects created so far in the loop, the application can count in Java without continuously querying the database.

However, if the query checks a DB constraint, computes a system-wide total, or reads data depending on other transactions, you cannot blindly replace it with a local counter. Distinguish **business intent** before optimizing.

### 17.2. Batch flush/clear

Example:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    int batch = 50;

    for (int i = 0; i < products.size(); i++) {
        em.persist(products.get(i));

        if ((i + 1) % batch == 0) {
            em.flush();
            em.clear();
        }
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Meaning:

- `flush()` sends SQL for pending entities.
- `clear()` detaches entities from the persistence context to bound memory.
- `commit()` synchronizes any remaining final batch and confirms the **same transaction**.
- Flushing earlier batches **does not create separate commits**. If the transaction rolls back, already-flushed SQL is normally rolled back per DB semantics.

Watch out for cascades, foreign keys, and entities detached after `clear`: code must not rely on dirty checking of old instances without re-attaching them appropriately.

### 17.3. Auto-flush can be costly even for read-only queries

A `SELECT` query can force the ORM to scan/check dirty state and emit DML before reading. Therefore, if a request interleaves modifying many entities with running aggregate queries, total SQL/round-trips can exceed the statements directly visible in business code.

Yet the solution is **not disabling flush globally**. Review transaction boundaries, query placement, batching, and what changes the query actually needs to observe.

## 18. Flush and database constraint checking

When Hibernate flushes, the database can check constraints:

- `NOT NULL`;
- `FOREIGN KEY`;
- `UNIQUE`;
- `CHECK`;
- version or row-count checks in optimistic locking;
- triggers and certain database logic.

Example:

```java
Product product = new Product(null, new BigDecimal("100.00"));
em.persist(product);

em.flush(); // Can report NOT NULL error right here.
```

Without an explicit flush and without a query forcing synchronization, the error may surface only at commit. This causes the confusion:

> "The error happened at commit, so commit corrupted the data."

In reality, the error source may be an invalid entity persisted earlier; commit was merely the point where Hibernate had to send SQL.

### When early error checking is needed

A service can flush explicitly to force the DB to verify constraints not checked at `persist` time:

```java
@Transactional
public Long createProduct(String name, BigDecimal price) {
    Product product = new Product(name, price);
    em.persist(product);

    em.flush(); // Can detect SQL errors earlier than commit.

    return product.getId();
}
```

However, `flush()` **does not replace commit**; some constraints are designed in the database to be checked **deferred until commit** (*deferrable constraints*), and the transaction can still roll back after flush due to another error.

Therefore, do not say "flush succeeded so the data is definitely valid and will commit". It only confirms the operations synchronized up to that point encountered no fatal error under those conditions.

### `UNIQUE` violation due to operation ordering

Suppose code deletes a row holding a unique value and then inserts a new row using the same unique value in the same transaction. Hibernate's Action Queue does not have to emit SQL in Java call order. If `INSERT` runs before `DELETE`, the database can report a unique constraint violation even though the program "removed the old row first".

In special cases, an explicit flush after the delete can ensure the SQL delete executes before the insert:

```java
em.remove(oldEntity);
em.flush(); // Ensure delete has been synchronized.

em.persist(newEntity);
```

However, this is a transactional decision with clear impact, not a rule to apply to every data replacement. Updating the existing entity or designing unique keys/migrations cleanly may be better.

## 19. Flush and optimistic locking

An entity with `@Version`:

```java
@Version
private Long version;
```

When a dirty entity is flushed, Hibernate may emit equivalent SQL:

```sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
```

If another transaction altered the version so the UPDATE no longer matches the row, Hibernate can detect the optimistic locking conflict at **flush** or at transaction end — depending on when SQL executes.

Example:

```java
Product product = em.find(Product.class, id);

product.changePrice(new BigDecimal("120.00"));

// No exception seen immediately at the setter.
em.flush(); // Can detect stale version here.
```

Do not assume `@Version` only takes effect at commit. The error typically surfaces when the SQL update/row count is checked; flush simply brings that moment earlier.

### Flush cannot prevent all concurrent conflicts

Flush is a SQL synchronization mechanism, **not a lock across all business data**. To protect multi-row invariants or prevent race conditions, you still need appropriate transaction isolation, pessimistic/optimistic locking, or database constraints.

## 20. Flush and transaction state after an error

If `flush()` fails due to a serious JDBC, constraint, or persistence error, **do not continue using the same Session/EntityManager as if it were still clean**.

Anti-example:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    // Bad idea: fix a field and continue committing normally,
    // ignoring transaction / persistence context state.
    product.changePrice(new BigDecimal("1.00"));
}
```

Standard handling in a business transaction:

1. Capture the exception to return an appropriate error response.
2. Mark rollback or roll back the transaction per the active management model.
3. Do not assume the Action Queue and managed state remain in a reliable state for retrying.
4. When a retry is needed, perform it in a fresh unit of work and persistence context.

In Spring environments, JPA/Hibernate exceptions may be translated into Spring exception hierarchies. A transaction already marked rollback-only can cause commit to fail even if upper-layer code caught an exception and continued.

Do not retry a flush on a context that just failed without understanding session/transaction state.

## 21. Transaction isolation: who sees data after flush?

Suppose T1 updates a product's price and flushes, without committing yet:

```text
Transaction T1                       Transaction T2
---------------------------------    -----------------------------
BEGIN
UPDATE products SET price = 120
-- via Hibernate flush
                                     SELECT price FROM products
-- Not yet COMMITted                 -- Visible value depends on
                                     -- isolation and lock behavior
COMMIT
```

Normally, under isolation such as `READ COMMITTED`, T2 does not see T1's uncommitted changes. However, queries inside **transaction T1 itself** can usually read back its own writes.

Therefore:

- **Flush** sends the current transaction's SQL to the database.
- **Commit** confirms the transaction; thereafter other transactions can observe changes per isolation.
- **Isolation** governs how transactions see each other; it cannot be replaced by flush mode.
- **Flush mode** governs when the ORM synchronizes managed changes for queries/commit.

Changing flush mode alone cannot solve dirty reads, phantom reads, or concurrency issues in general.

## 22. Read-only transactions and flush mode

In Spring/Hibernate, a transaction marked:

```java
@Transactional(readOnly = true)
public List<Product> listProducts() {
    return em.createQuery(
        "select p from Product p",
        Product.class
    ).getResultList();
}
```

can be optimized by the framework via read-only configuration and/or Hibernate flush mode. However, **`readOnly = true` is not a security guarantee that no SQL UPDATE can run across every database and configuration**.

Key points to understand:

- It is usually a **hint to the transaction manager/provider** to optimize read paths.
- Some Hibernate integrations may use `MANUAL` or read-only session behavior.
- If code still modifies a managed entity inside a read-only transaction, that change **may not flush** like in a normal write transaction.
- Exact behavior depends on Spring version, transaction manager, and how `EntityManager`/`Session` is managed.

Do not use a read-only transaction for workflows that need to write data and expect Hibernate to auto-synchronize at commit.

### `@Immutable` and read-only managed entities

If an entity is marked immutable via a Hibernate mechanism such as `@Immutable`, Hibernate may skip dirty-checking/generating updates for the entity's state in the normal way. That is a mapping feature, **not a bug where `AUTO` failed to flush**.

When a setter does not produce an `UPDATE`, inspect lifecycle and read-only/immutable mapping too, not just flush mode.

## 23. Querying outside the ORM and state synchronization

A system may use Hibernate and direct JDBC side by side:

```text
EntityManager / Hibernate Session
    |
    | pending UPDATE products
    |
    +--> Direct JDBC query on same/different connection
```

If JDBC code runs before Hibernate flushes, JDBC SQL may miss new state sitting only in the Java persistence context. If JDBC uses a different connection/transaction, isolation and commit also apply even after flush.

Do not assume:

> "Hibernate updated the object, so every JDBC SQL query in the application immediately reads the new value."

When mixing ORM with JDBC, determine:

- Does JDBC participate in the **same transaction**?
- Does it use the same connection managed by the transaction manager?
- Has the ORM flushed necessary changes?
- Does the query read the right table/state?
- Do direct JDBC edits make Hibernate's persistence context stale?

If modifying data directly via JDBC, Hibernate does not automatically update already-loaded managed entities. `refresh`/`clear` or workflow separation may be needed to avoid stale cache state.

## 24. Common misconceptions

### "Does AUTO mean flushing before every SELECT?"

No. For JPQL/HQL, Hibernate normally checks **query spaces** against pending actions. Queries reading unrelated tables can run without flushing other pending updates. Native SQL follows rules per API/version.

### "If I don't call flush, Hibernate will never run UPDATE?"

No. Commit normally flushes pending changes in common modes. Relevant AUTO queries can also trigger flush.

### "Once flushed, is the data committed?"

No. SQL may execute inside an open transaction. Rollback can discard flushed changes.

### "Just modified an entity and a query sees the new value — does that mean the DB ran UPDATE?"

Not necessarily. If the query is satisfied via the persistence context, or JPA guarantees query visibility differently, observing the Java value does not by itself prove a SQL UPDATE ran. Distinguish identity map, JPQL/HQL, and native SQL.

### "Does COMMIT flush mode forbid queries from seeing pending changes?"

That is imprecise. JPA does not guarantee the effect of pending changes on queries under COMMIT mode in the same way as AUTO; some queries may still see changes depending on access path and implementation. Do not build invariants on incidental behavior.

### "Does MANUAL also auto-flush at commit because commit exists?"

Do not assume so. With Hibernate `MANUAL`, the user/infrastructure must call explicit flush where needed; pending changes may go unwritten.

### "Is calling flush after every persist safer and faster?"

No. It can shrink batches, increase SQL/round-trips, and incur dirty-checking overhead; moreover flush is neither commit nor full business validation.

### "Do native SQL on Session and EntityManager share identical auto-flush?"

Do not assert unconditionally. Native SQL handling and synchronization metadata can differ by API and Hibernate version.

### "Will turning off auto-flush eliminate N+1?"

No. N+1 relates to entity/association fetching. Flush is the mechanism for synchronizing write changes; changing flush mode is not a fix for N+1.

### "If flush fails, can I just catch it and try committing anyway?"

Dangerous. The persistence context and transaction may be in a failed or rollback-only state. Usually you must roll back and start a fresh unit of work.

### "Does Hibernate run SQL in the exact order code calls persist/remove?"

No general guarantee. Hibernate orders actions by dependencies and internal rules, so statement order at flush can differ from Java call order.

## 25. Decision table when observing flush timing

| Scenario | Typical Hibernate behavior in AUTO | Reason |
|---|---|---|
| Modify managed Product, no query yet, no commit yet | No immediate `UPDATE` needed | State awaiting dirty checking/flush |
| Modify Product then JPQL query `products` table | May flush before query | Pending change may affect result |
| Modify Product then JPQL query unrelated table | May skip flush before query | Non-intersecting query spaces |
| Persist Product with SEQUENCE | May assign ID immediately, INSERT waits for flush | Generator knows ID before insert |
| Persist Product with IDENTITY | May INSERT early to obtain ID | Database generates key on insert |
| Call `em.flush()` in transaction | Synchronizes applicable pending operations | Explicit flush |
| Call commit in AUTO/COMMIT | Synchronizes remaining pending changes then commits | Transaction completion |
| Run JPQL in COMMIT | May skip flushing before query | Mode defers query auto-flush |
| Run query in Hibernate ALWAYS | Flushes before query per policy | Native flush mode |
| Commit in Hibernate MANUAL without flush | May fail to write pending changes | Manual-flush-only policy |
| Native SQL via EntityManager | Typically flushes in AUTO per provider behavior | Query spaces cannot be fully inferred |
| Native SQL via Session | Depends on version and registered query spaces | Check API and synchronization |
| Bulk JPQL UPDATE | May auto-flush beforehand, then direct DB update | Bulk DML does not auto-update managed fields |
| Transaction rollback after flush | SQL was sent, but uncommitted changes are discarded | Flush differs from commit |

This table describes typical behavior. For production applications, verify against your exact Hibernate version, transaction manager, dialect, and actual SQL.

## 26. Combined example: update, related query, unrelated query, commit

Suppose the application has two entities:

- `Product` mapped to table `products`.
- `AuditEvent` mapped to table `audit_events`.

Workflow:

```java
@Transactional
public ProductReport updateAndReport(Long productId) {
    Product product = em.find(Product.class, productId);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(new BigDecimal("250.00"));

    // Query reading only audit_events.
    Long auditCount = em.createQuery("""
        select count(a) from AuditEvent a
        """, Long.class)
        .getSingleResult();

    // Query reading products, may force AUTO flush of pending Product update.
    Long expensiveCount = em.createQuery("""
        select count(p)
        from Product p
        where p.price >= :minPrice
        """, Long.class)
        .setParameter("minPrice", new BigDecimal("200.00"))
        .getSingleResult();

    return new ProductReport(auditCount, expensiveCount);
    // Transaction manager commits after method completes.
}
```

This example assumes `ProductReport` is a DTO/record with a matching constructor, Spring actually manages the transaction, and flush mode is AUTO. Expected sequence illustration:

```text
find Product
    |
changePrice(250.00)
    |
query AuditEvent count
    |  does not overlap products; usually no need to flush Product
    v
query Product count
    |  overlaps products
    +--> dirty checking / UPDATE Product if needed
    +--> SELECT count(Product)
    |
return DTO
    |
transaction commit
    |  flush remaining pending changes (if any)
    +--> COMMIT
```

Specifically, the presence of the **Product query after modifying Product** causes the `UPDATE` to potentially occur before transaction commit. Removing that query can let `UPDATE` be deferred until commit in normal AUTO mode.

## 27. How to observe actual behavior when learning and debugging

To understand flush timing, experiment against a **test database** using a resource-local transaction or a properly configured Spring `@Transactional` service.

### Experiment 1: setter only then commit

- Load `Product`.
- Change price.
- Run no query and no explicit flush.
- Observe the SQL `UPDATE` appearing when the transaction ends.

### Experiment 2: setter then JPQL query on same table

- Change price of a managed Product.
- Run an aggregate/filter query on `Product`.
- Observe that SQL `UPDATE` can appear before `SELECT`.

### Experiment 3: setter then JPQL query on another table

- Modify Product.
- Query `AuditEvent` without touching the products table.
- Compare with Experiment 2: Hibernate may not yet need to flush the Product change before the query.

### Experiment 4: COMMIT flush mode

- Set `FlushModeType.COMMIT` in a transaction.
- Modify Product then run aggregate query.
- Compare query result with the in-memory managed Product state.
- Commit and observe the update SQL.

### Experiment 5: explicit flush then rollback

- Modify Product.
- Call `em.flush()`.
- Then roll back.
- Reload Product in a new transaction/context and observe that committed data remains unchanged.

### Experiment 6: native query

- Run a native query via `EntityManager`.
- Run an equivalent query via `Session` or `NativeQuery` with a declared synchronized entity.
- Observe differences on your current Hibernate version rather than extrapolating from one call style.

### Reading SQL logs properly

- `SELECT`, `UPDATE`, and `INSERT` may appear in an order different from Java statements.
- With JDBC batching, Hibernate SQL-level logs do not always reveal physical batch sends.
- If second-level cache is enabled or an entity is already managed, SQL count may drop.
- Do not call `nextval` just to "inspect" a sequence in production; it consumes sequence values.
- If flush already ran once, commit afterward may have no remaining DML SQL to execute; that is normal.
- Watch constraint/optimistic lock exceptions at flush or commit to understand when SQL actually executes.

## 28. Process for choosing flush mode and explicit flush

A practical approach:

1. **Start with `AUTO`.** It is the standard mode and keeps in-transaction query behavior predictable.
2. **Define clear transaction boundaries.** Services/Units of Work should own commit/rollback.
3. **Let dirty checking work with managed entities.** Do not call `persist` or `flush` after every setter.
4. **Identify queries that must see pending changes.** If a query depends on newly modified state, keep `AUTO` or use explicit flush in special cases.
5. **Measure cost if a transaction interleaves writes with many queries.** Consider grouping operations or restructuring the workflow before changing flush mode.
6. **Distinguish JPQL/HQL from native SQL.** When using native queries, verify synchronization APIs and version.
7. **Use `COMMIT`/`MANUAL` only when consequences are understood.** Especially with MANUAL, design explicit flushes before points that must persist.
8. **Do not use flush as a transaction/locking substitute.** Flush is uncommitted and does not protect all race conditions.
9. **Account for bulk DML and direct JDBC.** Those operations can leave persistence context state stale.
10. **When flush fails, handle the failed transaction properly.** Do not continue as if the persistence context were intact.

## 29. Key takeaways

- **Dirty checking** tracks managed entities; Hibernate usually emits `UPDATE` only at flush when changes needing synchronization are found.
- **Flush** sends SQL to the database within the transaction; **commit** confirms the transaction; the two are not synonymous.
- In **`AUTO`** mode, Hibernate usually auto-flushes **before queries that may be affected by pending changes**, not necessarily before every JPQL/HQL query.
- Hibernate can determine relevance via **query spaces**: tables read by the query vs. tables targeted by unflushed writes.
- Queries on unrelated tables may skip flushing; joins/subqueries involving modified tables can still trigger a flush.
- **At commit**, Hibernate normally flushes remaining pending changes; commit need not emit DML if everything was already flushed earlier.
- JPA provides **`FlushModeType.AUTO`** and **`COMMIT`**; native Hibernate adds levels such as **`ALWAYS`** and **`MANUAL`**.
- With **`COMMIT`**, pre-commit queries are not guaranteed to see all pending changes as in AUTO; with **`MANUAL`**, do not expect commit to auto-flush.
- Native SQL via **`EntityManager`** and **`Session`** can differ in auto-flush behavior; check API/version and synchronized query spaces.
- IDENTITY can cause `INSERT` to run early to retrieve the generated key; early SQL does not mean the entire context flushed or the transaction committed.
- Bulk JPQL DML and direct JDBC can leave **managed entities stale**, requiring deliberate persistence context management.
- Flushing too frequently hurts batching and performance; chunked flush/clear suits many batch tasks better.
- Constraint or optimistic locking errors can surface **at flush**, not exclusively at commit.
- If flush fails, you usually must roll back and start a fresh unit of work.

**Conclusion:** Hibernate lets applications work with a consistent in-memory entity graph while deferring SQL until needed. Flush timing before queries or at commit balances **accurate query results, performance, and transaction lifecycle**. To use it accurately, always distinguish **managed state in the persistence context**, **synchronized but uncommitted SQL**, and **data confirmed by the database after commit**.
