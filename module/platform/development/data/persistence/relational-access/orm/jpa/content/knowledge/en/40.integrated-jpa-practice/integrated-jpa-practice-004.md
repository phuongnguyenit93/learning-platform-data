# Updating a Managed Entity and Observing When SQL Is Generated

When working with Jakarta Persistence (JPA), a simple mutation like `product.setName("New Keyboard")` can cause the database to be updated even though the program never calls `update()` or `save()`. However, **the SQL `UPDATE` statement is usually not sent the moment the setter is called**. JPA tracks changes to entities inside the *persistence context*, then synchronizes pending changes to the database at an appropriate point, typically at *flush*.

This is an integrated practice to clearly observe the relationship between:

- **Managed entities** and *dirty checking*.
- **Persistence context**, entity states, and initial state snapshots.
- **Flush** (synchronizing pending operations) and **commit** (completing the transaction).
- JPQL queries, `EntityManager.flush()`, flush mode settings, and when SQL is actually emitted.
- SQL and bind parameter logging to observe JPA provider behavior, typically Hibernate in Spring Boot.

## 1. Predicting Results Before Running

Consider code running **inside a transaction**:

```java
CatalogProduct product = entityManager.find(CatalogProduct.class, 1L);
product.rename("Mechanical Keyboard");
// Never call repository.save(product)
// Never call entityManager.merge(product)
```

If `product` is a *managed* entity and JPA detects that the `name` property changed, the provider can generate SQL on flush:

```sql
UPDATE catalog_products
SET name = ?, version = ?
WHERE id = ? AND version = ?;
```

This is **illustrative SQL**, not a guarantee of column ordering or statement count: Hibernate may update additional mapped columns, batching can change how JDBC sends statements, and the exact SQL depends on mapping/provider configuration.

A typical sequence:

```text
BEGIN TRANSACTION
  |
  |-- find(id) --------> SELECT ... FROM catalog_products
  |
  |-- setName(...) ----> Mutate object in memory
  |                      (likely no UPDATE yet)
  |
  |-- flush() ---------> UPDATE catalog_products ...
  |
  |-- commit() --------> COMMIT
  |
END TRANSACTION
```

Note: `flush()` **is not** `commit()`. After flushing, a transaction can still roll back, so the SQL statements just sent do not become committed data.

## 2. Preparing the Practice Environment

The examples use Java, Spring Boot 3.x, Spring Data JPA, Hibernate 6.x, the PostgreSQL JDBC driver, and a practice database. Core JPA APIs use the `jakarta.persistence` package, not the legacy `javax.persistence` package.

Equivalent dependencies are needed:

```text
spring-boot-starter-data-jpa
postgresql                 (runtime)
spring-boot-starter-test   (test)
```

Reference configuration for an **isolated development environment**:

```yaml
# application-local.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/jpa_lab
    username: jpa_lab
    password: ${JPA_LAB_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: create-drop
    properties:
      hibernate:
        format_sql: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

`ddl-auto: create-drop` is only suitable for disposable test databases. In environments with real data, use controlled migrations (e.g., Flyway/Liquibase) and generally do not let Hibernate drop/recreate tables.

In Spring Boot with Hibernate 6, the `org.hibernate.SQL` logger displays SQL while `org.hibernate.orm.jdbc.bind` shows bound parameter values at TRACE level. Do not enable bind logging containing sensitive data in production. Logger names may differ in Hibernate 5 or other providers.

Sample log output might look like:

```text
DEBUG org.hibernate.SQL : select ... from catalog_products where id=?
TRACE org.hibernate.orm.jdbc.bind : binding parameter (1:BIGINT) <- [1]

DEBUG org.hibernate.SQL : update catalog_products
                          set name=?, price=?, version=?
                          where id=? and version=?
```

When an SQL statement appears in the logs reflects when the provider prepares/executes the statement at the JDBC layer; it is not proof that the transaction committed. If the driver or provider enables JDBC batching, verifying *actual execution counts* requires JDBC statistics, tracing, or database observation.

## 3. Creating an Entity to Observe Dirty Checking

Design a minimal entity with `name`, `price`, and `version`:

```java
package com.example.jpa.lab;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "catalog_products")
public class CatalogProduct {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "catalog_product_seq_gen")
    @SequenceGenerator(
        name = "catalog_product_seq_gen",
        sequenceName = "catalog_product_seq",
        allocationSize = 1)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    protected CatalogProduct() {
        // No-arg constructor required by JPA.
    }

    public CatalogProduct(String name, BigDecimal price) {
        this.name = Objects.requireNonNull(name);
        this.price = Objects.requireNonNull(price);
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

    public long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = newPrice;
    }
}
```

**Mapping decisions:**

- `@Entity` and `@Id` mark the entity and its identity.
- `@GeneratedValue(strategy = SEQUENCE)` uses a sequence; on PostgreSQL, Hibernate can fetch the sequence value during `persist()`, while `INSERT` usually waits until flush. This separates ID allocation from row insertion.
- `@Version` enables optimistic locking. With Hibernate, `UPDATE` can include `WHERE id=? AND row_version=?` and increment the version on changes. It also makes experiments easier to observe.
- `rename()` and `changePrice()` only mutate Java object fields; by themselves they make no JDBC calls.
- No `save()` method is needed on the entity. The `EntityManager` managing the entity coordinates writes.

The example model assumes a DB supporting sequences, such as PostgreSQL. For MySQL or other DBMSs, the ID generation strategy and DDL may need adjustments.

## 4. Main Experiment: Modifying a Managed Entity Then Flushing

Create an integration test using `EntityManager` directly to control observation checkpoints. `@SpringBootTest` loads the application and persistence setup; `@Transactional` holds a transaction for the test method.

```java
package com.example.jpa.lab;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Transactional
class ManagedEntitySqlTimingTest {

    @PersistenceContext
    EntityManager em;

    @Test
    void updatesManagedEntityAtFlush() {
        // 1) Seed data isolated to this experiment.
        CatalogProduct seed = new CatalogProduct(
            "Standard Keyboard",
            new BigDecimal("350000.00"));
        em.persist(seed);
        em.flush();
        Long id = seed.getId();

        // 2) Evict seed entity from the persistence context,
        //    so the next find must actually read the DB.
        em.clear();

        // 3) SELECT and bring entity into MANAGED state.
        CatalogProduct managed = em.find(CatalogProduct.class, id);
        assertThat(em.contains(managed)).isTrue();
        System.out.println("A: after find");

        // 4) Mutate object in memory only.
        managed.rename("Mechanical Keyboard");
        System.out.println("B: after rename");

        // 5) Synchronize pending changes to DB.
        em.flush();
        System.out.println("C: after flush");

        // 6) Clear context memory and reload from DB.
        em.clear();
        CatalogProduct reloaded = em.find(CatalogProduct.class, id);

        assertThat(reloaded.getName()).isEqualTo("Mechanical Keyboard");
        assertThat(em.contains(reloaded)).isTrue();
    }
}
```

### Milestone Analysis

| Milestone | Code | State | Typical SQL |
| --- | --- | --- | --- |
| Seed data | `persist(seed)` | seed becomes managed | May fetch sequence immediately; `INSERT` depends on provider/ID strategy |
| Push seed to DB | `flush()` | insert synchronized in transaction | `INSERT` if not already emitted |
| Clear context | `clear()` | seed becomes detached | No `DELETE` or `UPDATE` needed |
| Reload | `find(id)` | A new managed entity | `SELECT` since context is empty |
| Mutate field | `rename(...)` | Still managed, becomes dirty | Normally no `UPDATE` yet |
| Synchronize | `flush()` | Provider diffs changes and flushes SQL | `UPDATE` |
| Reload again | `clear(); find(id)` | Reads DB instead of stale context | `SELECT` returning new name |

At the moment **B** prints, Hibernate in its typical setup has not yet sent an `UPDATE`, because no flush occurred after the setter. When `em.flush()` runs, the `UPDATE` log appears **before** line **C** prints if SQL succeeds. That is the clearest observable proof of flush timing.

Because the test carries `@Transactional`, the Spring test framework normally **rolls back the transaction at the end of the test**. Querying the new value after `flush()` only proves the database received the change inside the **current transaction**, not that it committed or became visible to users in other transactions.

### Condensed Sample Log

```text
Hibernate: select nextval('catalog_product_seq')
Hibernate: insert into catalog_products
           (name,price,row_version,id) values (?,?,?,?)
Hibernate: select ... from catalog_products where id=?
A: after find
B: after rename
Hibernate: update catalog_products
           set name=?,price=?,row_version=?
           where id=? and row_version=?
C: after flush
Hibernate: select ... from catalog_products where id=?
```

This is a **sample log illustrating typical behavior**, not copied output from an actual execution. Actual SQL may vary in aliases, column order, sequence syntax, batching, and provider settings.

## 5. How Does Dirty Checking Work?

Inside a persistence context, the EntityManager tracks entity identity and state. When loading an entity, the provider typically keeps the information needed to detect changes; with Hibernate, this mechanism relies on snapshots or bytecode enhancement depending on configuration.

```text
After find():
  DB                managed entity in persistence context
  name = "A"  --->  name = "A"
                    snapshot ~ "A"

After rename("B"):
  DB                managed entity
  name = "A"        name = "B"
                    snapshot ~ "A"

At flush():
  Compare state -> dirty -> send UPDATE
  DB (in transaction) : name = "B"
```

There is no `update()` method on `EntityManager`: Jakarta Persistence manages an **identity map** and dirty checking for managed instances.

If within **the same persistence context** you call:

```java
CatalogProduct first = em.find(CatalogProduct.class, id);
CatalogProduct second = em.find(CatalogProduct.class, id);

assert first == second;
```

normally `first` and `second` point to the exact same Java object, because a persistence context maintains a single instance per entity identity. The second `find()` usually does not issue a new `SELECT`. This also explains why calling `find()` right after a setter is **not a reliable way to verify what was written to the DB**: it may simply return the in-memory object.

To inspect actual DB contents via EntityManager, consider `flush()` and `clear()`, or read from a separate transaction/connection under an appropriate isolation level. Reading from another connection **before commit** will not necessarily see flushed data.

### Not Every Setter Emits an UPDATE

For example:

```java
managed.rename("Standard Keyboard");
em.flush();
```

If the name was already `"Standard Keyboard"`, Hibernate may skip emitting an `UPDATE` when it sees no state changed. Similarly, changing a value and changing it back to the original value before flush can result in no update at the end. Details of type comparisons and enhanced dirty tracking depend on provider/mapping; never deduce SQL counts solely from setter calls.

### UPDATE May Include Unchanged Columns

By default, Hibernate can generate an `UPDATE` containing many mapped columns, even when only `name` changed. Hibernate-specific features like `@DynamicUpdate` can trim the updated column list in some situations, yet introduce provider coupling, affect statement caching/batching, and require testing. This lab does not need `@DynamicUpdate`.

## 6. Flush and Commit Are Two Separate Events

| Concept | Purpose | Guarantee |
| --- | --- | --- |
| `persist()` | Makes a new entity managed and schedules insert | Does not mean data is committed |
| Mutating managed entity fields | Changes object inside persistence context | Does not guarantee immediate SQL |
| `flush()` | Synchronizes pending changes to DB via SQL | Changes can still roll back |
| `commit()` | Ends transaction successfully | Changes committed per DB rules |
| `rollback()` | Aborts transaction | Pending changes and uncommitted SQL do not commit |
| `clear()` | Detaches all entities from persistence context | Does not abort transaction or roll back flushed SQL |

In a successful transaction, the provider normally flushes automatically before or during commit to sync pending changes. Hence, calling a setter and exiting a normal `@Transactional` method still persists updates when the transaction commits.

```java
@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameProduct(long id, String newName) {
        CatalogProduct product = em.find(CatalogProduct.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }
        product.rename(newName);
        // No need for em.merge(product) because product is managed.
        // SQL UPDATE will normally occur on transaction flush/commit.
    }
}
```

With Spring proxy-based transactions, `@Transactional` normally must be invoked through a proxy from outside the bean; an internal `this.renameProduct(...)` call does not trigger transaction advice under standard proxy configs. Without an active transaction of proper scope, update behavior can differ from expectations, especially when entities are detached.

### Flush Does Not Alter Transaction Isolation

For example:

```text
Transaction T1: UPDATE name='B' (via flush), uncommitted
Transaction T2: SELECT same row
```

Under a common isolation level like READ COMMITTED, T2 normally will not see `'B'` until T1 commits, whereas T1 itself can read back its own modified value. Specifics like MVCC, locks, and isolation depend on the DBMS.

If T1 rolls back, the committed value remains the prior one. Never use `flush()` to force external readers to "peek early" at uncommitted transaction data.

## 7. AUTO Flush: Queries Can Surface SQL Early

By default, JPA uses `FlushModeType.AUTO`. Providers must ensure relevant queries within scope reflect pending changes per the JPA contract, and may flush before querying to achieve that. Hibernate typically decides whether to flush based on overlaps between pending changes and the tables touched by the query.

Example after `rename()`:

```java
CatalogProduct product = em.find(CatalogProduct.class, id);
product.rename("Mechanical Keyboard");

Long count = em.createQuery(
    "select count(p) from CatalogProduct p where p.name = :name",
    Long.class)
    .setParameter("name", "Mechanical Keyboard")
    .getSingleResult();
```

With Hibernate in AUTO mode, a JPQL query over `CatalogProduct` typically flushes pending updates on the same table before running `SELECT COUNT`. Sample log:

```text
UPDATE catalog_products ...     -- flushed before query
SELECT count(*) FROM catalog_products WHERE name=?
```

Important point: **there is no rule that "every SELECT triggers a flush"**. Depending on provider and query type, if a query does not affect tables with pending changes, Hibernate may skip flushing. Native SQL, `EntityManager`, and Hibernate's `Session` API also differ in query space detection and synchronization. Whenever you need to know the exact moment SQL is sent, **call flush explicitly** at the required boundary.

### FlushModeType.COMMIT

```java
em.setFlushMode(FlushModeType.COMMIT);
```

In COMMIT mode, the provider usually defers flushing until commit, and the visibility of unflushed changes to queries is not as strictly specified as in AUTO mode. Do not pick COMMIT just to reduce SQL if business logic needs read-your-writes across queries before commit.

If you run a JPQL COUNT before commit in COMMIT mode, the result may not reflect new values on managed objects. When reliable DB results are needed, call `em.flush()` before querying or structure the transaction accordingly.

### Hibernate-Specific FlushModes

Hibernate also exposes `ALWAYS`, `AUTO`, `COMMIT`, and `MANUAL` via its native API. These do not match the standard `jakarta.persistence.FlushModeType` enum one-to-one. For instance, with Spring `@Transactional(readOnly = true)`, Hibernate/Spring setups may optimize flush modes or read-only entity loading. Do not rely on read-only transactions to perform data updates.

## 8. When Should You Call Flush Explicitly?

Normally, **you do not need `flush()` after every setter**. Flushing too frequently increases round trips, hurts batching, and can hold locks longer.

Reasonable cases include:

1. **Needing constraint errors early:** detecting unique/foreign key/check violations at a specific point in code rather than waiting until commit; keep in mind deferrable constraints still wait until commit.
2. **Needing SQL effects inside the transaction before a subsequent step:** such as invoking a stored procedure or native query that depends on recently updated state.
3. **Managing large batches:** flushing in batches and clearing to bound the number of managed entities in memory.
4. **Practice/observation:** establishing a precise checkpoint where an UPDATE log must appear.

Batch update example:

```java
for (int i = 0; i < products.size(); i++) {
    CatalogProduct product = products.get(i);
    product.changePrice(calculatePrice(product));

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
em.flush();
em.clear();
```

**Important condition:** the pattern above is only safe if the entities to be updated are still managed when mutated. After `clear()`, remaining objects in `products` become detached; if the loop keeps mutating those detached objects, JPA will not automatically persist them. In real batches, query data page-by-page from the DB, process, flush and clear, then load the next batch. Moreover, `flush()` and `clear()` do not split one large transaction into multiple smaller transactions; committing per batch requires separate transaction orchestration.

## 9. Comparing Managed, Detached, New, and Removed

JPA entities have key lifecycle states:

| State | Origin | Effect of Mutating Fields |
| --- | --- | --- |
| New/transient | `new CatalogProduct(...)` not yet persisted | Not automatically written to DB |
| Managed | `find()`, query returning entities in context, or `persist()` | Subject to dirty checking and sync on flush |
| Detached | `detach()`, `clear()`, closing context | Not tracked automatically; must re-merge per JPA rules |
| Removed | `remove()` on a managed entity | Pending `DELETE` on flush, aside from special edge cases |

Experiment with detached entities:

```java
CatalogProduct product = em.find(CatalogProduct.class, id);
em.detach(product);

assert !em.contains(product);
product.rename("Name from detached object");
em.flush();
```

Mutating `product` fields after `detach()` does not emit an `UPDATE` for that instance. To bring state from a detached object back into the persistence context, `merge()` is typically used:

```java
CatalogProduct detached = em.find(CatalogProduct.class, id);
em.detach(detached);
detached.rename("New name");

CatalogProduct managedCopy = em.merge(detached);
assert em.contains(managedCopy);
assert !em.contains(detached);

em.flush();
```

`merge()` **returns a managed instance** holding the merged state; the original `detached` object **does not** become managed itself. Merge may also query the DB before flush. Thus, after merging, work with `managedCopy` for any further updates.

When an entity is already managed, mechanically calling `merge()` or `Spring Data repository.save(entity)` is unnecessary for dirty checking to work. In Spring Data JPA, `save()` on an existing entity normally routes through `merge()` depending on newness detection; that **does not mean UPDATE executes immediately at the save call**.

## 10. Experiment: Mutating Without Explicit Flush

Goal: observe SQL appearing at transaction completion.

```java
@Service
public class ProductCommandService {

    private final EntityManager em;

    public ProductCommandService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void changeName(Long id, String newName) {
        CatalogProduct product = em.find(CatalogProduct.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Unknown id: " + id);
        }

        product.rename(newName);
        System.out.println("Called rename; no flush requested yet");
        // No explicit flush.
    }
}
```

When `changeName()` is invoked via a Spring transaction proxy, the transaction begins before the body executes. After the method returns to the interceptor, the commit mechanism runs, flushing pending changes as needed.

Output typically follows this order:

```text
SELECT ... WHERE id = ?
Called rename; no flush requested yet
UPDATE ... WHERE id = ? AND row_version = ?
COMMIT (not necessarily logged under the Hibernate SQL logger)
```

If `changeName()` is called inside an existing outer transaction, commit timing depends on propagation: returning from the method does not mean the outer transaction committed. With `@Transactional(propagation = REQUIRED)`, the method joins the current transaction and SQL may continue waiting until the outer transaction flushes/commits.

## 11. Distinguishing `flush()`, `clear()`, and `refresh()`

These three operations are often confused when inspecting SQL:

```java
CatalogProduct p = em.find(CatalogProduct.class, id);
p.rename("Unflushed name");

em.flush();   // Synchronizes pending UPDATE.
em.clear();   // Evicts all managed entities from the persistence context.

CatalogProduct fromDatabase =
    em.find(CatalogProduct.class, id); // Typically SELECTs again.
```

In contrast:

```java
CatalogProduct p = em.find(CatalogProduct.class, id);
p.rename("Temporary in-RAM edit");

em.refresh(p);
```

`refresh()` reloads persistent state from the database into the managed entity. It can discard unflushed changes on the object (exact behavior and query timing depend on flush mode/provider); never use refresh as a way to "save" an object. For illustration, try `refresh()` in a transaction with isolated sample data and inspect `name` afterward.

`clear()` does not roll back already flushed changes. However, calling `clear()` **before flush** drops memory-only pending changes because entities become detached. When you want to keep them, flush before clearing.

## 12. Bulk Updates and the Stale Persistence Context Problem

JPQL bulk `UPDATE` and `DELETE` act directly on the database via a separate path, **without updating individual managed objects** in the persistence context like setters do:

```java
CatalogProduct p = em.find(CatalogProduct.class, id);

int updated = em.createQuery(
    """
    update CatalogProduct p
    set p.name = :name
    where p.id = :id
    """)
    .setParameter("name", "Name from JPQL bulk update")
    .setParameter("id", id)
    .executeUpdate();

// p may still hold the old name in memory.
```

Bulk operations bypass per-entity dirty checking and usually do not increment `@Version` automatically unless explicitly handled. They can also leave the persistence context stale:

```java
em.clear();
CatalogProduct latest = em.find(CatalogProduct.class, id);
```

After a bulk operation, if other pending changes exist in the persistence context, flush/clear ordering must be planned carefully to avoid losing updates or accidentally overwriting data. In Spring Data JPA, `@Modifying(clearAutomatically = true, flushAutomatically = true)` coordinates this via configuration, yet its effect on other managed entities in the same transaction must be understood.

Bulk updates suit conditional multi-row updates. They do not replace setters on managed entities when business rules need callbacks, per-entity optimistic locking, or domain invariants.

## 13. INSERT, IDENTITY, and SQL Ordering Cases

To avoid the false conclusion that "all SQL only appears at flush", distinguish ID generation strategies:

- With `GenerationType.SEQUENCE`, the provider may fetch a sequence value right at `persist()` and defer `INSERT` until flush.
- With `GenerationType.IDENTITY`, the provider usually must execute `INSERT` early so the DB generates the ID, so `INSERT` may appear right at `persist()` in some cases. Details depend on transaction and provider.
- With assigned IDs, the entity has an ID before persist, yet that does not ensure `INSERT` was sent.
- With JDBC batching, multiple statements may be batched together at flush. A "prepared" SQL log line does not always represent an isolated executed statement.

Therefore, when observing SQL timing, categorize `SELECT`, sequence operations, `INSERT`, `UPDATE`, `DELETE`, and transaction completion separately.

## 14. `@Version` Helps Check Write Contention

For entities with `@Version`, Hibernate's normal SQL `UPDATE` includes the current version in `WHERE` and increments it upon a successful write:

```sql
UPDATE catalog_products
SET name = ?, price = ?, row_version = ?
WHERE id = ? AND row_version = ?;
```

If another transaction already updated the same entity and incremented the version, the current transaction can detect the conflict via updated row count and throw `OptimisticLockException` or the corresponding provider/Spring exception.

Two-transaction experiment:

```text
T1: SELECT id=1, row_version=0
T2: SELECT id=1, row_version=0
T1: change name, flush + commit -> row_version=1
T2: change price, flush or commit with WHERE version=0
    -> no matching row updated
    -> optimistic locking error
```

Do not simulate two transactions by calling `em.find()` twice in the same context: both calls may return the same managed object. Two independent transactions with separate persistence contexts are needed. Lock wait behavior and error timing also depend on DBMS/isolation.

If using JPQL bulk updates or direct native SQL updates, explicitly manage `row_version` yourself, as those statements do not automatically follow managed-entity dirty checking.

## 15. Measuring SQL Counts and Managing Logs

### SQL Logging Is the First Observation Tool

With Hibernate 6:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

You usually do not need `spring.jpa.show-sql=true` at the same time, since `show-sql` prints to stdout and duplicates logging output. Configured logging per environment is easier to control.

### Hibernate Statistics

To observe flush counts and other metrics in a test environment:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true
```

Hibernate provides `Statistics` on `SessionFactory`, which is a provider-specific API. Hibernate's counters do not always correspond one-to-one with executed JDBC SQL statements when batching, caching, or statement preparation are involved. To measure real SQL and statement durations, use a datasource proxy, JDBC tracing, or properly configured database monitoring.

Do not leave full bind logging, statistics, and SQL debug enabled long-term under heavy load, as they degrade performance and risk leaking sensitive information to logs.

### Adding Checkpoints in Code

A convenient comparison approach:

```java
log.info("STEP A: before find");
CatalogProduct product = em.find(CatalogProduct.class, id);

log.info("STEP B: before change");
product.rename("New name");

log.info("STEP C: before flush");
em.flush();
log.info("STEP D: after flush");
```

Reading logs along the timeline:

```text
STEP A
SELECT ...
STEP B
STEP C
UPDATE ...
STEP D
```

Logs from multiple requests/threads can interleave. In concurrent runs, attach a correlation ID or transaction/request ID so you do not mistake another request's SQL for your experiment. Application log entries also do not guarantee perfectly synchronized clocks across distributed log sinks.

## 16. Extended Practice by Scenario

After finishing the basic experiment, vary **one factor at a time** and compare logs.

| Scenario | Change in Code | Prediction to Verify |
| --- | --- | --- |
| A | Call `rename()`, no explicit flush, transaction commits | UPDATE happens when provider flushes before/during commit |
| B | Call `rename()`, then `em.flush()` | UPDATE appears right at flush |
| C | Call setter with exact initial value | May emit no UPDATE since not dirty |
| D | `clear()` before flush, then commit | Unflushed changes on detached object do not auto-sync |
| E | `detach()`, edit field, then flush | No UPDATE for detached instance from setter alone |
| F | `merge(detached)`, flush | May SELECT to merge; UPDATE on flush if changed |
| G | Call JPQL query on same entity before flush | AUTO mode may flush before query |
| H | Use `FlushModeType.COMMIT` then query | Query may not reflect pending changes |
| I | JPQL bulk update then read old managed object | Object in context may be stale |
| J | Two transactions edit same `@Version` entity | One transaction may hit optimistic lock conflict |

During practice, give each case its own data and transaction so logs from earlier cases do not skew observations of later ones.

### Reasoning Questions Before Reading Logs

**Case 1 — How many `UPDATE`s for two consecutive setters?**

```java
CatalogProduct p = em.find(CatalogProduct.class, id);
p.rename("Name A");
p.rename("Name B");
em.flush();
```

In typical Hibernate behavior, the provider compares the final state of the entity at flush, so it may emit only **one UPDATE**. This differs from executing two direct JDBC `UPDATE` statements.

**Case 2 — Why does `find()` return the new value even before flush?**

```java
CatalogProduct p = em.find(CatalogProduct.class, id);
p.rename("Name C");
CatalogProduct same = em.find(CatalogProduct.class, id);
```

`same` is usually the same managed instance as `p`; the new value may simply come from RAM, not proving the database received an UPDATE.

**Case 3 — Flush succeeded yet the test still rolled back?**

In a `@Transactional` test, Spring TestContext rolls back the transaction at the end of the test by default. SQL ran within the transaction, yet data is not permanently committed; this keeps tests isolated.

**Case 4 — Can calling `save()` replace `flush()`?**

Spring Data JPA's `save()` calls persist or merge depending on entity state; it does not carry an immediate synchronization contract like `EntityManager.flush()` or `JpaRepository.flush()`. `saveAndFlush()` actively requests a flush, yet still does not mean commit.

**Case 5 — Are entity edits saved inside a `readOnly = true` transaction?**

`readOnly` is typically an optimization hint signaling read intent; Hibernate/Spring may adjust flush modes or read-only entity tracking. Never use read-only transactions to perform writes. Whether the DB physically forbids writes depends on the transaction manager, driver, and DBMS.

## 17. Common Pitfalls When Observing SQL

### No UPDATE Seen After Setter

First verify whether the entity is managed using `em.contains(entity)`; if detached or if the transaction ended before the setter, dirty checking will not sync automatically. Next check:

- Is an active write transaction actually running?
- Did flush/commit happen, or did the test roll back before observation?
- Does the new value actually differ from the initial state?
- Is the transaction marked read-only, or is the provider in MANUAL/COMMIT flush mode?
- Are SQL and bind parameter loggers configured for the exact Hibernate version?
- Did the `@Transactional` call pass through a Spring proxy, or was it self-invoked within the same bean?

### UPDATE Appears Before `flush()`

A query may have triggered an AUTO flush, another layer may have called `saveAndFlush()`, a repository bulk update may have executed, or a constraint/ID generation strategy forced early SQL. Inspect DB calls between the setter and explicit flush; do not assume the setter itself issued SQL.

### Unexpected Extra SELECTs or UPDATEs

Causes may include lazy loading, count queries, auto flush, cascades, entity listeners, version checks, `merge()`, other entities in the same persistence context, or background work. Correlate logs by transaction against real SQL. Never assume one repository call equals exactly one statement.

### New Value Visible After Flush Yet Unseen by Other Apps

That is normal when your transaction has not committed yet or a read replica lags behind. Check transaction boundaries and isolation before suspecting dirty checking.

### Updates Lost After `clear()`

Calling `clear()` while changes remain unflushed detaches entities and stops tracking pending changes in the context. The common verification pattern is `flush()` before `clear()`, then `find()` again. Still, flush stays inside the transaction and can roll back.

### Seeing OptimisticLockException

A `@Version` entity may have been updated by another transaction, or bulk/native SQL and managed entities did not coordinate on the same version strategy. Do not remove `@Version` to "fix" the error. Decide whether the operation can retry, how to reload state, and the business conflict policy.

## 18. Complete Practice Workflow

A single practice session can follow these steps:

1. Create the table/entity and enable Hibernate SQL logging in a local profile.
2. Create a `CatalogProduct`; call `persist()`, `flush()`, `clear()` for stable input data.
3. Load the product with `find()`, confirming `em.contains(product) == true`.
4. Call `rename()` and log a checkpoint; observe that no UPDATE is sent by the setter alone.
5. Call `flush()`; observe the UPDATE and bind parameters appear.
6. Call `clear()`, then `find()` again to read database state within the same transaction.
7. Re-run the experiment without explicit `flush()`, observing the UPDATE at transaction completion.
8. Try `detach()`, `merge()`, JPQL AUTO flush, and `clear()` before flush.
9. Split into two transactions to test optimistic locking; inspect the actual record and version.
10. Note which behaviors are JPA guarantees, which are Hibernate/dialect choices, and which belong to DBMS transactions.

**Key takeaway:** calling a setter on a *managed entity* only changes the in-memory object state and gives the provider a basis to detect modified data. **Flush is the synchronization point turning pending operations into SQL**, either explicitly by your code or automatically by the provider before queries/commit. **Commit is what completes the transaction**. Therefore, explaining why SQL is emitted at a particular moment requires looking simultaneously at entity state, persistence context, flush mode, intervening queries, and transaction boundaries.
