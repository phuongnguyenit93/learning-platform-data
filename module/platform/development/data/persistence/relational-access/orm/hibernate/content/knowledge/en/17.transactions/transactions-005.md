# Distinguishing Database Isolation Levels from ORM State Management Mechanisms

## 1. Two Mechanisms Affecting the Same Data While Solving Different Problems

When a Java application uses **Jakarta Persistence (JPA)** with **Hibernate ORM**, reading and writing entities is governed simultaneously by at least two layers:

- **The relational database** executes transactions, isolation, locks, and constraint checks, and decides to what extent a transaction sees committed or uncommitted changes from other transactions.
- **The ORM and persistence context** track Java entity instances, maintain the identity map/first-level cache, detect changes (dirty checking), manage pending operations, and synchronize SQL (flush).

These two layers cooperate, yet they are **not the same mechanism**. In particular:

> **Transaction isolation is not a Hibernate "cache mode"; and the persistence context does not automatically turn a `READ COMMITTED` transaction into `REPEATABLE READ` or `SERIALIZABLE`.**

A common scenario:

1. Transaction A reads a product priced at 100 and keeps the `Product` entity in its persistence context.
2. Transaction B updates the product price to 120 and commits.
3. Transaction A reads the product again via `EntityManager.find()`.
4. The result at step 3 may still be price 100, **even when the DB uses `READ COMMITTED`**, because Hibernate returns the already-managed instance from the first-level cache without issuing a new SQL SELECT.

Conversely, if A clears the entity from its context and runs SELECT again, the result still depends on **the isolation level, transaction snapshot, locks, SELECT timing, and specific database**. Calling `em.clear()` does not mean the DB must show the new price inside a transaction with a fixed snapshot.

This lesson answers key questions:

- Which phenomena does DB isolation control: dirty reads, non-repeatable reads, phantoms, write skew?
- How does the persistence context hold managed entities, and why can queries return stale objects?
- Which layers are affected by `flush()`, `clear()`, `refresh()`, `detach()`, and `commit()`?
- How does `@Version`/optimistic locking differ from transaction isolation?
- When do you need higher isolation, explicit locks, constraints, or simply a fresh context?
- How do you test competing transactions without mistaking ORM caching for DB snapshots?

**Version context:** examples use Jakarta Persistence (`jakarta.persistence.*`), modern Hibernate ORM, and—where `@Transactional` is mentioned—Spring. Actual isolation properties depend on the **DBMS, version, configuration, and JDBC driver**; never assume all databases implement the four ISO/ANSI levels identically.

## 2. The Three-Layer Model to View Side by Side

A request can be pictured as follows:

~~~text
Application / Business Service
              |
              v
    EntityManager / Hibernate Session
    +----------------------------------+
    | Persistence Context              |
    | - Managed entity identity map    |
    | - Snapshots / dirty checking     |
    | - Pending inserts, updates       |
    | - Lazy association state         |
    +----------------------------------+
              |
              | SQL SELECT/INSERT/UPDATE/DELETE
              | when querying or flushing
              v
        JDBC Connection
    +----------------------------------+
    | Database Transaction             |
    | - Isolation level                |
    | - MVCC snapshot / row locks      |
    | - Commit / rollback              |
    | - Unique, FK, CHECK constraints  |
    +----------------------------------+
              |
              v
      Relational tables / rows
~~~

### 2.1. What Is a Persistence Context?

A persistence context manages a set of entity instances. For a given entity identity, one context maintains one corresponding managed instance. From this, the ORM supports:

- Identity consistency: calling `find(Product.class, 7L)` multiple times within the same context typically returns **the same Java object**.
- Dirty checking: if a managed entity changes, Hibernate detects it and emits SQL on flush.
- Tracking create, update, and delete operations for managed entities.
- Resolving lazy associations within the appropriate session/context scope.

This is commonly called Hibernate's **first-level cache**, yet it also provides state management—not merely a SELECT cache.

### 2.2. What Is a Database Transaction?

A database transaction is a commit/rollback unit with specific ACID and isolation rules. It governs:

- When changes made by other transactions are permitted to appear in queries.
- Locks and access conflicts between transactions.
- Snapshot or row-version behavior per the DB's MVCC mechanism.
- Detection of serialization failures, deadlocks, or uniqueness violations on writes.

The ORM sends SQL down a JDBC connection. **If no new SQL is sent**, database isolation has no opportunity to decide that read's result: the entity may be returned straight from the context.

### 2.3. Do Transactions and Persistence Contexts Always Start and End Together?

No.

In many Spring/Jakarta EE applications, the persistence context is transaction-scoped. However, an application-managed `EntityManager` can be kept open across multiple transactions, and Jakarta Persistence defines an **extended persistence context** in supporting environments.

Therefore:

- A context can outlive a single transaction.
- A transaction can end while a Java reference remains; that reference may become detached once the transaction's context closes.
- In a long-lived context, managed entities can hold stale data across multiple transactions.
- Do not share a single `EntityManager` across threads/requests; `EntityManager`/`Session` is not thread-safe.

To predict outcomes, always ask both **which entities the context currently holds** and **which isolation level the DB transaction uses**, never just one of the two.

## 3. Running Example: Accounts and Transfers

To illustrate concurrency issues, use `Account` with balance and version:

~~~java
package example.banking;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "owner_name", nullable = false, length = 120)
    private String ownerName;

    @Column(name = "balance", nullable = false, precision = 18, scale = 2)
    private BigDecimal balance;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    protected Account() {}

    public Account(String ownerName, BigDecimal balance) {
        this.ownerName = ownerName;
        this.balance = balance;
    }

    public Long getId() { return id; }
    public String getOwnerName() { return ownerName; }
    public BigDecimal getBalance() { return balance; }
    public long getVersion() { return version; }

    public void deposit(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        balance = balance.add(amount);
    }

    public void withdraw(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("insufficient funds");
        }
        balance = balance.subtract(amount);
    }
}
~~~

Conceptual schema example:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance DECIMAL(18, 2) NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT ck_accounts_non_negative CHECK (balance >= 0)
);
~~~

This is a pedagogical example for isolation and ORM; **not a complete design for a production banking system**. Real transfer workflows also require ledgers/auditing, idempotency, transaction identifiers, authorization, error handling, double-spending protection, and much more.

With `@Version`, Hibernate normally includes the old version in the `UPDATE` predicate and increments the version when an entity update succeeds. This catches certain inter-transaction conflicts, yet does not replace DB isolation or constraints.

## 4. DB Isolation Levels: Questions of Visibility and Interleaving

The SQL/JDBC standard commonly defines four levels:

1. `READ UNCOMMITTED`
2. `READ COMMITTED`
3. `REPEATABLE READ`
4. `SERIALIZABLE`

These are useful names for discussion, **not a guarantee that every DB has identical implementations or allows/forbids the exact same anomalies**. DBMSs implement locking or MVCC differently; for example, PostgreSQL and MySQL/InnoDB differ in many details.

### 4.1. Dirty Read — Reading Uncommitted Data

~~~text
Transaction A                         Transaction B
-------------                         -------------
UPDATE accounts
SET balance = 900
WHERE id = 1;
-- NOT YET COMMITTED
                                      SELECT balance
                                      FROM accounts WHERE id = 1;
A ROLLBACK;
~~~

If B observes 900 while A has not committed, that is a **dirty read**: B sees data that may later be rolled back.

`READ UNCOMMITTED` permits dirty reads under the standard model. However, many modern DBs never allow dirty reads even when requested. For instance, PostgreSQL handles `READ UNCOMMITTED` identically to `READ COMMITTED`.

### 4.2. Non-Repeatable Read — Same Row, Two Reads, Two Results

~~~text
Transaction A                         Transaction B
-------------                         -------------
SELECT balance
FROM accounts WHERE id = 1;
-- receives 1000

                                      UPDATE accounts
                                      SET balance = 1200
                                      WHERE id = 1;
                                      COMMIT;

SELECT balance
FROM accounts WHERE id = 1;
-- may receive 1200
~~~

Under `READ COMMITTED`, two separate SELECTs may observe committed data snapshots at different times (depending on the DB). This is a **non-repeatable read**.

**Very important note:** the diagram above describes **two SQL SELECTs actually sent to the database**. If A calls `em.find(Account.class, 1L)` a second time while the context already holds the managed entity, Hibernate may return the old object **without executing a second SELECT**. Thus, you cannot use `find()` results to conclude the DB prevents non-repeatable reads.

### 4.3. Phantom Read — Same Predicate, Result Set Changes

~~~text
Transaction A                         Transaction B
-------------                         -------------
SELECT COUNT(*)
FROM accounts WHERE balance >= 1000;
-- receives 5

                                      INSERT INTO accounts (...)
                                      -- new row balance = 2000
                                      COMMIT;

SELECT COUNT(*)
FROM accounts WHERE balance >= 1000;
-- may receive 6
~~~

Here the same predicate produces a different row count because another transaction inserted a matching row; that is a **phantom**.

Do not confuse phantoms with non-repeatable reads: phantoms concern a predicate's result set, whereas non-repeatable reads usually describe a single row's values changing between two reads.

DBs implement MVCC or predicate/range locking differently, so whether phantoms can happen under `REPEATABLE READ` depends on the implementation.

### 4.4. Write Skew — Each Transaction Updates Different Rows Yet Breaks a Shared Invariant

Suppose an on-call rotation requires **at least one doctor on call**. Doctors A and B are both on call; two transactions both see two doctors on call, and each takes one off call:

~~~text
Transaction 1                         Transaction 2
-------------                         -------------
SELECT count(on_call) = 2;
                                      SELECT count(on_call) = 2;
UPDATE doctors
SET on_call = false
WHERE id = A;
                                      UPDATE doctors
                                      SET on_call = false
                                      WHERE id = B;
COMMIT;                               COMMIT;

Result: nobody is on call.
~~~

Both transactions write **different rows**, so row-level optimistic locking on each individual entity will not necessarily detect the cross-row invariant violation. Write skew can occur under certain isolation/snapshot implementations unless other protections are used.

Depending on the DB and query/locking strategy, `SERIALIZABLE` can prevent schedules that are not serializable-equivalent, typically by blocking or aborting one transaction; the application must be prepared to **retry in a new transaction** upon serialization failure.

### 4.5. Lost Update — Overwriting Another Transaction's Change

Suppose two transactions read balance 100. A adds 20 and B adds 30 by computing new values independently:

~~~text
Transaction A                         Transaction B
-------------                         -------------
READ balance = 100
                                      READ balance = 100
SET balance = 120
COMMIT
                                      SET balance = 130
                                      COMMIT
                                      (+20 update may be lost)
~~~

If the DB/transaction/API allows both updates to write values computed from an old snapshot without conflict detection, ending at 130 instead of 150 is a **lost update**.

Solutions can include:

- `@Version` and optimistic locking when updating via managed entities.
- Row locking via `SELECT ... FOR UPDATE`/`PESSIMISTIC_WRITE` in an appropriate transaction.
- Atomic SQL update `SET balance = balance + :delta` when semantics allow.
- Suitable DB isolation/serialization.
- Full transaction retry on conflict detection.

Do not claim that `READ COMMITTED` in every DB always allows lost updates, or that `REPEATABLE READ` in every DB always prevents them: behavior depends on the update protocol, DB conflict detection, and application versioning/locking.

## 5. General Isolation Level Comparison Table

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read | General Intent |
|---|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible | Weakest visibility guarantee per standard model |
| `READ COMMITTED` | No | Possible | Possible | Each statement reads committed data per DB semantics |
| `REPEATABLE READ` | No | Usually prevented | Depends on DB/standard and implementation | Greater stability for rows already read |
| `SERIALIZABLE` | No | No, for transactions succeeding under serializable semantics | No, per serializable transaction history | Outcome equivalent to some serial order of successful transactions |

This table is a **high-level conceptual overview**, not a maximum guarantee for PostgreSQL, MySQL, Oracle, SQL Server, or other engines.

Key points to note:

- `REPEATABLE READ` in PostgreSQL is snapshot-isolation-based and can differ from the same-named level in other engines. A consistent snapshot does not mean all cross-row invariants are protected; write skew may still require extra mechanisms.
- `READ COMMITTED` in PostgreSQL normally uses statement-level snapshots; two separate SELECTs can see different results after another transaction commits.
- `SERIALIZABLE` can detect conflicts and abort/roll back a transaction; it does not guarantee both competing transactions simply wait and both succeed.
- `READ UNCOMMITTED` does not necessarily produce dirty reads; PostgreSQL implements it as `READ COMMITTED`.
- Isolation level is **only part** of concurrency design; unique/FK/CHECK constraints and application locks still play independent roles.

### 5.1. Isolation Configuration Is Transaction/JDBC Configuration, Not `@Column`

Spring example:

~~~java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(isolation = Isolation.REPEATABLE_READ)
public void runReport() {
    // SQL in this transaction is governed by the isolation
    // applied by the transaction manager / datasource / database.
}
~~~

`@Transactional(isolation = ...)` does not make an entity immutable, does not force Hibernate to `refresh`, and does not change previously returned Java references.

In plain JDBC, you can use:

~~~java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
~~~

Requires importing `java.sql.Connection`. Changing isolation must occur at the **right time/transaction boundary** and follow JDBC driver, pool, and DB rules. Never alter the isolation of a connection currently participating in a framework-managed transaction, as that can break the transaction manager's contract or cause unintended behavior.

## 6. ORM State Mechanics: Managed, Detached, Flush, and Identity Map

Isolation levels explain what **SQL is allowed to observe**; entity state explains what **Hibernate keeps in Java and synchronizes**.

### 6.1. Four Lifecycle States Revisited in a Transaction Context

| State | Meaning to ORM | Relation to Database Transaction |
|---|---|---|
| `Transient` (new) | Object does not belong to any persistence context | Does not generate SQL merely from constructor execution |
| `Managed` | Context tracks persistent state and identity | Can be flushed within an appropriate transaction |
| `Detached` | Object no longer belongs to that context | Calling setters does not auto-UPDATE in another transaction |
| `Removed` | Context records deletion request | DELETE may not be sent until flush |

Example:

~~~java
Account a = new Account("An", new BigDecimal("100.00"));
// a: transient

em.getTransaction().begin();

em.persist(a);
// a: managed

a.deposit(new BigDecimal("20.00"));
// Hibernate may include balance 120 in INSERT/UPDATE on flush.

em.flush();
// SQL synchronized; transaction not yet committed.

em.detach(a);
// a: detached; further changes are not dirty-checked by this context.

em.getTransaction().commit();
~~~

For an existing entity:

~~~java
em.getTransaction().begin();

Account a = em.find(Account.class, accountId);
// a is managed in the context if found.

a.deposit(new BigDecimal("20.00"));
// Usually no save/update call is needed.

em.getTransaction().commit();
// Hibernate flushes as needed; DB commits if successful.
~~~

You cannot determine state solely from `id == null`. A transient entity may have an assigned ID, while a managed entity not yet inserted may already have received an ID from a sequence. What matters is **whether the instance belongs to the current persistence context**.

### 6.2. Identity Map Differs from SQL Snapshots

~~~java
Account first = em.find(Account.class, accountId);
Account second = em.find(Account.class, accountId);

System.out.println(first == second); // true within the same context
~~~

The second `find` typically issues no new SQL if the entity is already managed. Even if the database is at `READ COMMITTED`, Hibernate may return the exact same object with its previously read values.

This preserves object-graph identity consistency: if `Order.account` and a separate `Account` lookup represent the same row, Hibernate avoids creating multiple managed instances with the same identity in one context.

**Never call this behavior "the DB provided repeatable read."** The DB may never have received a second SELECT at all.

### 6.3. Dirty Checking Is Not Isolation

~~~java
em.getTransaction().begin();

Account managed = em.find(Account.class, id);
managed.deposit(new BigDecimal("10.00"));

em.getTransaction().commit();
~~~

Dirty checking detects modified persistent state to generate SQL. By itself, it does not protect against conflicts with other transactions. In applications with concurrent writers, consider versioning, locking, isolation, atomic SQL, and constraints.

For instance, two independent contexts both read balance 100 and each updates the entity to a new balance. Both being managed **is not enough** to guarantee the final sum is 130 when one deposits 10 and the other deposits 20; `@Version` or proper updates/locking decide how conflicts are detected.

### 6.4. ORM Snapshots Differ from Database MVCC Snapshots

The word "snapshot" appears at both layers, with different meanings:

**ORM snapshot:**
- The representation of persistent state Hibernate keeps to diff dirty fields.
- Bound to a managed entity inside a persistence context.
- Affected by flush, load, refresh, and dirty-tracking implementation.
- Not a guarantee of having a uniform version of every DB row at a single point in time.

**Database MVCC snapshot:**
- The database rule determining which row versions an SQL statement or transaction is allowed to see.
- Directly tied to isolation and concurrency.
- May be taken per statement or per transaction depending on DB/isolation.
- Not a collection of Java entity objects.

The two snapshots can be out of sync. For instance, the ORM may still hold balance 100 while an SQL SELECT in the same `READ COMMITTED` transaction observes the newly committed 120, provided that SQL actually runs and database visibility allows it.

## 7. Case Study: Two EntityManagers and One Row, `READ COMMITTED`

Suppose the database contains:

~~~sql
INSERT INTO accounts (id, owner_name, balance, row_version)
VALUES (10, 'An', 100.00, 0);
~~~

Two independent EntityManagers:

~~~text
Transaction A / EntityManager A             Transaction B / EntityManager B
----------------------------------           --------------------------------
BEGIN (READ COMMITTED)

a1 = emA.find(Account, 10)
SQL SELECT -> balance=100
a1 MANAGED in context A

                                             BEGIN
                                             b1 = emB.find(Account, 10)
                                             b1.deposit(20)
                                             flush UPDATE, COMMIT
                                             DB balance=120

a2 = emA.find(Account, 10)
Usually NO new SELECT
a2 == a1; a2.balance=100

COMMIT A
~~~

This scenario does not contradict `READ COMMITTED`, because the second `emA.find` was satisfied directly from the context.

### 7.1. What If an Actual SQL Query Runs?

Suppose A uses a JPQL scalar projection:

~~~java
BigDecimal balanceFromQuery = emA.createQuery(
        "select a.balance from Account a where a.id = :id",
        BigDecimal.class)
    .setParameter("id", 10L)
    .getSingleResult();
~~~

At `READ COMMITTED` on a DB like PostgreSQL, once transaction B has committed and assuming no conflicting local changes, the new scalar SELECT can see balance 120. Yet `a1.getBalance()` may remain 100, because `a1` is an existing managed instance and Hibernate is not required to refresh it when a scalar query returns.

**Note:** Query flush mode, pending changes in context A, locks, and isolation can influence the result. If A modified `balance` and Hibernate flushed before the query, the behavior will no longer resemble a read-only transaction.

### 7.2. Entity Queries Also Do Not Automatically Refresh Managed Instances

~~~java
Account fromQuery = emA.createQuery(
        "select a from Account a where a.id = :id",
        Account.class)
    .setParameter("id", 10L)
    .getSingleResult();
~~~

The provider may execute a SELECT to resolve identity, yet when the context already manages `Account#10`, Hibernate reuses that managed instance. Do not assume an object returned from JPQL automatically gets every fresh value from the DB.

This is a frequent source of confusion: **SQL reading newer data** and **the entity object in context being refreshed** are two different events.

### 7.3. Using `refresh` to Reload When Truly Needed

~~~java
Account a = emA.find(Account.class, 10L);

// Transaction B commits changes to the DB.

emA.refresh(a);

BigDecimal current = a.getBalance();
~~~

`refresh` asks the provider to reload the managed entity's state from the database, overwriting the instance's persistent state with values visible to the current transaction/isolation.

Under `READ COMMITTED`, if the refresh SQL runs after B commits and is unimpeded by locks or other visibility rules, A can receive the new value.

**However, `refresh` does not bypass database isolation.** In a transaction with a fixed snapshot such as PostgreSQL `REPEATABLE READ`, a refresh inside the same transaction can continue observing the old snapshot, missing B's new commit.

Moreover, `refresh` can **discard unflushed local changes**:

~~~java
Account a = emA.find(Account.class, 10L);
a.deposit(new BigDecimal("10.00")); // local balance 110

emA.refresh(a);
// Can overwrite local balance 110 with data read from the DB.
~~~

Therefore, never call `refresh` as a default fix for all consistency issues.

### 7.4. Does `clear` Followed by `find` Differ from `refresh`?

~~~java
emA.clear(); // Detach all managed entities from context A.

Account reloaded = emA.find(Account.class, 10L);
~~~

`clear()` detaches all prior instances so a subsequent `find` may issue a fresh SELECT. `refresh()` keeps the exact same managed instance in the context while reloading its values. Both still depend on database isolation when executing SQL SELECT.

| Aspect | `refresh(a)` | `clear(); find(...)` |
|---|---|---|
| Detaches all entities from context? | No | Yes |
| Keeps the same Java instance `a`? | Yes, if refresh succeeds | Not guaranteed; fresh context loads a new instance |
| Can overwrite/discard unflushed changes? | Yes for `a` | Yes for all pending entities |
| Bypasses DB snapshot? | No | No |
| Requires SQL reload? | Normally yes | When query needs to load from DB |
| Blast radius | One entity and configured cascades | Entire context |

Never call `clear` casually in a transaction holding other unflushed changes: those changes may be lost. Never call `refresh` casually when a user just edited form values that have not yet been committed.

### 7.5. What If A Modifies the Stale Entity and Commits After B?

Suppose:

~~~text
A reads Account#10 balance=100, version=0
B reads Account#10 balance=100, version=0
B updates balance=120, version=1, COMMIT
A computes balance=110 and tries to COMMIT
~~~

If the mapping has `@Version` and both update via normal Hibernate managed entities, A will normally fail to overwrite silently: A's update includes the old version predicate and hits a conflict because the DB already has the new version.

This mechanism **does not come from the first-level cache itself**, nor does it mean `READ COMMITTED` turned into `SERIALIZABLE`. It is **optimistic concurrency control** at the ORM layer cooperating with SQL UPDATE and the database.

## 8. Case Study: `REPEATABLE READ` Does Not Mean "Every Object Auto-Refreshes"

Take PostgreSQL `REPEATABLE READ` as a concrete example. Suppose:

~~~text
Transaction A (REPEATABLE READ)       Transaction B
----------------------------------    --------------------------
BEGIN
SELECT balance WHERE id=10
-> balance=100
(Snapshot of transaction A)

                                     UPDATE balance=120
                                     COMMIT

A calls em.clear()
A SELECTs the same row again
-> per A's snapshot, can still see 100
~~~

Here `clear()` forced the ORM to drop the old object, yet the database still served the version matching A's snapshot. If A tries to write a row updated by transaction B, PostgreSQL may detect a conflict and raise a serialization/concurrent update error depending on the schedule.

This is a crucial counterexample to the misconception: **"Just clear the session to always read the latest data."** Clearing only wipes ORM managed state; it does not alter the already-established DB snapshot.

### 8.1. A Long `READ COMMITTED` Transaction Still Shouldn't Hold a Context Forever

`READ COMMITTED` lets new SQL SELECTs see fresh commits, yet a long-lived persistence context still accumulates huge numbers of managed entities and stale state. Thus, choosing lower isolation **does not eliminate** the need to manage `EntityManager`/session lifecycles.

For example, processing 50,000 rows in a loop while keeping the context open across all operations:

~~~java
for (Long id : ids) {
    Account account = em.find(Account.class, id);
    // ...
}
~~~

As too many entities become managed, memory grows and the application may fail to observe external changes as expected. You may need to split transactions/contexts by chunk, stream DTOs, or flush/clear appropriately depending on your goal. That is an ORM state and performance decision, not a direct property of `READ COMMITTED`.

### 8.2. Does `SERIALIZABLE` Make Every Java Reference Safe?

No. `SERIALIZABLE` is a database guarantee about the execution history of **successfully committed** transactions per implementation. It does not magically update a detached object held across HTTP requests in memory. Nor does it guarantee two concurrent transactions both succeed: one may be aborted and require retrying from scratch.

If code holds an old entity after a transaction ends and starts a new transaction, that entity may be detached. Setting `SERIALIZABLE` on the new transaction does not make that detached entity managed or fresh; reload it and reapply business logic inside the new context/transaction.

## 9. Flush and Commit: ORM Syncs SQL, DB Decides Visibility

In JPA/Hibernate, **flush** is when the provider sends pending SQL to synchronize the persistence context with the database. **Commit** is when the database transaction confirms changes.

~~~java
em.getTransaction().begin();

Account a = em.find(Account.class, accountId);
a.deposit(new BigDecimal("20.00"));

em.flush(); // SQL UPDATE may have run in current transaction.
// Not yet committed.

em.getTransaction().commit();
~~~

Impact on concurrency:

- The current transaction can normally observe its own changes per database semantics.
- Another transaction at `READ COMMITTED` must not see the current transaction's uncommitted changes.
- Under appropriate isolation, other transactions may wait on locks or hit conflicts.
- On rollback, SQL flushed yet uncommitted never becomes durable.
- Flush does not detach entities and does not auto-refresh entities from other transactions.

### 9.1. `AUTO` Flush Before Queries

Default `FlushModeType.AUTO` can cause Hibernate to flush before running a query so query results stay consistent with pending changes per spec/provider rules.

~~~java
em.getTransaction().begin();

Account a = em.find(Account.class, accountId);
a.deposit(new BigDecimal("20.00"));

BigDecimal balance = em.createQuery(
        "select a.balance from Account a where a.id = :id",
        BigDecimal.class)
    .setParameter("id", accountId)
    .getSingleResult();

em.getTransaction().commit();
~~~

Do not guess "this SELECT reads old DB values because `flush` wasn't called" or "this SELECT definitely triggers an UPDATE beforehand" without knowing the flush mode, query, and implementation. Hibernate flushes based on query spaces/metadata, and any emitted SQL obeys DB isolation.

### 9.2. Flush Can Expose Errors Early, Yet Is Still Not Commit

`UNIQUE`, FK, or `CHECK` constraints can be verified when SQL INSERT/UPDATE executes at flush. Certain constraints may be deferred by the DB until commit if declared/configured as deferrable.

Even if flush succeeds, commit can still fail due to conflicts, deferred constraints, infrastructure failures, or other transaction mechanics. Never tell callers a business operation permanently succeeded right after `em.flush()`.

### 9.3. Transaction Rollback Does Not Restore Java Fields

~~~java
em.getTransaction().begin();

Account a = em.find(Account.class, accountId);
a.deposit(new BigDecimal("50.00"));

em.getTransaction().rollback();
~~~

The DB rolls back, yet variable `a` may still retain the incremented balance in RAM. Rollback **does not invoke reverse setters** to restore the entire object graph. After an exception/rollback, stop trusting the broken context; for an application-managed `EntityManager`, roll back, close it, and open a fresh context for the next use case.

## 10. Optimistic Locking: `@Version` Is Not an Isolation Level

**Optimistic locking** fits when write conflicts are relatively infrequent and the application prefers checking at write time rather than locking rows upon reading.

With an entity having:

~~~java
@Version
@Column(name = "row_version", nullable = false)
private long version;
~~~

Hibernate conceptually generates an UPDATE like:

~~~sql
UPDATE accounts
SET balance = ?, row_version = ?
WHERE id = ? AND row_version = ?;
~~~

Suppose the row initially has `balance = 100, version = 5`:

~~~text
Transaction A                            Transaction B
-------------                            -------------
Read balance=100, version=5
                                         Read balance=100, version=5
                                         UPDATE balance=120, version=6
                                         WHERE id=10 AND version=5;
                                         COMMIT

A attempts UPDATE balance=130, version=6
WHERE id=10 AND version=5;
-> zero matching rows: conflict
~~~

The provider may throw `OptimisticLockException` or a related exception at flush/commit (sometimes earlier). Thus B's change is not silently overwritten by A through normal managed-entity updates, provided all writers follow versioning.

**Separate the three responsibilities:**

- **DB isolation:** visibility, locking, and allowable concurrent schedules.
- **Hibernate managed state:** tracking entities and detecting changes needing UPDATE.
- **`@Version`:** verifying the version upon write and detecting one class of conflicts using SQL/DB matching.

A `READ COMMITTED` transaction can still avoid single-row lost updates using `@Version`. Yet `@Version` does not convert the entire transaction into `SERIALIZABLE`.

### 10.1. Why Per-Entity Versioning Is Insufficient for Multi-Row Invariants

Recall the "at least one doctor on call" rule. T1 only modifies Doctor A; T2 only modifies Doctor B. Each row has its own version and each transaction updates **a different row**. Neither hits a version conflict, yet together the "at least one doctor on call" invariant is broken.

You may need DB-appropriate `SERIALIZABLE` isolation, a locked/versioned shared control row, constraints, or a transaction protocol guarding cross-row invariants. Never claim "every entity has `@Version`, so all business invariants are safe."

### 10.2. Detached Entities and `merge`

~~~java
Account detached = ...; // Loaded in a previous request, version=5.
Account managed = em.merge(detached);
~~~

`merge` copies the detached instance's state onto a managed instance and returns **the managed instance**. It does not convert the passed-in object into a managed one. If the DB version already changed, a conflict can be detected during merge, flush, or commit.

In multi-request APIs, prefer DTOs containing only editable fields; have the service load a managed entity inside the new transaction and update selectively. If detecting edits against stale client state is required, explicitly pass version/ETag/`If-Match` tokens.

When `OptimisticLockException` fails a transaction, do not keep editing on the old context. Normally roll back, close/discard the broken context, start a new transaction/context, reload fresh data, and either perform a bounded retry or return a conflict error to the user. **Retries must re-evaluate business conditions**, not just re-run a computation from stale data.

## 11. Pessimistic Locking: The ORM Requests Database-Enforced Locks

JPA supports requesting pessimistic locks:

~~~java
import jakarta.persistence.LockModeType;

em.getTransaction().begin();

Account account = em.find(
    Account.class,
    accountId,
    LockModeType.PESSIMISTIC_WRITE
);

account.withdraw(new BigDecimal("50.00"));

em.getTransaction().commit();
~~~

Hibernate and the dialect emit corresponding SQL locking syntax, such as variants of `SELECT ... FOR UPDATE` on supporting DBs. The lock is a **database mechanism scoped to the transaction**, not a flag stored inside a Java entity across requests.

### 11.1. When Is `PESSIMISTIC_WRITE` Useful?

When two transactions contend to modify **the exact same row**, the first to lock forces the other to wait or fail with timeout/conflict. This helps read-check-write workflows needing to keep the row untouched by other transactions while executing.

However:

- Locking one row does not automatically guard arbitrary cross-row conditions.
- A real transaction must span both the read and the write.
- Long locks increase contention, deadlocks, and latency.
- Never hold a transaction open while calling external services or waiting for user input.
- Timeouts, SQL syntax, lock escalation, and deadlock detection vary by DB/driver.

### 11.2. JPA Lock Modes

| Lock mode | Intent |
|---|---|
| `OPTIMISTIC` | Request optimistic lock/version check per contract |
| `OPTIMISTIC_FORCE_INCREMENT` | Request version increment per contract/provider |
| `PESSIMISTIC_READ` | Request read lock per DB capabilities |
| `PESSIMISTIC_WRITE` | Request write lock per DB capabilities |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock plus version increment as supported |

Never assume `PESSIMISTIC_READ` generates identical SQL across PostgreSQL, Oracle, MySQL, and SQL Server. Providers/dialects use differing implementations.

Timeout hint example:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout", 1000
);

Account account = em.find(
    Account.class,
    accountId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
~~~

Requires importing `java.util.Map`; driver/DB support for lock timeouts varies. Setting a timeout does not turn `READ COMMITTED` into `REPEATABLE READ`, nor does it fix an overly long transaction.

### 11.3. Locks Do Not Live "Inside a Detached Object"

~~~text
Transaction A:
    SELECT Account#10 FOR UPDATE
    COMMIT
    -> lock released by DB

Request B later:
    holds Java object Account#10 from A
    -> NO LONGER holds A's lock
~~~

To lock during operation B, you must begin transaction B and acquire the appropriate lock at the DB. Passing Java entities between requests never carries transaction locks with them.

## 12. Atomic SQL and DB Constraints: An Independent Protection Layer

Some mutations can be written directly as conditional SQL, avoiding the pattern of reading old values into Java and computing new ones.

Inventory example:

~~~sql
UPDATE inventory
SET quantity = quantity + 5
WHERE product_id = 42;
~~~

For stock deduction disallowing negative values:

~~~sql
UPDATE inventory
SET quantity = quantity - 3
WHERE product_id = 42
  AND quantity >= 3;
~~~

If the update affects 0 rows, stock may be insufficient or the product ID may not exist; business code must distinguish these if important. DB constraints still protect the data:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_non_negative CHECK (quantity >= 0);
~~~

**Atomic SQL** solves a specific transformation without reading-modifying-writing stale entities. However, if the context already holds `Inventory#42`, after native SQL that object may still retain the old quantity. SQL correctness and Java managed state must still be managed separately.

### 12.1. `UNIQUE` Is Not an Isolation Level

Suppose registering a new email:

~~~java
if (!repository.existsByEmail(email)) {
    repository.save(new Customer(email));
}
~~~

Two transactions can both observe "does not exist" and both insert. Under `READ COMMITTED`, this creates a race. You need an appropriately scoped DB unique constraint:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_email UNIQUE (email);
~~~

Constraints block duplicates even if an SQL script or another application writes to the table. Code must handle duplicate errors and roll back the transaction cleanly. Never rely on the first-level cache or `existsByEmail` instead of a constraint.

### 12.2. Foreign Keys and `CHECK` Are Not Replaced by ORM State Either

`@ManyToOne(optional = false)`, `@Column(nullable = false)`, and Java validation are metadata/application checks. If every write path must guarantee FK integrity, non-nullability, and valid value ranges, the database itself must enforce the corresponding constraints.

Isolation governs how transactions run concurrently; **constraints** define which data states the DB accepts. They complement one another.

## 13. Second-Level Cache and Query Cache Are Not Transaction Snapshots

Beyond the first-level cache, Hibernate can configure a second-level cache and query cache. Distinguish these mechanisms:

| Mechanism | Scope | Purpose |
|---|---|---|
| First-level cache / persistence context | One `EntityManager`/`Session` | Identity map, managed state, dirty checking |
| Second-level cache (optional) | Shareable across sessions | Caches entity/collection data per policy |
| Query cache (optional) | Shareable per query config | Caches result sets/identifiers per strategy |
| Database MVCC snapshot | DB statement/transaction | Rules for which row versions are visible |
| Database buffer cache | Database engine | Caches pages/indexes for SQL execution |

Second-level cache does not make an instance from session A managed in session B. Query cache does not enforce `SERIALIZABLE`; it can let a query skip issuing SQL SELECT on repeat calls, yet that is caching behavior—not SQL transaction isolation.

Changes via native SQL or systems outside Hibernate can leave caches stale unless invalidation is coordinated. Especially for operations needing strict consistency, never rely on caches to enforce uniqueness, balances, access rights, or concurrency invariants.

## 14. Bulk JPQL/SQL Modifies the DB Without Auto-Refreshing Managed Entities

Consider a context that already loaded an `Account`:

~~~java
Account account = em.find(Account.class, 10L);
// account.balance = 100.
~~~

Then a bulk JPQL update executes:

~~~java
int changed = em.createQuery(
        "update Account a " +
        "set a.balance = a.balance + :delta " +
        "where a.id = :id")
    .setParameter("delta", new BigDecimal("10.00"))
    .setParameter("id", 10L)
    .executeUpdate();
~~~

Bulk DML acts directly on the database rather than updating each managed instance via dirty checking. `account.getBalance()` can still be 100 even though SQL incremented it to 110 in the DB transaction.

Practical consequences:

- `em.find(Account.class, 10L)` can return the same stale instance from the identity map.
- `em.refresh(account)` reloads per current transaction visibility, yet can overwrite local edits.
- `em.clear()` detaches all entities and can discard unflushed pending changes.
- Entity lifecycle callbacks, cascades, and standard per-entity optimistic version handling are not applied to bulk SQL automatically.
- If version updates or conflict checks are needed during bulk updates, design explicit SQL and transaction protocols.

An intentional workflow may separate steps:

~~~text
1. Flush/complete managed changes you need to keep.
2. Run bulk DML in the appropriate transaction.
3. End the context or refresh/clear in a controlled manner.
4. Use fresh state in an appropriate context.
~~~

Do not call `clear()` indiscriminately while other entities still have unflushed changes. And never treat bulk DML as a "Hibernate command that updates every Java object in memory."

If another system's SQL script modifies an account, open contexts do not automatically receive those updates either. **Database visibility does not equal synchronizing the entire in-memory object graph.**

## 15. Spring `@Transactional`: Configuring Isolation Differs from Managing `EntityManager`

In Spring, developers typically configure transactions on services:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountService {
    private final AccountRepository repository;

    public AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public void deposit(Long id, BigDecimal amount) {
        Account account = repository.findById(id).orElseThrow();
        account.deposit(amount);
    }
}
~~~

This snippet assumes `AccountRepository` is a properly declared repository and `Account` defines `deposit` as shown earlier. The Spring transaction manager coordinates the transaction when invoked through the transaction interceptor/proxy.

Key points:

- `isolation = Isolation.READ_COMMITTED` requests isolation per transaction manager/database capabilities; it does not change how `EntityManager` manages its identity map.
- `@Transactional` defines a transaction boundary by propagation and invocation scope; it **does not automatically return a fresh entity** on every repository call.
- `EntityManager` is usually provided by Spring as a proxy bound to the transaction's persistence context.
- Pair it with properly configured datasources/connection pools; do not alter connections via independent JDBC code behind the transaction manager's back.
- `@Transactional(readOnly = true)` is a framework/provider optimization hint, **not synonymous with `SERIALIZABLE` or immutable SELECT snapshots**.

### 15.1. Propagation Affects Actual Isolation

Suppose service A already opened a transaction:

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void outer() {
    innerService.run();
}
~~~

And service B requests:

~~~java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void run() {
    // ...
}
~~~

If `run()` joins the existing transaction via default `REQUIRED` propagation, the inner method's isolation request may **not change the isolation already established for the outer transaction**. Isolation is normally set when starting a new transaction.

Never assume seeing `@Transactional(isolation = SERIALIZABLE)` on a method guarantees every SQL statement inside it runs at `SERIALIZABLE` regardless of the caller.

Remedies:

- Design explicit transaction boundaries so methods needing higher isolation start a new transaction in the right scope.
- If using `REQUIRES_NEW`, understand the new transaction commits/rolls back independently from the outer one and may borrow another connection.
- Check whether your transaction manager supports validating isolation against existing transactions.
- Avoid unnecessary outer transactions and avoid nesting merely to work around propagation confusion.

### 15.2. Self-Invocation and Transaction Proxies

A class calling its own `@Transactional` method:

~~~java
@Service
public class ExampleService {
    public void outer() {
        this.inner(); // Usually bypasses proxy in Spring proxy mode.
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void inner() {
        // ...
    }
}
~~~

Under standard proxy-based AOP, self-invocation bypasses the transaction interceptor, so the annotation on `inner()` may not create a transaction as expected. The clean fix is extracting the boundary method into another bean or using `TransactionTemplate`. Always verify which AOP/AspectJ mode your project actually configures.

### 15.3. Open Session in View Is Not Isolation

OSIV (Open Session in View) keeps the persistence context/session open for the web request scope so lazy associations can be accessed in views/serializers. It does not mean a single long database transaction spans the entire request, nor does it guarantee read consistency.

When an API serializer loads lazy collections after the service transaction has closed, it can trigger SQL outside intended business boundaries, cause N+1 queries, or observe data from a different point in time. For systems requiring strict consistency, design fetch plans and DTOs inside explicitly defined transactions.

## 16. Consistent Reads: Choosing Isolation Levels and ORM Usage

Define your **consistency target** before choosing an isolation level.

### 16.1. Ordinary Display Screens

A product view simply displays name and price. Data may change between requests and showing the latest millisecond is non-critical. `READ COMMITTED` with a short per-request/transaction context usually suffices.

If the same request runs multiple queries that must reflect a single consistent timestamp, evaluate DB snapshot semantics or build a DTO queried in the proper scope. Holding one managed instance in the first-level cache does not guarantee **all tables** were read from the same snapshot.

### 16.2. Multi-Query Reports Needing a Unified Snapshot

A report computes total revenue alongside per-order details. If the summary query runs at t1, the detail query runs at t2, and another transaction inserts an order in between, the totals may disagree under `READ COMMITTED`.

When business needs require a stable snapshot, choose an appropriate database snapshot/isolation level—such as PostgreSQL `REPEATABLE READ` for the reporting transaction. Remember that long transactions carry MVCC/lock costs and other DBs' isolation semantics may differ.

**The persistence context does not create a snapshot of the entire database.** Loading 10 entities in the first query does not freeze the rest of the database for the report.

### 16.3. Read–Check–Write on a Critical Row

For example, withdrawing money:

~~~java
@Transactional
public void withdraw(Long accountId, BigDecimal amount) {
    Account account = em.find(
        Account.class, accountId, LockModeType.PESSIMISTIC_WRITE
    );
    account.withdraw(amount);
}
~~~

When concurrent operations on the same row must not simultaneously pass a condition, pessimistic locking or optimistic versioning with retries/error handling can fit. Ensure locking executes within a transaction and handle timeouts/deadlocks properly.

With atomic conditional SQL updates, some invariants can be enforced without loading the entity, though that alters how ORM callbacks, versioning, and managed state apply.

### 16.4. Cross-Row Invariants

Examples include total allocation not exceeding a limit or keeping at least one doctor on call. Protecting these may require `SERIALIZABLE` isolation, locking an aggregate-control row, schema constraints, or redesigning the data model.

A `@Version` on individual entities will not catch two transactions modifying different rows. Analyze the specific invariants and transaction schedules.

### 16.5. Paginated Lists Over Changing Data

If an API fetches page 1 in transaction A and page 2 in transaction B, rows may be inserted or deleted in between. No isolation level on transaction A preserves a snapshot for transaction B after A ends.

Approaches:

- Accept that data evolves as queries execute.
- Use keyset pagination on a stable key to avoid offset-shift skips/duplicates.
- Define a dataset cutoff/version.
- Use a dedicated snapshot/staging/result set when a report must stay invariant across pages.

A persistence context cannot serve as a general mechanism to "freeze" row lists for users across requests.

## 17. Designing a Two-Transaction Experiment Without Confusing ORM and DB

To observe an anomaly accurately, distinguish **ORM reads from managed instances** from **sending actual SQL**.

An experiment needs three controlled variables:

1. Database/isolation: e.g., PostgreSQL with `READ COMMITTED` or `REPEATABLE READ`.
2. Read mechanism: `em.find` when already managed, `em.refresh`, `em.clear(); find`, or scalar JPQL/native SELECT.
3. Transaction schedule: A reads first; B updates and commits; A reads again within the same transaction A if testing isolation.

### 17.1. Sample Test Schedule

~~~text
Setup: Account#10, balance=100, version=0.

A: BEGIN, isolation configured.
A: emA.find(Account, 10) -> managedA.balance=100

B: BEGIN.
B: emB.find(Account, 10)
B: change balance=120
B: COMMIT.

A: second emA.find(Account, 10)
   -> record whether a new SELECT runs

A: run scalar query SELECT balance
   -> record SQL and value

A: emA.refresh(managedA) or emA.clear(); find(...)
   -> record SQL and value

A: COMMIT or ROLLBACK.
~~~

To test `READ COMMITTED` vs. `REPEATABLE READ` reproducibly, enforce the sequence above using synchronization barriers/latches across threads or two sequentially controlled connections/transactions in an integration test.

### 17.2. Never Share One `EntityManager` Across Two Threads

Incorrect:

~~~java
// Two threads sharing one EntityManager instance.
threadA(() -> sharedEntityManager.find(Account.class, 10L));
threadB(() -> sharedEntityManager.find(Account.class, 10L));
~~~

`EntityManager` is not thread-safe. Each transaction/thread must have **its own `EntityManager`** and proper transaction management. If a test annotates the test method with `@Transactional` and spawns another thread, that thread will not automatically join the test's thread-bound transaction.

### 17.3. Java SE Example with Two EntityManagers

The following logic fits when the database/driver supports JDBC isolation configuration and `EntityManager` is resource-local. Barrier coordination is omitted to focus on the steps:

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();
    Account a = emA.find(Account.class, 10L);
    BigDecimal firstValue = a.getBalance();

    emB.getTransaction().begin();
    Account b = emB.find(Account.class, 10L);
    b.deposit(new BigDecimal("20.00"));
    emB.getTransaction().commit();

    // ORM read: may receive the same managed instance of A.
    Account again = emA.find(Account.class, 10L);
    BigDecimal ormValue = again.getBalance();

    // Scalar SQL path: asks provider to execute query.
    BigDecimal sqlValue = emA.createQuery(
            "select a.balance from Account a where a.id = :id",
            BigDecimal.class)
        .setParameter("id", 10L)
        .getSingleResult();

    // Observe results before deciding to refresh/clear.
    System.out.println(firstValue + " / " + ormValue + " / " + sqlValue);

    emA.getTransaction().commit();
} finally {
    if (emA.getTransaction().isActive()) emA.getTransaction().rollback();
    if (emB.getTransaction().isActive()) emB.getTransaction().rollback();
    emA.close();
    emB.close();
}
~~~

This is an **illustrative template for building integration tests**, not a standalone deterministic test for every DB. Before running it, configure isolation explicitly, ensure the row exists, control timing, and handle conflicts if transactions collide. Running sequentially on one thread with two `EntityManager` instances helps clarify ordering, yet does not reproduce blocking/deadlocks/write skew that true multi-threaded concurrency surfaces.

If your test framework rolls back transactions at test end, verify transaction B actually committed before A re-read. Using an in-memory DB instead of production PostgreSQL/MySQL does not accurately represent real DB behavior.

### 17.4. What to Record in Results

To pinpoint the cause:

- Actual isolation level of the transaction/connection.
- When each transaction started and committed.
- SQL logs: did the second read emit a SELECT?
- Managed instance identity: is `first == second`?
- Were `refresh`/`clear` invoked?
- Are second-level/query caches enabled?
- Is `@Version` present with a version-checked UPDATE?
- Did any transaction roll back or hit a serialization failure?

Evidence from SQL logs and database behavior prevents two opposite misdiagnoses: "`READ COMMITTED` doesn't work" and "Hibernate bypassed isolation." In reality, the ORM simply returned a managed object or the query ran under an unexpected DB snapshot.

## 18. Core Principles for Isolation with Hibernate

### 18.1. Set Isolation at the Start of the Transaction

Isolation usually must be set before relevant SQL runs in the transaction, obeying driver/transaction manager rules. Changing isolation after reads have already occurred may be rejected, ignored, or behave unpredictably.

In PostgreSQL, conceptual SQL looks like:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT balance FROM accounts WHERE id = 10;

COMMIT;
~~~

This is PostgreSQL-specific illustration SQL. In Spring applications, let the transaction manager set isolation rather than manually sending `BEGIN`/`SET TRANSACTION` on a framework-controlled connection, unless you understand the exact integration contract.

### 18.2. Highest Isolation Is Not the Default Choice for Every Task

`SERIALIZABLE` curbs complex concurrency anomalies, yet increases transaction aborts/retries under contention. If transactions are long, complex, or hot on the same rows, throughput and latency can suffer.

For short operations on a single versioned entity, `READ COMMITTED` + `@Version`/constraints is often more suitable. For reports needing a consistent snapshot, a snapshot isolation level may fit; for multi-row balance invariants, analyze invariants deeply.

**There is no "highest isolation is always best" rule.** Base the choice on target anomalies, workload, DB semantics, retry strategy, and latency requirements.

### 18.3. Do Not Equate Consistency with Freshness

A read result can be **snapshot-consistent** yet **not the most recently committed value**. For example, `REPEATABLE READ` gives a reporting transaction a stable snapshot without reflecting commits that occur after that snapshot began.

Conversely, `READ COMMITTED` lets later statements see fresher data, yet a multi-query report may contradict itself if data changes mid-report.

"Freshness" and "transaction consistency" are distinct goals. The first-level cache adds a third dimension: consistency of the managed object graph within one context.

## 19. Common Mistakes When Confusing Database Isolation with ORM State

| Symptom | Possible Explanation | What to Check |
|---|---|---|
| `READ COMMITTED` yet two `find()` calls return the same old data | Second call retrieved managed instance from first-level cache | Was a second SELECT actually sent? |
| Called `clear()` yet still saw old data | Transaction uses an isolation snapshot or another query/cache | Isolation, transaction snapshot, SQL logs |
| `refresh()` did not see a commit from another transaction | DB snapshot/locks/visibility, or unsuitable query | DB isolation and statement timing |
| `flush()` finished yet another session doesn't see UPDATE | Not yet committed; `READ COMMITTED` hides uncommitted writes | Transaction boundary, flush vs. commit |
| Rolled back yet Java object still holds new value | DB rollback does not undo Java setters | Was context closed/discarded and reloaded? |
| Two managed entities in two `EntityManager`s edit one row | Managed state is local to each context | Versioning, locking, isolation, conflict handling |
| `@Version` failed to enforce "at least one doctor on call" | Each transaction updated a different row | Cross-row invariants, write skew, serializable/aggregate lock |
| Bulk update succeeded yet old entity keeps prior value | Bulk DML does not auto-refresh first-level cache | Refresh/clear/context boundary |
| Scalar query sees new value while entity getter sees old value | SQL and managed instance reflect two different states | Identity map, SQL log, query return type |
| Two transactions both check email absent and then insert | Check-then-act race; isolation/context does not replace `UNIQUE` | DB constraint and duplicate handling |
| `@Transactional(isolation = SERIALIZABLE)` on inner method had no effect | Joined outer transaction; propagation/transaction manager | Actual boundary, proxy, current isolation |
| `@Transactional` on self-call created no boundary | Spring proxy AOP does not intercept `this.method()` | Bean call path, AOP config |
| `PESSIMISTIC_WRITE` did not stop another transaction from editing another row | Locks cover specific resources per DB | Which predicate/invariant needs protection? |
| `SERIALIZABLE` caused serialization failure | DB detected non-serializable schedule | Retry in new transaction, idempotency |
| Second-level cache enabled yet still seeing stale data | Cache invalidation or external writes | Cache policy, write paths, context |
| Closing `EntityManager` then reading lazy relation fails | Detached entity, uninitialized association | Fetch plan/DTO inside transaction |
| Changed isolation on JDBC connection yet outcome unchanged | Wrong timing/connection or outer transaction already active | DataSource, pool, transaction manager, SQL session |
| Concurrency test on H2 behaves differently from PostgreSQL | Different DB implementation | Integration tests on target DB/driver |

There is no single universal fix for all these symptoms. Even the same symptom—"reading stale data"—can stem from managed state, caching, MVCC snapshots, read replicas, transaction propagation, or a query never running. Identify the right layer before choosing a fix.

### 19.1. Mistake: Switching All Transactions to `SERIALIZABLE` to Fix Stale Entities

If `em.find()` returns the same managed instance from the first-level cache, raising isolation will not even trigger a new SQL query. Choose the fix according to need:

- To load fresh DB state in a transaction permitted to see new commits: `refresh`, `clear() + find`, or a fresh context.
- If the DB snapshot must stay stable: accept the snapshot result rather than trying to use `clear` to bypass isolation.
- For safe concurrent updates: versioning, locking, atomic updates, or serializable transactions depending on the invariant.

Enabling high isolation globally can hurt throughput and spike retries without fixing a stale Java object reference.

### 19.2. Mistake: Clearing the Context to "Roll Back SQL"

`clear()` detaches managed entities and may discard unflushed changes; it is **not a database transaction rollback**. If an SQL UPDATE was already flushed in the transaction, `clear` does not undo that SQL. Call transaction `rollback()` to cancel uncommitted writes.

### 19.3. Mistake: Same `EntityManager` Across Transactions Has No Stale State

An application-managed `EntityManager` can live across multiple transactions. When entities stay managed across a long context, they can retain stale state even after a new transaction starts. Never assume a new `BEGIN` automatically reloads all managed objects.

In typical web/service code, short transaction-scoped contexts minimize this risk. Still, even a fresh context only lets SQL observe data according to isolation and transaction start timing.

### 19.4. Mistake: Treating `@Version` as a Replacement for Database Constraints

`@Version` does not make an `email` column unique, guarantee an FK exists, or forbid negative balances if another path updates via SQL. Use database constraints for invariants expressible in the schema, and use versioning for concurrency on managed rows.

### 19.5. Mistake: Assuming SELECT Before UPDATE Is Safe Just Because Both Are in One Method

If a method lacks a proper transaction boundary (e.g., self-invocation, missing transaction proxy, queries running on separate connections), SELECT and UPDATE may not even share a transaction. Even in one transaction, `READ COMMITTED` does not automatically protect read–modify–write races without locks, versioning, or atomic SQL.

Verify transaction boundaries by inspecting real execution scopes, not by seeing two lines adjacent in Java source.

## 20. Choosing the Right Mechanism by Consistency Goal

| Requirement | Mechanism to Consider | What Is Insufficient |
|---|---|---|
| Avoid dirty reads | DB isolation ≥ `READ COMMITTED` | First-level cache |
| Multiple SQL SELECTs sharing one snapshot | Appropriate DB snapshot/isolation | Holding a single managed entity |
| Prevent overwriting updates to the same entity | `@Version`, pessimistic lock, or atomic SQL | Plain dirty checking |
| Guard cross-row conditions | Serializable / locking / control row / constraint per invariant | Per-row `@Version` alone |
| Unique email/SKU | DB `UNIQUE` constraint | `exists` check before insert |
| Prevent negative balance | `CHECK` constraint plus transaction logic / conditional update | Setter validation in a single code path |
| Reload a stale managed entity | `refresh` within suitable isolation | Calling `find` a second time |
| Drop all managed state to re-read | `clear` + intentional query / fresh context | `flush` |
| Persist pending changes | Flush + successful transaction commit | Flush alone |
| Undo uncommitted changes | Transaction rollback | `clear` alone |
| Sync after native/bulk SQL | Appropriate refresh/clear/fresh context | Assuming bulk SQL updates Java objects |
| Reduce lazy-loading errors in API responses | Clear fetch plan/DTOs and transaction | Keeping `Session` open indefinitely |
| Handle serialization failures | Roll back and retry new idempotent transaction | Retrying inside the broken context |
| Authorize field updates | Service/DTO/validation/authorization | Merging an arbitrary client entity |

Matching questions to mechanisms:

- "Why did I re-read inside the same request and still see the old name?" → check **managed instance** and SQL logs first.
- "Why did two concurrent price edits overwrite each other?" → check **`@Version`, locks, or atomic SQL**.
- "Why don't report totals and details match?" → check **snapshots/isolation across multiple queries**.
- "Why did two users register the same email?" → check **DB `UNIQUE` and concurrent insert handling**.
- "Why did a `SERIALIZABLE` transaction abort?" → understand **serialization conflicts and retries**, rather than treating every abort as a bug.

## 21. Self-Practice Exercises

### Exercise 1 — `READ COMMITTED` Yet `find` Does Not Change

~~~java
Account first = em.find(Account.class, 10L);
// Another transaction modifies account and commits.
Account second = em.find(Account.class, 10L);
~~~

**Question:** If `first == second` and the value did not change, can you conclude the database does not support `READ COMMITTED`?

**Hint:** No. Hibernate may not send SQL on the second `find`. This is identity map behavior in the persistence context.

### Exercise 2 — Scalar SQL Sees Fresh Data

Transaction A reads `Account#10` with balance 100. Transaction B changes it to 120 and commits. A runs a scalar JPQL query under PostgreSQL `READ COMMITTED` and sees 120, yet `a.getBalance()` is still 100.

**Question:** What happened?

**Hint:** The scalar query issued fresh SQL observing the newly committed data; managed instance `a` kept its old state. Distinguish DB SELECT results from Java entity state.

### Exercise 3 — Clear Under PostgreSQL `REPEATABLE READ`

Transaction A reads balance 100; B commits balance 120. A calls `clear(); find` yet continues seeing 100.

**Question:** Is `clear` broken?

**Hint:** Not necessarily. `clear` removed ORM cache/context state, yet the SQL SELECT is still governed by A's transaction snapshot under PostgreSQL `REPEATABLE READ`.

### Exercise 4 — Flushed Yet Uncommitted

Transaction A calls `em.flush()` after updating a balance. Transaction B under `READ COMMITTED` reads the account.

**Question:** Is B guaranteed to see the newly flushed balance?

**Hint:** No. Flush sends SQL without committing. `READ COMMITTED` must not read A's uncommitted changes.

### Exercise 5 — `@Version` and Lost Updates

A and B both read `Product` version 3. B commits version 4. A attempts to commit a modification from version 3 through its managed entity.

**Question:** Which mechanism detects the conflict?

**Hint:** Optimistic locking via `@Version` and SQL version predicates. It is conceptually independent of the first-level cache and isolation levels.

### Exercise 6 — Write Skew Without Touching the Same Row

Two doctors are on call. A checks two are on call and takes doctor 1 off call. B also checks two are on call and takes doctor 2 off call.

**Question:** Does per-doctor `@Version` guarantee nobody leaves the shift empty?

**Hint:** No. Both transactions update different rows. Cross-row invariants need an appropriate transaction protocol, isolation, or lock.

### Exercise 7 — Merging Detached Client State

A client submits an old `Account` entity containing both `ownerName` and `balance`, intending only to rename the owner. The service merges the entire object into the context.

**Question:** What is the risk?

**Hint:** Stale or unauthorized fields like `balance` can be overwritten. Use a DTO, load the managed entity, and update selectively; consider version/ETag checks.

### Exercise 8 — Bulk Update and Cache

A bulk JPQL UPDATE increases `Account#10` balance. `em.find(Account.class, 10L)` still returns the old value.

**Question:** Which layer should you inspect first?

**Hint:** Check whether the context already manages the entity and understand that bulk updates do not auto-refresh state; use a fresh context, `refresh`, or `clear` intentionally.

### Exercise 9 — Propagation

Method A opens a `READ COMMITTED` transaction and calls method B annotated with `@Transactional(isolation = SERIALIZABLE)` using `REQUIRED` propagation.

**Question:** Is SQL in B guaranteed to use `SERIALIZABLE`?

**Hint:** No. B may join A's existing transaction. Isolation does not automatically upgrade mid-transaction just because an inner method requests another level.

### Exercise 10 — Unique Constraints

Two transactions both SELECT to verify `email` is absent, then both insert. A developer proposes fixing it by calling `entityManager.clear()` before insert.

**Question:** Will this prevent the race condition?

**Hint:** No. `clear` creates neither a constraint nor a predicate lock. You need a DB `UNIQUE` constraint and concurrent insert error handling.

### Exercise 11 — When to Use Pessimistic Locking

Two workers fetch an `inventory` row, check `quantity`, and deduct units in a concurrency-safe operation.

**Question:** Which mechanisms should be considered?

**Hint:** Row locking in the same transaction, optimistic versioning + retry, or atomic conditional SQL UPDATE. Choose based on contention rate, semantics, and database.

### Exercise 12 — Rollback Does Not Restore Java State

After adding to a managed `Account`'s balance, the transaction rolls back due to an FK error on another entity. The debugger still shows the incremented balance.

**Question:** Did the DB rollback fail?

**Hint:** Not necessarily. The Java object still holds the mutated field; DB rollback does not reverse setters. Open a new context to verify committed DB state.

### Exercise 13 — Serializable and Retries

Two `SERIALIZABLE` transactions attempt to modify a business invariant concurrently. One reports a serialization failure.

**Question:** Why is this not necessarily a DB bug?

**Hint:** The DB may abort one transaction so only serializable histories commit. Roll back, open a new transaction, reload data, recompute, and perform bounded idempotent retries.

## 22. Conclusion

To keep these two critical layers of Hibernate and the database clearly separated:

**1. Database isolation** determines which data from concurrent transactions SQL statements observe and which concurrent schedules may commit. `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` give a vocabulary for visibility/anomalies, though actual DB implementations differ.

**2. Persistence context** determines which entity instances Hibernate manages; the identity map can return the exact same Java object without running SQL. Dirty checking and flush translate managed state changes into SQL, yet **do not replace transaction isolation**.

**3. Optimistic/pessimistic locking and constraints** are dedicated mechanisms to detect/block contention or enforce invariants. `@Version` does not equal `SERIALIZABLE`; `UNIQUE` does not equal `READ COMMITTED`; `PESSIMISTIC_WRITE` does not replace all predicate/range constraints.

**4. Context state and database state can diverge.** `refresh`/`clear` control managed state yet never bypass DB snapshots. `flush` sends SQL without committing; `rollback` discards uncommitted DB writes without reverting Java fields.

**5. Transaction boundaries are business decisions.** When you need consistent snapshots, lost-update protection, or cross-row invariants, pick the right combination of isolation, locks, versioning, constraints, and retry policy. Never flip a single annotation or enable a cache hoping it substitutes for concurrency design.

When troubleshooting, ask:

> "Did this read actually send SQL to the database? If so, what transaction isolation/snapshot was that SQL running under? And on writes, what mechanism detects conflicts or enforces the business invariant?"

Answering those three questions separates bugs caused by **Hibernate holding stale entity state** from **concurrent database transaction effects**, guiding you to fix the right layer without making the system unnecessarily complex or slow.

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, `EntityManager`, flush, locks, optimistic versioning, and transaction semantics.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/) — persistence context, first-level cache, flushing, locking, and concurrency for your version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — examples on fetching, managed/detached entities, optimistic/pessimistic locking, and bulk updates.
- [JDBC Connection API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html) — transaction isolation constants and JDBC contracts.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — how PostgreSQL implements `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`.
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, isolation, propagation, and transaction proxies.

> For concurrency problems, run integration tests against the exact DB/dialect/driver you deploy. Isolation levels with identical names yet different implementations, combined with Hibernate's persistence context and caches, can produce behavior very different from reasoning based on Java annotations alone.
