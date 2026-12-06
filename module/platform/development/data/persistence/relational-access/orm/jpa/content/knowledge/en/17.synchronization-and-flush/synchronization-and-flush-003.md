# When Can a JPA Provider Execute SQL Before Commit?

## 1. The problem: calling persist() is not commit(), yet SQL may already have run

In a Jakarta Persistence (JPA) application, developers frequently call **EntityManager.persist()**, modify a managed entity, or call **EntityManager.remove()** inside a transaction. JPA records these changes in the **persistence context** and synchronizes them with the database at appropriate times.

A common misconception is:

> "The provider only executes INSERT, UPDATE, or DELETE when commit() is called."

In reality, **a JPA provider can send SQL to the database before commit**. For example:

- The application explicitly calls **EntityManager.flush()**.
- The provider needs to ensure a JPQL query sees changes that could affect its result under **FlushModeType.AUTO**.
- The **IDENTITY** key generation strategy may force the provider to INSERT early to obtain the database-generated primary key.
- The provider decides to synchronize early within flush semantics, or an API/framework triggers a synchronization request.
- The application executes native SQL directly within the transaction, even though the transaction has not committed yet.

The key point is that **SQL execution is not synonymous with transaction commit**. An INSERT statement may already have reached the database, passed constraint checks, and acquired locks, yet **has not become a committed change**. If the transaction rolls back, transactional DML changes are undone per DB semantics.

This lesson helps distinguish the timing of **in-memory entity modification**, **flush**, **SQL transmission**, **commit**, and **rollback**, as well as identify cases where the provider has discretion over exact execution timing.

## 2. Five concepts that must be distinguished

### 2.1. Persistence context

The **persistence context** is the set of entities managed by an `EntityManager` according to JPA identity and corresponding state. For a **managed** entity, the provider tracks state to synchronize necessary changes down to the database.

Example:

~~~java
Product product = em.find(Product.class, productId);
product.setPrice(new BigDecimal("125.00"));
~~~

After assigning the new price, the Java object has changed. However, you cannot conclude the database has received an UPDATE. The provider may detect the change during dirty checking and send the UPDATE at an appropriate flush point.

### 2.2. Flush

**Flush** is the operation that synchronizes pending changes in the persistence context with the database. When a flush is required, the provider executes the SQL needed to reflect managed entities/collections into the database state within the current transaction.

~~~java
em.flush();
~~~

Flush can execute INSERT, UPDATE, DELETE, join table updates, version operations, or other SQL depending on mapping/provider. A flush may also emit no SQL if there are no changes needing synchronization.

### 2.3. Commit

**Commit** successfully ends a transaction under the transaction management mechanism in use. The provider must ensure persistence context changes are properly synchronized before the transaction commit completes, though synchronization may already have occurred at earlier points.

~~~java
tx.commit();
~~~

For a transaction containing DML, after a successful commit, the data becomes committed according to the database's capabilities. Commit does not necessarily trigger a new flush with SQL if all changes were already synchronized and no new changes exist.

### 2.4. Rollback

**Rollback** cancels the database effects of an uncommitted transaction according to SQL transactional semantics. An in-memory entity may still retain its assigned ID and values, so a Java object after rollback must not be treated as a reliable representation of saved data.

~~~java
tx.rollback();
~~~

An INSERT that executed before rollback may still consume a sequence/identity value or trigger mechanisms outside the transaction. **Rollback does not mean all side effects are completely reversed.**

### 2.5. SQL execution

**SQL execution** is when the database receives and processes a statement such as INSERT, UPDATE, DELETE, SELECT, or an ID allocation statement. It can occur as follows:

~~~text
Modify Java object
      |
      v
Persistence context records state
      |
      v
SQL executes when needed
      |
      v
Transaction remains active
      |
      +---- commit   -> confirm changes
      |
      +---- rollback -> undo uncommitted DML
~~~

In this document, **"SQL runs before commit"** means a statement has been sent to the DB while the transaction is still active; it does not imply another automatic transaction has committed.

## 3. Lifecycle model: persist, update, and remove

JPA manages these main types of changes:

| Application operation | Meaning in persistence context | When can SQL happen? |
|---|---|---|
| **em.persist(entity)** | Registers a new entity as managed | Possibly immediately if needed to generate ID; on pre-query flush; on explicit flush; on commit |
| **Modify managed entity field** | Modifies tracked state | When dirty checking/flush needs synchronization |
| **em.remove(entity)** | Marks managed entity for deletion | Typically at flush; possible before commit |
| **Modify managed collection** | Records relationship or element collection change | At flush when provider generates DML for join/collection table |
| **em.merge(detached)** | Copies state from detached into managed entity | May need SELECT on merge and UPDATE/INSERT on sync; does not mean commit |
| **em.find()** | Looks up entity by ID, possibly from context/cache/DB | SELECT may run immediately unless matching entity is already in context/cache |
| **Query.getResultList()** | Executes query | SELECT runs; AUTO may flush beforehand to guarantee results |
| **em.flush()** | Requests synchronization | May emit DML before commit |
| **tx.commit()** | Confirms transaction | May trigger remaining flush then commit |

The table describes **typical possibilities and timings**, without promising the provider issues one SQL statement per Java call. An ORM may defer, batch, reorder DML, or omit unnecessary UPDATEs.

### 3.1. persist() is not necessarily an immediate INSERT

~~~java
tx.begin();

Product product = new Product("Keyboard", new BigDecimal("90.00"));
em.persist(product);

// Cannot assert INSERT has executed at the line above.

tx.commit();
~~~

If the ID is allocated from a sequence before INSERT, the provider can obtain the ID first and defer INSERT until flush/commit. If the ID is generated by a DB IDENTITY column, the provider may need an early INSERT to receive the ID. Generator configuration, lifecycle, and provider determine what actually happens.

### 3.2. Dirty checking does not necessarily happen in the setter

~~~java
tx.begin();

Product managed = em.find(Product.class, 10L);
managed.setPrice(new BigDecimal("95.00"));

// In many implementations, no UPDATE happens at the setter.
em.flush();

// UPDATE may have executed here, but the transaction has not committed.
tx.commit();
~~~

The provider tracks managed entity values via appropriate dirty-checking mechanisms. **A setter only mutates the Java object**; it is not an API instructing the DB to run an UPDATE right at that moment.

## 4. Baseline example: Product entity with version and constraints

Let's use a small entity for illustration:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Product() {}

    public Product(String sku, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.price = Objects.requireNonNull(price);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = Objects.requireNonNull(price);
    }

    public long getVersion() {
        return version;
    }
}
~~~

A conceptually compatible PostgreSQL schema:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    price NUMERIC(12, 2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

**Note:** This is an illustrative mapping with IDENTITY. Subsequent Java snippets assume an initialized EntityManagerFactory, EntityManager, DB connection, and proper transaction. DDL, numeric types, ID rules, and INSERT timing can differ across PostgreSQL, MySQL, Oracle, SQL Server, and JPA providers.

## 5. Case 1: explicit EntityManager.flush() call

This is the clearest case of requesting the provider to synchronize before commit:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = new Product(
        "MOUSE-01",
        new BigDecimal("25.00")
    );
    em.persist(product);

    em.flush();

    // Necessary DML for synchronization may already have executed.
    // The transaction is still active: not yet committed.
    System.out.println("id=" + product.getId());

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

**em.flush() is not commit()**. If after flush another statement in the transaction fails and the transaction rolls back, the INSERT/UPDATE/DELETE executed by flush are still undone per DB transaction semantics.

### 5.1. When is explicit flush needed?

Some practical purposes:

- Wanting the database to **check constraints enforced immediately when statements run** before executing the next business step.
- Wanting to detect FK/UNIQUE/NOT NULL errors early in the transaction, even though some constraints can be deferred until commit.
- Wanting JPA changes synchronized before running native SQL that depends on those changes.
- Wanting to surface optimistic-locking conflicts earlier in some mappings, if the check happens alongside DML at flush.
- Wanting controlled batch processing before clearing the persistence context.

Do not call flush repeatedly just to "be sure data is saved". Each flush can force the provider to inspect entity state, add SQL round-trips, break batching, or extend lock hold times. If there is no need for early synchronization, letting the transaction/provider determine the right time is simpler.

### 5.2. Explicit flush does not guarantee SQL generation

~~~java
tx.begin();

Product product = em.find(Product.class, 10L);
em.flush(); // Without changes, no UPDATE may be emitted.

tx.commit();
~~~

Flush is a request for **state synchronization**, not a request to "execute at least one SQL statement". If the persistence context is clean, there may be no DML to send.

### 5.3. Flush does not guarantee constraints are always reported before commit

Many constraints like NOT NULL or UNIQUE are normally checked when the statement runs. However, some DBs support **deferrable constraints**, allowing checks to be postponed until the end of the transaction. In that case, **em.flush() can succeed while commit() still fails**. In addition, triggers, locking mechanisms, and DBMS rules can also cause errors to appear at different times.

Therefore, **flush helps catch a class of errors early**, not guarantee that the rest of the transaction will commit successfully.

## 6. Case 2: FlushModeType.AUTO before a query

JPA has two standard flush modes on EntityManager/Query:

- **FlushModeType.AUTO**: the provider must ensure changes in the persistence context that could affect query results are reflected appropriately so the query yields results consistent with specified semantics. One way is to flush before the query.
- **FlushModeType.COMMIT**: the provider defers synchronization toward commit; the effect of unflushed changes on query results within the same transaction is **not fully specified**.

**AUTO is the default** in standard JPA contexts, though you must understand **AUTO does not promise every query flushes**.

### 6.1. Example: insert then query

Suppose we use an entity with the SEQUENCE strategy so the provider can obtain the ID without needing an immediate INSERT:

~~~java
@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "invoice_id_generator"
    )
    @SequenceGenerator(
        name = "invoice_id_generator",
        sequenceName = "invoice_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "reference_code", nullable = false)
    private String referenceCode;

    protected Invoice() {}

    public Invoice(String referenceCode) {
        this.referenceCode = referenceCode;
    }
}
~~~

Running inside a transaction:

~~~java
tx.begin();

em.setFlushMode(FlushModeType.AUTO);
Invoice invoice = new Invoice("INV-2026-001");
em.persist(invoice);

Long matching = em.createQuery(
    "select count(i) from Invoice i " +
    "where i.referenceCode = :code",
    Long.class
).setParameter("code", "INV-2026-001")
 .getSingleResult();

// With AUTO, the query result must reflect changes
// that could affect the query per the JPA contract.

tx.commit();
~~~

A common execution sequence:

~~~text
BEGIN
SELECT nextval('invoice_id_seq')         -- provider allocates ID from sequence
INSERT INTO invoices (...) VALUES (...)  -- auto flush before query
SELECT count(*) FROM invoices WHERE reference_code = ...
COMMIT
~~~

This sequence is merely an example of SQL you might observe on PostgreSQL. A provider may apply another mechanism to ensure query results under AUTO; **it is not forced to emit INSERT before every SELECT** if it still satisfies JPA semantics.

### 6.2. Why can a query trigger a flush?

Suppose the persistence context holds a new Invoice and JPQL asks for the count of Invoices matching `referenceCode`. If the provider ran SELECT on the database without accounting for the new Invoice, the result could be short by one row. AUTO allows—and when necessary requires—the provider to **ensure the query reflects relevant changes**.

In practice, an ORM can:

1. Inspect the tables or "query spaces" that the query will read.
2. Compare them against pending DML types.
3. Synchronize if the query could be affected.
4. Execute the SELECT and build the result.

This is a common implementation strategy, **not a mandatory identical algorithm across all providers**.

### 6.3. Unrelated queries may not trigger a flush

~~~java
tx.begin();

Invoice invoice = new Invoice("INV-2026-002");
em.persist(invoice);

List<Country> countries = em.createQuery(
    "select c from Country c order by c.code",
    Country.class
).getResultList();

tx.commit();
~~~

If the pending Invoice INSERT does not affect the Country query, a provider may skip flushing before SELECT Country. However, **do not take one run's logs to conclude AUTO only flushes when tables intersect**. A provider may synchronize more broadly than the minimum, and behavior can vary by version.

### 6.4. Queries returning managed entities already in context

When **em.find()** or JPQL retrieves an entity that is already managed, the provider must preserve persistence context identity and state semantics. Some queries do not need a prior UPDATE because they do not depend on the modified value. Queries filtering by the modified field, however, must ensure consistent results.

Example:

~~~java
tx.begin();

Product product = em.find(Product.class, 10L);
product.setPrice(new BigDecimal("100.00"));

List<Product> expensive = em.createQuery(
    "select p from Product p where p.price >= :min",
    Product.class
).setParameter("min", new BigDecimal("90.00"))
 .getResultList();

tx.commit();
~~~

If the query filters on the recently changed price, the provider must consider the impact of managed state on the result set under AUTO. In practice, an UPDATE may appear before SELECT. Do not assume getters or setters on a managed entity are enough for all SQL queries to see the same value without an appropriate flush/query synchronization mechanism.

## 7. Case 3: FlushModeType.COMMIT and limitations to remember

Can be configured on EntityManager:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

Or on an individual Query:

~~~java
TypedQuery<Long> query = em.createQuery(
    "select count(i) from Invoice i",
    Long.class
);
query.setFlushMode(FlushModeType.COMMIT);
Long count = query.getSingleResult();
~~~

With **COMMIT**, the effect of unflushed changes on query results within the transaction is **unspecified** by the specification. Do not write business logic that depends on a query definitely **seeing** or definitely **not seeing** pending INSERT/UPDATEs.

### 7.1. COMMIT does not mean "no SQL until commit"

Several cases can still produce SQL before commit:

- **em.flush()** is called explicitly.
- **GenerationType.IDENTITY** may require an early INSERT to obtain the ID.
- **em.find()** or queries still must run SELECT to read data.
- Native queries invoked by the application can execute directly, even before commit.
- Other provider, mapping, or API mechanisms may require SQL operations before the end of the transaction.

Therefore, **FlushModeType.COMMIT is not a safety lock forbidding all SQL before commit**, nor is it an isolation level or JDBC autocommit mode.

### 7.2. When to use COMMIT?

It may fit when:

- The application performs many changes but queries in the transaction do not depend on unflushed state.
- You want to reduce unnecessary synchronization points before queries, after understanding the query contract.
- A write-heavy workflow has been verified on the exact target provider.

If a query inside the transaction needs to see pending changes under a deterministic rule, using AUTO or an explicit **em.flush()** before the query is easier to reason about. Just use flush to manage synchronization, not to replace transaction commit.

## 8. Case 4: IDENTITY can trigger an early INSERT

**GenerationType.IDENTITY** typically relies on the database generating the key upon INSERT:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

To obtain the database-assigned ID value, the provider may have to **send the INSERT within the transaction before commit**.

~~~java
tx.begin();

Product product = new Product(
    "KEYBOARD-01",
    new BigDecimal("120.00")
);
em.persist(product);

Long id = product.getId();

// Some provider/DB combinations will already have executed INSERT to get id.
// Having an id does not prove the transaction has committed.

tx.rollback();
~~~

If the provider already executed INSERT at persist(), rollback can still undo that data row. The allocated identity value may **not be reused** depending on DBMS mechanics, so ID sequences can have gaps.

### 8.1. Comparing IDENTITY and SEQUENCE

| Aspect | IDENTITY | SEQUENCE |
|---|---|---|
| ID allocation source | Auto-generated column on INSERT | Sequence/database generator |
| Might need INSERT to get ID? | Usually yes | Not necessarily; can fetch next value beforehand |
| ID-allocation SQL before commit | INSERT may run early | SELECT nextval or sequence command may run early |
| Can defer INSERT until flush? | Depends on provider and context | Usually more favorable |
| JDBC INSERT batching | May be restricted by need to retrieve generated keys | Usually more favorable with suitable allocation |
| ID value after rollback | May be allocated and "wasted" | Sequence value may remain incremented despite rollback |

**Exact SQL counts and timing differ across Hibernate, EclipseLink, dialects, and versions.** For example, a provider may defer IDENTITY INSERTs in certain contexts or choose another key-retrieval strategy. The key point to remember is that **IDENTITY can cause write SQL to reach the DB earlier than commit**, not a rigid rule that *every* `persist(IDENTITY)` must always execute INSERT on that exact Java line.

### 8.2. A populated ID says nothing about transaction durability

~~~text
persist()  -> provider gets ID = 501
flush()    -> DML synchronized if needed
rollback() -> row written in transaction is undone

Java object may still hold id = 501.
~~~

If code uses the ID to send an email, emit an event, or notify "saved successfully" **before commit**, external systems may see an ID whose corresponding record does not exist after rollback.

### 8.3. TABLE and UUID generators

With a **TABLE generator**, the provider may execute SELECT/UPDATE on the counter table when allocating IDs, even before inserting the entity. Synchronization and transaction behavior of allocation operations depend on the provider and DB.

With **UUID**, a provider can generate IDs in the JVM without calling the DB to allocate an ID; however, **the entity INSERT can still be flushed before commit** due to queries or synchronization needs. "No SQL needed for ID generation" differs from "never any SQL before commit".

## 9. Case 5: native queries and non-JPQL APIs

A **native SQL query** created by the application executes actual SQL when the query API is invoked:

~~~java
Object count = em.createNativeQuery(
    "select count(*) from products"
).getSingleResult();
~~~

A subtler question is **whether pending JPA changes are flushed before a native query**. This can depend on the JPA API, flush mode, provider, ability to identify affected tables, and configuration.

### 9.1. Do not equate native SQL with JPQL

JPQL queries through entity names and Java attributes; the provider understands the mapping and knows which tables are involved. With complex native SQL, the provider may not fully parse the statement to determine the relationship between the query and pending changes.

Therefore:

- Under **AUTO**, some providers may flush before a native query when using the **EntityManager** API to ensure consistency.
- When using proprietary APIs like **Hibernate Session**, auto-flush behavior for native queries may differ from the EntityManager API and depend on table synchronization configuration.
- A native query performing UPDATE/DELETE is a standalone SQL operation, not a normal managed entity update.

Do not rely on claims like "native queries always flush" or "native queries never flush" across all providers and APIs.

### 9.2. When native SQL needs to see data newly written via JPA

If business logic requires a native SQL statement to read JPA INSERT/UPDATEs just performed in the same transaction, synchronize explicitly:

~~~java
tx.begin();

Product product = new Product(
    "MOUSE-02",
    new BigDecimal("30.00")
);
em.persist(product);

em.flush();

Object count = em.createNativeQuery(
    "select count(*) from products where sku = :sku"
).setParameter("sku", "MOUSE-02")
 .getSingleResult();

tx.commit();
~~~

This is the pattern of **flushing before relying on a native query**. Note that the native query runs inside the same transaction and connection managed by the provider per configuration. If native SQL runs through a **different DataSource or connection**, it may belong to a separate transaction and not see uncommitted data due to isolation, even if `EntityManager` flushed earlier.

### 9.3. Bulk JPQL UPDATE/DELETE has its own behavior

~~~java
int changed = em.createQuery(
    "update Product p set p.price = :newPrice " +
    "where p.sku = :sku"
).setParameter("newPrice", new BigDecimal("40.00"))
 .setParameter("sku", "MOUSE-02")
 .executeUpdate();
~~~

Bulk DML executes via query and affects the database directly within the transaction. It **does not automatically update the state of managed entities already in the persistence context**. If `Product` was found earlier via `find()`, the in-memory object may still hold the old price. When using bulk updates:

1. Determine which pending changes need to be flushed before bulk DML.
2. Execute the bulk DML inside the transaction.
3. Refresh or clear affected managed entities as needed.
4. Do not assume all callbacks, version checks, and dirty checking of individual entities apply as they do during normal managed entity updates.

For instance:

~~~java
tx.begin();

Product product = em.find(Product.class, 10L);
BigDecimal before = product.getPrice();

em.createQuery(
    "update Product p set p.price = :price " +
    "where p.id = :id"
).setParameter("price", new BigDecimal("50.00"))
 .setParameter("id", 10L)
 .executeUpdate();

// product in the persistence context may still hold the old price.
em.refresh(product); // Reload from DB in the appropriate transaction.

tx.commit();
~~~

When there are unflushed JPA changes on the same entity, be especially careful with flush/bulk DML ordering to avoid overwriting each other. A common approach is to flush, run the bulk update, and then clear/refresh in a controlled manner.

## 10. Case 6: commit triggers flush if changes remain

When a transaction is about to commit, changes must be synchronized so persisted data is written and committed as expected:

~~~java
tx.begin();

Product product = em.find(Product.class, 10L);
product.setPrice(new BigDecimal("77.00"));

tx.commit();
~~~

If the UPDATE has not run beforehand, the commit process must handle the pending changes appropriately. The provider can issue the UPDATE during the flush phase before JDBC/JTA commits the DB transaction.

A commonly observed sequence:

~~~text
BEGIN
SELECT ... FROM products WHERE id = 10
(setPrice in JVM)
UPDATE products SET price = 77.00, version = ... WHERE id = 10 AND version = ...
COMMIT
~~~

This is only an SQL example, not a guarantee that the UPDATE contains those exact columns or ordering. Optimistic locking, dynamic updates, and batching depend on the provider.

### 10.1. Flush before commit, commit after flush

Conceptually:

~~~text
Application
  tx.begin()
  em.persist()
  em.flush()     --- SQL INSERT may execute
  further changes
  tx.commit()    --- may flush new changes then DB COMMIT
~~~

A single transaction can have **multiple flush points**. SQL runs at the first flush, while the transaction continues and incurs new DML at a later flush/commit. Therefore, commit does not mean "all SQL is being sent for the first time".

### 10.2. Transactions with no changes

If data is only read and then committed, the provider does not need to generate unnecessary UPDATE/INSERT statements. If an entity is modified and then reverted to its old value before flush, the provider may also detect no remaining dirty changes and emit no UPDATE. Actual SQL depends on dirty checking and mapping.

## 11. Impact of early SQL: DB constraints and locks

An INSERT/UPDATE/DELETE sent before commit already interacts with the database:

- Checks **NOT NULL, UNIQUE, CHECK, FOREIGN KEY** at the appropriate execution time.
- Acquires row locks or index/key locks.
- Updates uncommitted data inside the transaction.
- Writes redo/undo/WAL or equivalent logs.
- Fires configured triggers or DB mechanisms.
- Generates/consumes sequence, identity, or generator values.

### 11.1. Detecting UNIQUE conflict at flush

Suppose `products.sku` is UNIQUE and a product with sku `"MOUSE-01"` already exists:

~~~java
tx.begin();

em.persist(new Product(
    "MOUSE-01",
    new BigDecimal("20.00")
));

em.flush(); // May throw an exception due to UNIQUE.

tx.commit();
~~~

If the constraint is checked immediately at the statement, the provider receives an `SQLException` or constraint error and translates it into a JPA/provider-level exception. When the transaction is marked rollback-only or the error renders it unsafe, you must roll back and handle it; do not blindly try to commit after an error.

Do not catch a flush exception and assume the persistence context is clean again. When a severe `PersistenceException` occurs during flush, the safe approach is usually to roll back, end the EntityManager/transaction per the applicable mechanism, and retry in a new context if business rules allow.

### 11.2. FKs can be checked before commit

If an OrderLine references an Order that does not exist yet, an OrderLine INSERT can violate a foreign key as soon as the SQL runs. Within the same transaction, the provider may need to order the Order INSERT before the OrderLine INSERT or use an appropriate key/constraint mechanism.

If the FK is deferrable and currently deferred per DB settings, the violation may only appear at commit. **Exception timing reflects both flush timing and constraint timing**, not just one side.

### 11.3. Locks can persist after flush

An UPDATE executed at flush can hold locks until the end of the transaction:

~~~text
T1: BEGIN
T1: UPDATE products SET price = ... WHERE id = 10   <-- flush
T1: performs more calculations / API calls / other work
T2: UPDATE products SET price = ... WHERE id = 10   <-- may block/wait
T1: COMMIT
T2: proceeds according to DB isolation/locking
~~~

If you flush early and the transaction continues doing long-running work, locks are held longer, increasing contention and deadlock risk. Do not "flush just to be sure" at every step when the goal is simply saving data at the end of the transaction.

### 11.4. Is uncommitted data visible from other transactions?

After flush, **the current transaction** can generally read back its own changes via the appropriate connection/transaction. Whether **another transaction** sees that data depends on the isolation level and DBMS.

For example, under the common **READ COMMITTED** isolation level, another transaction cannot read uncommitted data just because the first transaction flushed. Under READ UNCOMMITTED on a DBMS that genuinely permits dirty reads, semantics can differ.

Flush is **not** a mechanism for publishing data for everyone to read. For writes to become committed and observable under isolation rules, commit must succeed.

## 12. Rollback after flush: what remains, what is lost?

~~~java
tx.begin();

Product p = new Product("ROLLBACK-01", new BigDecimal("15.00"));
em.persist(p);
em.flush();

Long allocatedId = p.getId();
tx.rollback();
~~~

After rollback:

- The INSERT executed by flush **is no longer a committed row**, per DB transaction semantics.
- **`allocatedId`** may still remain in object `p` in the JVM.
- Sequence/identity generators may have incremented and **do not roll back**; ID sequences can have gaps.
- The persistence context and object state after rollback must be handled per the JPA lifecycle; do not assume `p` is still a managed entity saved in the DB.
- Side effects outside the DB transaction—such as HTTP calls, emails, or messages sent without an outbox—**do not roll back automatically**.

### 12.1. Do not emit external events before commit just because flush succeeded

A design bug:

~~~java
tx.begin();

Product p = new Product("EVENT-01", new BigDecimal("60.00"));
em.persist(p);
em.flush();

externalPublisher.publish("PRODUCT_CREATED", p.getId());

tx.rollback(); // Record was not committed, event was already sent.
~~~

If the message broker or external service does not participate in the same guaranteed distributed transaction, the event can escape before the data truly exists. A common solution is a **transactional outbox**: write the event into an outbox table in the same DB transaction, then publish after commit via a separate process. Some frameworks offer `afterCommit` callbacks; even with callbacks, you must account for post-commit publishing failures and retry mechanisms.

**Flush is not enough to trigger business actions that must happen "after data is durably saved".**

## 13. @Version and optimistic locking: can be checked at flush

Entities with **@Version** support optimistic locking. When a managed entity is modified, the provider can issue SQL like:

~~~sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If the version in the DB no longer matches, the UPDATE affects 0 rows and the provider detects an optimistic locking conflict. This check can occur **at flush**, or later in the transaction lifecycle depending on mapping/provider.

~~~java
tx.begin();

Product product = em.find(Product.class, 10L);
product.setPrice(new BigDecimal("99.00"));

em.flush(); // Can detect optimistic locking conflict.

tx.commit();
~~~

Points to remember:

- **@Version** does not make every setter immediately execute an UPDATE.
- If the provider defers UPDATE, the conflict may not appear at the setter.
- If flush emits UPDATE early, the conflict can surface before commit.
- A successful flush does not rule out transaction errors in later steps.
- Bulk JPQL UPDATE/DELETE does not automatically apply full optimistic locking like updating individual managed entities; explicit version handling must be designed if needed.

### 13.1. LockModeType.OPTIMISTIC_FORCE_INCREMENT

Certain JPA locking APIs can request a version increment or version check. The provider may execute SQL at times permitted by the specification and implementation, potentially involving flush or commit.

Do not use a lock mode as a trick to "force all SQL to run immediately". If you need state synchronization, **em.flush()** is the intended API; if you need concurrency consistency, use appropriate lock modes and transaction isolation.

## 14. Cascades and collections can emit multiple DML statements

An entity with a relationship:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

When persisting an Order or removing an OrderLine, the provider may need additional INSERT/DELETE or UPDATE statements on related tables. A single **flush** can produce **many statements**, not just one:

~~~text
INSERT orders ...
INSERT order_lines ...
INSERT order_lines ...
DELETE order_line_discounts ...
DELETE order_lines ...
...
~~~

The statement count depends on cascades, owning side, `orphanRemoval`, collection mapping, ID generators, batching, and managed state. You cannot predict the number of INSERT/DELETEs solely from the number of `em.persist()` calls.

### 14.1. Java call order is not SQL order

~~~java
em.persist(parent);
em.persist(childA);
em.persist(childB);
~~~

The provider may group by entity type, foreign key dependencies, insert/update ordering, and batching capability. If a child FK points to a new parent, the provider must schedule work so the DB satisfies constraints or use an appropriate mechanism. Actual DML order can differ from Java call order.

This matters when relying on **triggers**, **unique constraints**, or performing DELETE followed by INSERT with the same natural key in one transaction. Some providers may execute INSERT before DELETE on flush, causing a UNIQUE conflict even though Java code called remove before persist.

In such cases, design the business logic and DML path clearly (e.g., flushing the delete before adding the duplicate value where appropriate), or update the existing entity instead of deleting and recreating it. Do not make adding frequent flushes the default across the entire application.

### 14.2. JDBC batching and frequent flushes

A provider can group similar DML statements into batches to reduce round-trips. When flushing frequently:

- Batches may execute early before reaching full batch size.
- The ORM must run dirty checking more often.
- DB lock duration may increase if the transaction remains open.
- Some key generation strategies like IDENTITY may limit the provider's INSERT batching.

With thousands of entities, you can deliberately flush/clear in chunks, provided you understand `EntityManager` state and memory limits. Batch processing is different from "flushing right after every persist so data is safe".

## 15. When is flush constrained by a transaction?

### 15.1. RESOURCE_LOCAL

With a RESOURCE_LOCAL EntityManager in Java SE:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    Product product = new Product(
        "RESOURCE-01", new BigDecimal("33.00")
    );
    em.persist(product);
    em.flush();
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

**em.flush()** requires a valid transaction when synchronizing changes. Calling flush in a context without an appropriately joined transaction can cause JPA to throw **TransactionRequiredException**. The provider must not treat an out-of-transaction flush as an unexpected application COMMIT.

### 15.2. JTA and framework-managed transactions

In Jakarta EE or Spring using JTA/container-managed transactions, applications usually do not call `EntityTransaction.commit()` themselves. Transaction boundaries can be declared via annotations or controlled by the container/framework:

~~~java
@Transactional
public void adjustPrice(Long id, BigDecimal price) {
    Product product = em.find(Product.class, id);
    product.setPrice(price);
    em.flush();
    // The transaction manager will commit or roll back at the end of the scope.
}
~~~

This snippet assumes **@Transactional** is imported from the active mechanism (e.g., `jakarta.transaction.Transactional` or Spring). **Flushing inside the method does not replace the commit performed by the transaction manager**.

If using an **unsynchronized** persistence context with JTA, it may not have joined the current transaction until the application requests joining appropriately. Understand **SynchronizationType.UNSYNCHRONIZED** and **EntityManager.joinTransaction()** in the appropriate environment; do not assume that merely having a running JTA transaction means every EntityManager is ready to flush into it.

### 15.3. Read-only transactions are not a universal JPA SQL rule

Some frameworks support **readOnly=true** and may adjust flush modes or write permissions to optimize. This is not a standard third `FlushModeType` in JPA. Effects depend on the transaction manager/provider and configuration.

Do not rely on `readOnly=true` as a safety mechanism preventing all DB changes. If business logic forbids writes, enforce proper authorization, transaction policies, and database protections.

## 16. Do entity callbacks run before commit?

JPA provides lifecycle callbacks such as **@PrePersist**, **@PostPersist**, **@PreUpdate**, **@PostUpdate**, **@PreRemove**, and **@PostRemove**. Some callbacks can be triggered while the provider executes persistence/flush operations before commit.

Example:

~~~java
@Entity
public class AuditExample {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @PreUpdate
    public void beforeUpdate() {
        // Called before the corresponding update operation,
        // but does not mean the transaction has committed.
    }

    @PostUpdate
    public void afterUpdate() {
        // May be called during flush, before commit.
    }
}
~~~

A few details:

- Exact callback timing depends on the operation type and JPA/provider lifecycle rules.
- **@PostPersist** can occur after the INSERT executed by the provider, still inside an uncommitted transaction.
- **@PreUpdate/@PostUpdate** depend on an actual UPDATE being recorded per lifecycle semantics; modifying and then reverting to the old value may not generate an UPDATE.
- Do not send emails, emit events, or call external services assuming a "Post" callback guarantees the database has committed.

If business logic needs actions after commit, use an appropriate transaction-aware mechanism or outbox—do not equate **@PostPersist** with **afterCommit**.

## 17. Flush is not refresh, clear, detach, or commit

These APIs are easily confused:

| API | Meaning | Does it auto-commit? |
|---|---|---|
| **em.flush()** | Synchronizes pending changes to the DB transaction | No |
| **em.refresh(entity)** | Re-reads entity state from DB per JPA semantics | No |
| **em.clear()** | Detaches all managed entities from persistence context | No |
| **em.detach(entity)** | Removes one entity from persistence context | No |
| **em.persist(entity)** | Moves a new entity into managed state | No |
| **em.merge(entity)** | Copies state into a managed entity | No |
| **tx.commit()** | Confirms a RESOURCE_LOCAL transaction | Yes, this commits the transaction |
| **tx.rollback()** | Cancels a RESOURCE_LOCAL transaction | No; it rolls back |

### 17.1. Be careful with clear() before flushing

~~~java
tx.begin();

Product p = em.find(Product.class, 10L);
p.setPrice(new BigDecimal("88.00"));

em.clear();

tx.commit();
~~~

If the UPDATE only existed in the persistence context and had not been synchronized, **clear()** detaches the entity; the unflushed change may not be written to the DB. Do not use `clear()` as a "memory-saving trick" without understanding which changes are pending.

In intentional batch processing:

~~~java
for (int i = 0; i < products.size(); i++) {
    em.persist(products.get(i));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
~~~

This is a conceptual skeleton inside **an active transaction**. On clear, previously persisted objects become detached; if you still need references/relationships to them, handle them again. With IDENTITY, `persist` may already have caused early INSERTs and batching may be limited. Do not copy this snippet verbatim for every entity model with complex cascading relationships.

### 17.2. Refresh after flush

If you need to read values generated by the database via triggers or generated columns, an application sometimes needs to flush and then refresh:

~~~java
tx.begin();

Product p = new Product("REFRESH-01", new BigDecimal("10.00"));
em.persist(p);
em.flush();
em.refresh(p);

tx.commit();
~~~

However, **not every database/provider requires refresh** to read database-generated columns; mapping and generated-value retrieval mechanisms can vary. Refresh also does not mean commit. If a trigger only finishes its work at commit or an asynchronous external service updates data, refreshing before commit does not guarantee seeing that effect.

## 18. Logging to know when SQL actually runs

Do not guess SQL timing solely from Java lines. Record **provider-emitted SQL** and **transaction boundaries**.

Example Hibernate-specific properties in dev/test environments:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
~~~

In Spring Boot, logging is typically configured for the corresponding Hibernate version's SQL categories; bind parameter category names can change between major versions. With EclipseLink, use EclipseLink's own SQL logging and session/database platform configuration.

Do not enable sensitive logging in production just to observe flush: SQL/bind logging can expose data or consume resources.

### 18.1. An illustrative timeline

~~~text
[10:00:00.100] tx.begin()
[10:00:00.110] em.persist(Invoice)
[10:00:00.112] SQL: select nextval('invoice_id_seq')
[10:00:00.150] JPQL count(Invoice) requested
[10:00:00.151] SQL: insert into invoices ...
[10:00:00.154] SQL: select count(*) from invoices ...
[10:00:00.180] em.flush()
[10:00:00.200] tx.commit()
~~~

In this example:

- **SELECT nextval** is ID-allocation SQL; not yet the Invoice INSERT.
- **INSERT** ran before commit due to pre-query synchronization needs.
- **em.flush()** afterward may emit no DML if there are no new pending changes.
- **tx.commit()** completes the transaction; in raw SQL logs, COMMIT messages may not appear through the same mechanism as ORM statement logs, so combine with appropriate transaction logging/JDBC observability.

### 18.2. Placing marker logs in test code

~~~java
System.out.println("A: before persist");
em.persist(invoice);

System.out.println("B: after persist, before query");
em.createQuery("select count(i) from Invoice i", Long.class)
  .getSingleResult();

System.out.println("C: after query, before flush");
em.flush();

System.out.println("D: after flush, before commit");
tx.commit();

System.out.println("E: after commit");
~~~

Combining Java marker logs with SQL logs and transaction tracing reveals whether SQL was issued at persist, query, flush, or commit. The result is an **observation of one specific provider/dialect/config combination**, not a promise of behavior across all environments.

## 19. Controlled experiment: SQL ran but has not committed

An experiment can use **two independent transactions** on a PostgreSQL database under READ COMMITTED isolation.

**Transaction T1:**

~~~java
EntityManager em1 = emf.createEntityManager();
EntityTransaction tx1 = em1.getTransaction();

tx1.begin();
Product product = new Product(
    "VISIBLE-AFTER-COMMIT",
    new BigDecimal("10.00")
);
em1.persist(product);
em1.flush();

// Have not called tx1.commit() or tx1.rollback() yet.
~~~

**Transaction T2 on a different EntityManager**, with an independent transaction:

~~~java
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

tx2.begin();
Long visible = em2.createQuery(
    "select count(p) from Product p where p.sku = :sku",
    Long.class
).setParameter("sku", "VISIBLE-AFTER-COMMIT")
 .getSingleResult();

// Under PostgreSQL READ COMMITTED, T2 cannot see T1's
// uncommitted INSERT; count is typically 0 if data did not exist before.
tx2.commit();
~~~

After T2 finishes, **T1 commits**:

~~~java
tx1.commit();
~~~

A new T2 started after commit can see the newly created row under READ COMMITTED. If instead of committing, T1 rolls back, the data T1 flushed never becomes a committed row.

**Experiment conditions:**

- The two EntityManagers must use truly independent transactions, not accidentally share the same transaction via framework propagation.
- DBMS/isolation level must be known; do not generalize PostgreSQL behavior to every DB.
- With UNIQUE conflicts or locks, some queries in T2 may wait or block; tests should avoid hangs and use timeouts.
- Clean up transactions and close EntityManagers in `finally` after running tests; do not leave T1 open for long in shared environments.
- On other DBs, verify specific uncommitted-read handling, MVCC, and isolation semantics.

This experiment clarifies the difference between **an SQL INSERT executed inside T1** and **committed data that T2 is allowed to see**.

## 20. Common misconceptions

### 20.1. "em.persist() definitely has not sent SQL"

False. With IDENTITY, the provider may need an early INSERT to retrieve the generated key. With other mappings/generators, ID-allocation SQL or DML can also occur before commit.

### 20.2. "em.persist() definitely already wrote to the DB"

Also false. If INSERT is deferred, persist only registers a new managed entity and SQL may wait until flush/commit.

### 20.3. "em.flush() is equivalent to commit()"

False. Flush synchronizes pending state; commit confirms the transaction. After flush, rollback is still possible and uncommitted DML is undone.

### 20.4. "Once flushed, other transactions can read the data"

Not true in general. Visibility depends on isolation and transactions. Under standard READ COMMITTED, other transactions do not see uncommitted changes.

### 20.5. "FlushModeType.AUTO flushes before every SELECT"

Not necessarily. The provider must guarantee query semantics; it may skip flushing when pending changes do not affect the query or use another synchronization mechanism.

### 20.6. "FlushModeType.COMMIT forbids SQL before commit"

False. COMMIT affects query-time flush policy; it does not forbid SELECTs, native SQL, INSERTs to get IDENTITY keys, or explicit flush.

### 20.7. "Having an ID means the insert committed"

False. IDs can be generated from a sequence/JVM before INSERT or obtained from an uncommitted INSERT. Rollback can leave no row in the DB even though the object still holds the ID.

### 20.8. "If flush() returns successfully, commit is guaranteed to succeed"

False. Deferred constraints, connection failures, optimistic conflicts on other operations, or new changes after flush can still cause commit to fail.

### 20.9. "SELECT inside a transaction only reads the committed database"

Not that simple. Within the same transaction, read-your-writes can apply to flushed SQL data; JPA AUTO also requires reflecting pending changes affecting the query. For other transactions, visibility is governed by isolation.

### 20.10. "A managed entity setter immediately runs an UPDATE"

Normally, a setter only modifies the Java object. The provider decides when dirty checking and SQL synchronization occur. With bytecode enhancement, the provider can record dirty state early, but that does not mean sending an immediate UPDATE.

### 20.11. "SQL from flush always runs in the exact order of em.persist()/em.remove()"

Not guaranteed. The ORM may order DML by FKs, batches, mappings, and provider rules. When you must control a sequence dependent on constraints, design explicit transaction and synchronization points.

### 20.12. "Native SQL update updates all managed entities automatically"

False. Bulk/native DML can bypass the persistence context; use flush/refresh/clear appropriately when mixing with managed entities.

### 20.13. "@PostPersist is a post-commit callback"

False. The callback can be invoked when INSERT executes during flush, still before commit. Use afterCommit or an outbox if side effects require confirmed data.

### 20.14. "Rollback returns sequence/identity values"

Not a universal rule. Many DBs intentionally do not roll back sequence increments. Gaps in IDs do not prove the application lost records.

## 21. Guide to choosing flush timing in services

| Situation | Approach |
|---|---|
| Just creating/updating a few entities then ending transaction | Let provider/commit synchronize when appropriate |
| Need DB to check constraint errors right before an important step | Consider explicit flush, still prepare for errors at commit |
| JPQL query needs to reflect pending state | AUTO or flush before query when certainty is needed |
| Native SQL needs to read data just modified by JPA | Explicit flush in the same transaction before native query |
| Using IDENTITY and seeing INSERT before commit | This can be normal behavior, not auto-commit |
| Mixing bulk updates with managed entities | Control flush before DML and refresh/clear after DML |
| Processing thousands of entities | Consider batched flush/clear and benchmark |
| Calling external APIs after saving | Do not emit events just because flush succeeded; use afterCommit/outbox appropriately |
| Wanting to shorten lock hold time | Avoid flushing too early unnecessarily |
| Wanting to log/measure exact SQL timing | Observe SQL + transaction logs on the actual provider |

A useful design rule: **only flush explicitly when there is a specific reason your program needs the database synchronized at that moment**. If the reason is "wanting data to persist permanently", the right API is still committing the transaction.

## 22. Self-practice exercises

### Exercise 1: persist then rollback

~~~java
tx.begin();
Product p = new Product("A-01", new BigDecimal("12.00"));
em.persist(p);
em.flush();
tx.rollback();
~~~

**Question:** Is the `products` table guaranteed to contain row A-01 after rollback? What if `p.getId()` is non-null?

**Answer:** No. The INSERT, even if executed, belonged to the rolled-back transaction. `p` may hold an allocated ID, but an ID does not prove the row committed. The sequence/identity may still have consumed a value.

### Exercise 2: AUTO and a relevant query

In a transaction, the application persists a new Invoice, then runs:

~~~java
em.setFlushMode(FlushModeType.AUTO);
Long count = em.createQuery(
    "select count(i) from Invoice i " +
    "where i.referenceCode = :code",
    Long.class
).setParameter("code", "INV-001")
 .getSingleResult();
~~~

**Question:** Why might the provider INSERT the Invoice before the SELECT?

**Answer:** So the query reflects pending changes that can affect results under AUTO. However, the specification does not force every provider to emit the exact same INSERT before every query; it only requires preserving appropriate query semantics.

### Exercise 3: Does COMMIT forbid SQL?

A service sets `em.setFlushMode(COMMIT)`, then persists an entity using IDENTITY and calls `find()` on another entity.

**Question:** Can INSERT or SELECT be observed before commit?

**Answer:** Yes. COMMIT does not forbid DB access before commit. IDENTITY may need INSERT to obtain the ID, and `find()` may run SELECT. The effect of pending changes on queries before flush is not fully specified.

### Exercise 4: Unique error at flush

A transaction persists a Product with an existing SKU and calls `flush()`. The DB reports a UNIQUE violation.

**Question:** Should you catch the exception and continue to commit?

**Answer:** Usually not. The transaction may be marked rollback-only and the persistence context may no longer be in a valid state to continue. Typically roll back, close the scope, and return a business error or retry in a new transaction.

### Exercise 5: Bulk update and managed entity

~~~java
Product p = em.find(Product.class, 10L);
em.createQuery(
    "update Product x set x.price = 100 where x.id = 10"
).executeUpdate();
System.out.println(p.getPrice());
~~~

**Question:** Is `p.getPrice()` guaranteed to equal 100?

**Answer:** No. Bulk DML does not automatically synchronize managed objects already in the persistence context. Refresh/clear and handle pending changes appropriately before/after bulk DML.

### Exercise 6: Two EntityManagers

T1 persists and flushes a new Product without committing. T2 is an independent transaction on PostgreSQL READ COMMITTED querying by SKU.

**Question:** Must T2 see the new Product?

**Answer:** No. READ COMMITTED does not allow T2 to see T1's uncommitted data. If T1 commits and T2 runs a new statement afterward, T2 can read the committed row per isolation rules.

### Exercise 7: @PostPersist and sending email

An entity listener sends an email in `@PostPersist`. The transaction later rolls back due to an error on another entity.

**Question:** Is the email automatically recalled?

**Answer:** No. Callbacks can run before commit and external side effects do not roll back automatically. Move side effects to an appropriate afterCommit/outbox mechanism.

### Exercise 8: Counting SQL in a batch

An application persists 500 entities and calls `flush()` once. With IDENTITY, the provider needs the generated key after INSERT; with SEQUENCE and suitable allocation, it can allocate IDs beforehand and batch INSERTs.

**Question:** Are both approaches guaranteed to emit the same number of round-trips or the same INSERT timing?

**Answer:** No. ID generation and batching capability depend on provider, dialect, JDBC driver, and configuration. Log SQL and measure load in a real environment.

### Exercise 9: DELETE then INSERT with the same code

Inside a transaction, the application removes a product with SKU `"OLD"` and then persists a new product also using `"OLD"`. The provider flushes and the DB reports a UNIQUE violation.

**Question:** Why did the DB report a duplicate even though Java code called remove first?

**Answer:** The provider may order INSERT before DELETE during synchronization. When you must prevent UNIQUE collisions, design the DML/flush sequence or update the model according to business semantics. Do not assume SQL follows the exact order of Java calls.

### Exercise 10: Deferred constraint

A database supports a deferrable foreign key set to check at commit. The application inserts data violating the FK and calls `flush()`, which succeeds.

**Question:** Can we conclude the data is valid?

**Answer:** Not yet. The constraint may be checked at commit. A successful flush only proves checks executed up to that point did not fail; commit can still throw an error.

## 23. Cheat sheet

| Event | Can SQL run before commit? | Key point |
|---|---|---|
| persist() | Yes, depending on mapping/generator | Especially IDENTITY |
| Modifying managed entity | Yes, at synchronization points | Setters do not automatically mean immediate UPDATE |
| remove() | Yes, when synchronizing DELETE | Requires proper FK/constraints |
| em.flush() | Yes, if there are changes to write | Does not commit |
| JPQL under AUTO | May flush before query | Ensures relevant result semantics |
| JPQL under COMMIT | Query still runs; pending-state visibility is unspecified | Not an SQL ban |
| Native SQL query | Query SQL runs on execution | Auto-flush beforehand depends on API/provider |
| Bulk JPQL UPDATE/DELETE | Yes | Bypasses normal managed-entity synchronization |
| SEQUENCE generator | May run ID-allocation SQL | Does not prove INSERT or commit |
| IDENTITY generator | May INSERT early to obtain ID | Does not prove commit |
| em.refresh() | May SELECT from DB | Does not commit |
| @PostPersist/@PostUpdate | Callbacks may happen before commit | Not afterCommit |
| Transaction commit | May flush remaining pending changes then commit | Guarantees transaction confirmation boundary |
| Transaction rollback after flush | Transactional DML is undone | IDs/external side effects may not revert |

## 24. Conclusion

**A JPA provider can execute SQL before commit whenever it needs to synchronize the persistence context, execute queries, or satisfy mapping and key-generation requirements.** The most common points are **`em.flush()`**, **queries under `FlushModeType.AUTO`**, **early INSERTs for `IDENTITY`**, **native/bulk SQL**, and **the flush performed when the transaction prepares to commit**.

Keep these distinct:

- **persist/modify object:** operations on Java state and the persistence context;
- **flush:** synchronizing state to the database via SQL when needed;
- **SQL execution:** the database has processed statements inside the transaction;
- **commit:** confirming the transaction so changes become committed data;
- **rollback:** undoing uncommitted DML, without guaranteeing recovery of allocated IDs or external side effects.

To know when SQL actually runs, inspect **SQL logs and transaction logs on your exact provider, dialect, and DBMS**. To know whether data is durably confirmed, rely on the **commit outcome**, not on having called flush, having an ID, or seeing an INSERT appear in the logs.
