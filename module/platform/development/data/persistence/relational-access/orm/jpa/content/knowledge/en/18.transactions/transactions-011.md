# Distinguishing JPA Guarantees from Database-Provided Isolation Levels

When using Jakarta Persistence (JPA), we usually work with entities and `EntityManager` instead of writing every SQL statement manually. This manages object lifecycles, relationships, queries, and state synchronization, yet **does not mean JPA determines the database's transaction isolation level on its own**.

A piece of Java code may validly modify a single entity:

~~~java
Account account = em.find(Account.class, accountId);
account.withdraw(new BigDecimal("100.00"));
~~~

However, if two requests concurrently read the balance and withdraw money, whether the result is right or wrong still depends on **transaction boundaries, isolation, locking, database constraints, and how the application handles conflicts**. Dirty checking does not automatically turn a balance check into an atomic operation across transactions. `@Version` helps detect one class of conflicts, yet does not automatically protect every invariant spanning multiple records.

This lesson separates two questions:

1. **What does JPA guarantee at the mapping and entity-management layer?**
2. **What do the database and transaction manager guarantee regarding data visibility, interleaving between transactions, and commit outcomes?**

These are two cooperating layers; neither can replace the other.

## 1. Responsibility Map: From Java Objects to Committed Data

~~~text
┌────────────────────────────────────────────────────────────────┐
│ JAVA APPLICATION                                               │
│   Service methods, business rules, DTOs, domain operations     │
└──────────────────────────┬─────────────────────────────────────┘
                           │ calls API
                           ▼
┌────────────────────────────────────────────────────────────────┐
│ JPA / ENTITY MANAGER                                           │
│   - Persistence context, managed identity                      │
│   - Entity mapping and association mapping                     │
│   - Dirty checking, cascade, persist/remove/merge              │
│   - JPQL/Criteria, flush, and certain lock modes               │
└──────────────────────────┬─────────────────────────────────────┘
                           │ SQL / JDBC
                           ▼
┌────────────────────────────────────────────────────────────────┐
│ TRANSACTION MANAGER / CONNECTION                               │
│   - Begin, commit, rollback                                    │
│   - Coordinate resource-local or JTA                           │
│   - Configure isolation per environment/framework              │
└──────────────────────────┬─────────────────────────────────────┘
                           │ transaction requests
                           ▼
┌────────────────────────────────────────────────────────────────┐
│ DATABASE MANAGEMENT SYSTEM                                     │
│   - MVCC or read/write locks                                   │
│   - Isolation, snapshots, lock scheduling, deadlocks           │
│   - UNIQUE, FK, CHECK, PK, NOT NULL                            │
│   - SQL execution, commit/rollback, durability                 │
└────────────────────────────────────────────────────────────────┘
~~~

JPA defines the **persistence programming model** and APIs interacting with transactions, locks, and flushing. The DBMS enforces **isolation and consistency mechanisms when multiple transactions access data concurrently**. Frameworks like Spring or Jakarta EE containers may offer ways to declare transactions and isolation, yet framework features must not be mistaken for the standard JPA contract.

| Concern | Primary Responsible Component |
| --- | --- |
| Is an entity managed? | JPA persistence context |
| Does the same ID in one context return the same managed instance? | JPA identity map |
| Which field maps to which column? | JPA mapping and provider |
| When does dirty state sync to SQL? | JPA flush rules and provider |
| When does a transaction finish? | Transaction manager and database |
| Can another transaction see uncommitted data? | DB isolation |
| Do two SELECTs in one transaction see the same snapshot? | DB isolation and query execution |
| Can two records share the same business key? | Database `UNIQUE` constraint |
| Is an UPDATE with a stale version rejected? | JPA optimistic locking working with SQL/database |
| Do two transactions modifying different rows break a global invariant? | Isolation/locking/constraints and business design |
| Has a read replica caught up immediately after commit? | Replication system, not JPA |

**Do not say "JPA guarantees safe transactions" without specifying which safety property is under consideration.**

## 2. Core Guarantees Provided by JPA

JPA typically provides the following mechanisms:

- **Mapping:** `@Entity`, `@Id`, `@Column`, `@ManyToOne`... describing how entities map to tables and foreign keys.
- **Identity within a persistence context:** for the same managed entity identity, repeated lookups in the same context receive the same managed instance.
- **Entity lifecycle:** new, managed, detached, removed; APIs `persist()`, `merge()`, `remove()`, `detach()`.
- **Dirty checking:** changes to persistent state of managed entities are synchronized according to flush rules.
- **Object querying:** JPQL/Criteria and rules interacting with pending state.
- **Optimistic locking:** `@Version` and corresponding lock modes help detect certain conflicting updates.
- **Pessimistic locking API:** requests database read/write locks through the provider when supported.
- **Transaction participation:** EntityManager can participate in resource-local transactions or JTA/container-managed transactions.

JPA does **not** automatically provide:

- A universal isolation level applied identically across every DBMS.
- A portable way to raise isolation via a standard JPA `@Isolation` annotation.
- Automatic refreshing of all managed entities whenever another transaction commits.
- Immunity to phantoms/write skew when the database runs under weaker isolation.
- Transactions spanning emails, HTTP calls, or message brokers merely because a database transaction is open.
- A guarantee that every SQL statement is sent in exact Java call order.
- Enforcement of every business condition purely from an `if` check on one entity.

To uphold a business invariant, choose the right mechanism at **the right layer**.

## 3. Transactions, ACID, and Isolation

A **transaction** is a group of database operations executed within a begin, commit, or rollback boundary. ACID is commonly used to describe four properties:

| Letter | Name | General Meaning |
| --- | --- | --- |
| A | Atomicity | A transaction's changes confirm together or are undone per DBMS transactional guarantees |
| C | Consistency | The database preserves enforced constraints and rules; the application must still design invariants properly |
| I | Isolation | Controls how other transactions observe and interact with in-flight operations |
| D | Durability | Committed data is preserved per storage system guarantees |

Here, **Consistency does not mean the database inherently knows every business rule**. If a rule states "every shift needs at least one doctor on duty," yet the schema lacks suitable constraints or locking, the database may accept transactions that ultimately violate the rule, especially under isolation weaker than serializable.

Isolation is the focus of this lesson. It answers: when multiple transactions run concurrently, which versions of data are they allowed to see and how far can results deviate from a serial execution schedule?

### Timeline Example

~~~text
Transaction T1                       Transaction T2
----------------------------------   -----------------------------------
BEGIN                                BEGIN
UPDATE accounts SET balance = ...
-- uncommitted change                SELECT balance FROM accounts ...
                                     -- what value might it see?
COMMIT
                                     SELECT balance FROM accounts ...
                                     -- does it still see the prior value?
                                     COMMIT
~~~

The two questions on T2's side depend on **database isolation**, and cannot be answered solely by whether T1 uses `EntityManager` or `JdbcTemplate`.

## 4. Two Ways of Managing Transactions with JPA

Before discussing isolation, determine where the transaction sits.

### 4.1. Resource-Local Transactions

In Java SE or applications managing transactions manually via `EntityManager`:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Account account = em.find(Account.class, accountId);
    account.withdraw(new BigDecimal("100.00"));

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

This code assumes `EntityManagerFactory` is configured as `RESOURCE_LOCAL` and `Account` has `withdraw()`. `EntityTransaction` coordinates that resource's transaction; it **has no standard `setIsolationLevel()` method**.

### 4.2. JTA / Container-Managed Transactions

In Jakarta EE or a suitable JTA configuration, transactions are usually managed by the container/transaction manager:

~~~java
@Transactional
public void withdraw(long accountId, BigDecimal amount) {
    Account account = em.find(Account.class, accountId);
    account.withdraw(amount);
}
~~~

Here `@Transactional` may be `jakarta.transaction.Transactional` or the equivalent framework annotation. Transaction start/end mechanics must be properly configured; **do not manually call `em.getTransaction().begin()` on a JTA-managed EntityManager**.

JTA coordinates boundaries and multi-resource orchestration. However, **JTA does not mean SERIALIZABLE isolation**. Isolation of participating database connections remains a configuration concern of the DBMS, datasource, transaction manager, and provider.

### 4.3. Spring Data JPA and Spring Transactions

In Spring:

~~~java
@org.springframework.transaction.annotation.Transactional
public void transfer(long fromId, long toId, BigDecimal amount) {
    // Load managed entities and update in the same transaction.
}
~~~

Spring offers propagation, read-only, timeout, and isolation attributes depending on the transaction manager. These are **Spring features**, not standard JPA annotations; attributes also have application limits when a method joins an already open transaction.

## 5. Flush and Commit: Two Distinct Milestones

Suppose:

~~~java
tx.begin();

Account account = em.find(Account.class, 10L);
account.withdraw(new BigDecimal("100.00"));

em.flush();
// Not committed yet.

tx.commit();
~~~

JPA may emit `UPDATE` at `flush()`, yet the data still sits **inside an uncommitted transaction**.

~~~text
T0: database has balance=500 committed
T1: JPA object in RAM balance=400
T2: flush -> DB runs UPDATE balance=400 inside transaction A
T3: transaction B reads -> depends on isolation and locks, does not auto-see 400
T4: commit transaction A -> changes confirmed
~~~

| Milestone | JPA Object | SQL / Database | Other Transactions |
| --- | --- | --- | --- |
| After setter | New value in RAM | Might not have executed UPDATE yet | No reason to see new value |
| After flush | Still new value | SQL synced per flush rules inside tx | Usually do not see uncommitted writes |
| After commit | Object keeps assigned value | Changes confirmed | May see depending on isolation/snapshots/caches |
| After rollback | Java object does not auto-reverse setters | Database discards tx changes | See prior committed state per their view |

**Flush does not raise isolation. Commit does not auto-refresh objects living in another persistence context.** Both statements are crucial when reading SQL logs and investigating stale data.

### Providers Can Send SQL Early

`persist()` with `GenerationType.IDENTITY` may need to INSERT early to obtain the key before explicit flush. `FlushModeType.AUTO` can make the provider flush prior to related queries. Yet **SQL running early does not mean the transaction committed** and does not alter DB isolation.

## 6. An Account Model with Version for Practice

We use a simple table:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_account_balance_nonnegative CHECK (balance >= 0)
);
~~~

Entity:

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
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "owner_name", nullable = false, length = 120)
    private String ownerName;

    @Column(name = "balance",
            nullable = false,
            precision = 14,
            scale = 2)
    private BigDecimal balance;

    @Version
    private Long version;

    protected Account() {
    }

    public Account(String ownerName, BigDecimal balance) {
        this.ownerName = Objects.requireNonNull(ownerName);
        this.balance = Objects.requireNonNull(balance);
        if (balance.signum() < 0) {
            throw new IllegalArgumentException("Balance < 0");
        }
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public Long getVersion() {
        return version;
    }

    public void withdraw(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        BigDecimal next = balance.subtract(amount);
        if (next.signum() < 0) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance = next;
    }

    public void deposit(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        balance = balance.add(amount);
    }
}
~~~

Examples use mappings with `@Version` to illustrate protecting a single row. Using `BigDecimal` avoids binary floating-point rounding bugs like `double` for money; a real financial system also needs currency, scale, rounding, business IDs, reconciliation, and a dedicated ledger.

## 7. Concurrency Phenomena to Distinguish

Common terms:

| Phenomenon | Meaning |
| --- | --- |
| **Dirty read** | Reading **uncommitted** changes of another transaction that might later roll back |
| **Non-repeatable read** | Reading the same row twice in a transaction and seeing values change due to another transaction's commit |
| **Phantom read** | Re-running the same query predicate and seeing the matching row set change due to another transaction's commit |
| **Lost update** | One update overwrites another's update without proper conflict handling |
| **Write skew** | Two transactions read a shared overall condition, modify **different rows**, and jointly break an invariant |
| **Serialization anomaly** | A concurrent schedule not equivalent to any valid serial ordering of the transactions |

These are distinct concepts. An isolation level may prevent certain phenomena yet **does not automatically prevent every variant of lost update or write skew**. You must examine exact DBMS behavior and operation patterns.

## 8. Dirty Read: Seeing Uncommitted Data

Suppose initial balance is 500:

~~~text
T1                                      T2
----------------------------------      -----------------------------------
BEGIN                                   BEGIN
UPDATE accounts SET balance=100
WHERE id=10;
-- uncommitted                          SELECT balance FROM accounts
                                        WHERE id=10;
                                        -> If returns 100: dirty read
ROLLBACK
                                        -- T2 acted on 100,
                                        -- even though DB remains 500.
~~~

Dirty reads are very dangerous for business decisions because T2 can act upon a value that **was never committed**.

### Does JPA Prevent Dirty Reads by Default?

You cannot simply say "yes" just because queries go through JPA. **Database isolation** controls visibility of uncommitted data. Many popular DBMSs disallow dirty reads by default, yet that is not an independent guarantee of the persistence context.

If JPA returns an already managed entity, also distinguish **reading an in-RAM value** from whether the database allows dirty reads. A getter returning a managed object's field does not necessarily issue a SELECT.

## 9. Non-Repeatable Read: Same Row, Two Points in Time

Example:

~~~text
T1                                             T2
------------------------------------------     ---------------------------
BEGIN                                          BEGIN
SELECT balance FROM accounts WHERE id=10;
-> 500
                                               UPDATE accounts
                                               SET balance=400 WHERE id=10;
                                               COMMIT
SELECT balance FROM accounts WHERE id=10;
-> Can be 400 under READ COMMITTED
COMMIT
~~~

In databases using standard `READ COMMITTED` isolation, each SELECT sees a fresh committed snapshot as of statement start. Thus two queries on the same row inside one transaction can return different values.

### Yet Calling JPA `find()` Twice May Still Return 500

~~~java
Account first = em.find(Account.class, 10L);
// first.balance = 500

// Another transaction commits balance=400.

Account second = em.find(Account.class, 10L);
System.out.println(first == second); // true in the same context
System.out.println(second.getBalance()); // may still be 500
~~~

This is JPA's **first-level cache / identity map**, not proof the database is using `REPEATABLE READ`. The persistence context reuses the managed instance for the same identity.

To test isolation, make the database actually re-read—via an appropriate query, `refresh()`, or a separate context—while still accounting for transaction snapshots. Never measure isolation using two getters on the same object.

## 10. Phantom Read: Predicate Result Set Changes

Suppose the system manages pending orders.

~~~text
T1                                           T2
----------------------------------------     ------------------------------
BEGIN                                        BEGIN
SELECT COUNT(*) FROM orders
WHERE status='PENDING';
-> 8
                                             INSERT INTO orders(...)
                                             VALUES (...,'PENDING');
                                             COMMIT
SELECT COUNT(*) FROM orders
WHERE status='PENDING';
-> Can be 9
COMMIT
~~~

T1 did not merely re-read *one row* whose value changed: a **new row appeared in the result set**. This is a phantom in the traditional SQL model.

**The persistence context does not lock all future rows that could match a predicate.** T1 managing eight Order entities does not stop T2 from inserting a ninth Order. To protect an invariant across an entire result set, choose isolation/locking/constraints meeting the requirement.

Some DBMSs use MVCC or predicate/range locking to handle queries differently. Never claim `REPEATABLE READ` always allows or always forbids phantoms across every DBMS solely from the isolation level name.

## 11. Lost Update: Two Transactions Editing the Same Row

Account 10 has balance 500. Both T1 and T2 load Account#10 and decide to decrement it:

~~~text
T1                                           T2
----------------------------------------     ------------------------------
BEGIN                                        BEGIN
find Account#10: balance=500, version=7
                                             find Account#10:
                                             balance=500, version=7
withdraw(100) -> balance=400
                                             withdraw(200) -> balance=300
flush/commit
UPDATE ... balance=400, version=8
                                             flush/commit
                                             tries UPDATE with version=7
                                             -> optimistic lock conflict
~~~

Without conflict control, one transaction can overwrite the other's value, causing a **lost update**. Depending on the DBMS, UPDATE form, and isolation, the database may guard certain cases, yet you must not rely on a generic assumption.

### What Does `@Version` Help With?

With:

~~~java
@Version
private Long version;
~~~

the provider can generate a conditional UPDATE:

~~~sql
UPDATE accounts
SET balance = 400.00, version = 8
WHERE id = 10 AND version = 7;
~~~

If no row with `id=10, version=7` remains, the provider knows the entity was loaded from a stale version and can throw `OptimisticLockException` (or a framework-translated equivalent).

**JPA supports optimistic locking, yet the database still executes the UPDATE and decides its outcome.** Errors may surface only at flush or commit, not when calling `withdraw()`.

### Some Things `@Version` Does Not Do

- Does not make entities in other persistence contexts auto-update to the new balance.
- Does not protect multi-row operations when each transaction updates different rows.
- Does not automatically check per-row versions in an ordinary bulk JPQL UPDATE.
- Does not protect data updated by external SQL/JDBC that ignores the version protocol.
- Does not replace constraints like `UNIQUE`, `CHECK`, or `FOREIGN KEY`.

Therefore **optimistic locking is a concurrency-control layer**, not another name for an isolation level.

## 12. Write Skew: When Per-Row `@Version` Is Still Not Enough

Suppose a hospital has two doctors on call: A and B. Business rule: **at least one doctor must always be on call**.

~~~text
doctors
-----------------------
id | on_call | version
A  | true    | 1
B  | true    | 1
~~~

Two transactions:

~~~text
T1                                           T2
----------------------------------------     ------------------------------
Reads A=true and B=true                      Reads A=true and B=true
Sees B still on call, lets A go off          Sees A still on call, lets B go off
UPDATE A: on_call=false                      UPDATE B: on_call=false
COMMIT                                       COMMIT

Final state:
A=false, B=false  --> violates "at least one doctor on call"
~~~

Both transactions update **two different rows**, so `@Version` on A and B does not trigger a direct conflict. Under some snapshot isolation models, both transactions can commit unless additional protection exists; this is write skew.

### Ways to Protect Collective Invariants

Depending on the database and business rules:

1. **SERIALIZABLE isolation** when the DBMS implements true serializability, paired with serialization failure handling/retries.
2. **Locking a shared row** representing the shift before checking and modifying, provided all write paths follow the same locking protocol.
3. **Redesigning constraints or data structures** so the DB enforces the invariant.
4. **Executing a single conditional atomic DB operation** instead of splitting check and write across multiple statements, when expressible in SQL.

This is why claiming "my entities have `@Version` so the system is serializable" is wrong.

## 13. Isolation Levels from an SQL Perspective

SQL defines levels commonly called `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. Names help communication, yet MVCC/locking details and exact semantics **vary across DBMSs**.

| Level | Dirty Read | Non-Repeatable Read | Phantom Read | Notes |
| --- | --- | --- | --- | --- |
| READ UNCOMMITTED | Possible | Possible | Possible | Some DBMSs actually treat it like a higher level |
| READ COMMITTED | Prevented per standard meaning | Possible | Possible | Snapshot usually per statement, DBMS-dependent |
| REPEATABLE READ | Prevented | Prevented per level semantics | Behavior depends on definition/implementation | Do not assume it blocks write skew |
| SERIALIZABLE | Prevented | Prevented | Prevented per serial equivalence | Can block, deadlock, or throw serialization failures |

This is a **phenomena reference table**, not a substitute for specific DBMS documentation. In some DBMSs, `REPEATABLE READ` based on MVCC snapshots hides phantoms during consistent reads yet still permits other anomalies. Other DBMSs use range locks, next-key locks, or specialized mechanisms.

### Stronger Isolation Does Not Mean Transactions Always Succeed

At `SERIALIZABLE`, the database must ensure committed transaction results can be explained by a valid serial order. One way it enforces this is **aborting a transaction** with a serialization error when that guarantee cannot be maintained.

Applications must be prepared for:

~~~text
BEGIN
SELECT ...
UPDATE ...
COMMIT
--> serialization failure
ROLLBACK / retry in a new transaction
~~~

There is no promise that raising isolation allows all concurrent transactions to commit without waiting or retrying.

## 14. What Is MVCC and Why Does It Affect SELECT Results?

**Multi-Version Concurrency Control (MVCC)** is how many databases manage row versions to serve concurrent reads and writes. Rather than forcing every SELECT to block on every UPDATE, the DBMS can let a transaction read a row version matching its snapshot.

Conceptual diagram:

~~~text
Account#10:
    data version V1: balance=500, committed
    data version V2: balance=400, transaction T1 uncommitted
    data version V3: balance=300, if another transaction commits later

Transaction T2 reads a valid snapshot
    -> May see V1 even though T1 already ran UPDATE
    -> Does not necessarily see V2 while T1 is uncommitted
~~~

Here, the **DBMS's internal MVCC version** is not the same thing as JPA's `@Version` field:

- MVCC manages row versions and transaction visibility inside the storage engine.
- `@Version` is an entity attribute mapped by JPA for optimistic locking.
- The two mechanisms can cooperate, yet are neither identical nor using the same algorithm.

For instance, in PostgreSQL, `READ COMMITTED` normally takes a fresh snapshot per statement, while `REPEATABLE READ` uses a transaction-level snapshot; PostgreSQL also provides `SERIALIZABLE` using conflict detection to forbid non-serializable schedules. In MySQL InnoDB, consistent reads and locking reads can behave differently under `REPEATABLE READ`. Therefore when designing, inspect the **DBMS, version, SQL statement type, and read mode** rather than looking only at an isolation string.

## 15. JPA First-Level Cache Is Not DB Isolation

A persistence context manages entity identity:

~~~java
Account a = em.find(Account.class, 10L);
Account b = em.find(Account.class, 10L);

System.out.println(a == b); // true in the same persistence context
~~~

Even if another transaction commits a balance change, `a` and `b` can still point to the same object holding previously loaded state. This is **stale state in the persistence context**, not a statement about SQL isolation.

### Difference Diagram

~~~text
T1 / EntityManager A
  Account#10 in RAM: balance=500
  Initial database:  balance=500

T2 / EntityManager B
  UPDATE Account#10: balance=400
  COMMIT

T1 calls em.find(Account.class, 10) again
  -> may return already managed object, balance still 500
  -> does not necessarily execute a new SELECT
~~~

To pinpoint the cause clearly:

- **Context stale:** an already loaded entity was reused.
- **Snapshot stale:** the database transaction is reading an older snapshot.
- **Other cache stale:** second-level cache, application cache, or replica lag.

Changing `READ COMMITTED` to `SERIALIZABLE` does not make JPA refresh managed objects already held in RAM. Conversely, `em.refresh()` does not raise the transaction's isolation level.

## 16. What Do `refresh()` and `clear()` Do When Data Is Stale?

For a managed entity:

~~~java
Account account = em.find(Account.class, 10L);
em.refresh(account);
~~~

`refresh()` asks the provider to reload the entity's persistent state from the database. However:

1. Read values remain subject to the current transaction's isolation and snapshot.
2. Unflushed changes on the object may be overwritten.
3. The provider may issue a SELECT and handle appropriate caches/locks.
4. Do not call refresh on a detached entity as if it were managed.

`clear()`:

~~~java
em.clear();
~~~

detaches all managed entities from the persistence context. Afterwards `find()` can load a fresh object, yet transaction isolation and other caches can still affect results.

**Never use `clear()` as an isolation-changing operation.** It neither alters connection isolation levels nor undoes flushed SQL.

### Transaction-Wide Read Scope

If a transaction uses a long-lived snapshot, calling clear and finding again inside the same transaction can **still read the version from that old snapshot**. Starting a fresh view sometimes requires a new transaction, not merely a new context.

## 17. JPA Flush Mode Is Not an Isolation Level

JPA allows:

~~~java
em.setFlushMode(FlushModeType.AUTO);
// or:
em.setFlushMode(FlushModeType.COMMIT);
~~~

Requires importing `jakarta.persistence.FlushModeType`. Meaning:

- **AUTO:** the provider ensures pending changes that might affect a query are reflected per JPA rules; it may flush before queries.
- **COMMIT:** the provider may defer synchronization until commit; the effect of pending changes on query results prior to commit may differ from AUTO.

These settings tune **when JPA synchronizes its own persistence context state**, not **what other transactions can see**.

| Aspect | Flush Mode | Isolation Level |
| --- | --- | --- |
| Responsible layer | JPA provider | DBMS / connection / transaction manager |
| Question | Must queries see this context's pending changes? | How do concurrent transactions see data and conflict? |
| Examples | AUTO, COMMIT | READ COMMITTED, REPEATABLE READ, SERIALIZABLE |
| Controls commit? | No | Does not replace transaction begin/commit |
| Prevents dirty reads? | No | Depends on isolation level |
| Prevents write skew? | No | Requires suitable isolation/constraints/locking |

A classic mistake is switching flush mode to COMMIT thinking it makes the database "read committed data"; in truth, **those are two different concepts sharing the word commit at different layers**.

## 18. What Is Optimistic Locking in the JPA Contract?

JPA offers optimistic locking via `@Version` and lock modes such as `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT`.

~~~java
Account account = em.find(Account.class, 10L);
account.withdraw(new BigDecimal("100.00"));
// JPA uses @Version when writing relevant changes.
~~~

The provider checks whether the loaded version still matches on UPDATE/DELETE. If not, the transaction can fail due to conflict.

### Requesting Version Verification Without Immediate Edits

~~~java
Account account = em.find(
        Account.class,
        10L,
        LockModeType.OPTIMISTIC);
~~~

Or:

~~~java
em.lock(account, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

`OPTIMISTIC_FORCE_INCREMENT` requests incrementing the version per locking rules, useful for coordinating aggregate changes when edits to child parts do not automatically bump the root version as business rules require.

**The exact moment version is checked or incremented may be at flush/commit depending on the provider.** Do not assume `em.lock(..., OPTIMISTIC)` always issues a SELECT/UPDATE immediately.

### Versioning Is a Cooperative Protocol

If another system runs:

~~~sql
UPDATE accounts SET balance = 300 WHERE id = 10;
~~~

without honoring JPA's version mechanism, optimistic locking guarantees can break. Write paths must jointly obey the version check/increment convention or be protected another way.

## 19. Pessimistic Locking: JPA Requests the Lock, Database Enforces It

When needing to prevent other transactions from modifying a row during a read–modify–write window, JPA supports:

~~~java
Account account = em.find(
        Account.class,
        accountId,
        LockModeType.PESSIMISTIC_WRITE);
~~~

This operation requires an active transaction and provider/DBMS support for the requested locking semantics. On some DBMSs, the SQL may resemble:

~~~sql
SELECT *
FROM accounts
WHERE id = ?
FOR UPDATE;
~~~

`SELECT ... FOR UPDATE` is only **an illustrative implementation**, not mandatory SQL across every JPA provider.

### Pessimistic Read and Write

| Lock Mode | Typical Intent | Note |
| --- | --- | --- |
| `PESSIMISTIC_READ` | Protect reads from certain concurrent changes | May escalate to a stronger lock depending on DBMS |
| `PESSIMISTIC_WRITE` | Lock in preparation for updates | Can block other transactions seeking locks/writes |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock plus version increment on versioned entities per rules | Not the default choice for every read |
| `OPTIMISTIC` | Check version instead of holding long row locks | Detects conflicts at verification phase |

Pessimistic locks are usually held until transaction end per DBMS semantics. They can cause **blocking**, timeouts, deadlocks, or lower throughput. Scope locks carefully and keep transactions short.

### Locking One Row Does Not Protect Every Set of Rows

If an invariant is "total pending orders must not exceed 100," `PESSIMISTIC_WRITE` on **one specific order** does not stop another transaction from INSERTing a new order. Protecting a collective condition requires locking a meaningful shared resource or using appropriate isolation/constraints.

## 20. Lock Scope, Timeouts, and Portability Limits

JPA provides hints and lock scopes to tune locking in certain cases, yet enforcement depends on the provider/DBMS. Example:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout", 3000
);

Account account = em.find(
    Account.class,
    accountId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
~~~

The example uses `java.util.Map` and `Map.of()` (Java 9+). The timeout hint here is in milliseconds per JPA convention; **providers may not fully support it or the database may lack the corresponding mechanism**, so do not treat it as an exact 3-second SLA across all stacks.

Consequences to consider:

- `LockTimeoutException` may occur if only the statement is affected in defined cases.
- `PessimisticLockException` may appear when a lock failure forces transaction rollback.
- Databases may raise deadlock/serialization exceptions wrapped or translated by the provider/framework.
- A read or write lock on an entity does not mean every row in related tables or associations is locked.
- Options like NOWAIT/SKIP LOCKED or `SELECT FOR UPDATE` specifics are DBMS/provider features, not guaranteed portable.

When catching a lock error, check **whether the transaction is still usable or already rollback-only** before attempting further operations. Never keep writing inside a transaction rejected by the DB.

## 21. Distinguishing `@Version`, Row Locks, and SERIALIZABLE Isolation

Three techniques solve different classes of problems:

| Technique | Mechanism | Good Fit | Does Not Guarantee by Itself |
| --- | --- | --- | --- |
| `@Version` optimistic locking | Compares version on update | Low contention, editing one entity/aggregate with clear version discipline | Invariants across rows without shared version; bulk/native writes bypassing protocol |
| `PESSIMISTIC_WRITE` | Requests DB-level lock | High write contention needing exclusive row modification while tx runs | Unlocked predicates/ranges; write paths not participating in locking protocol |
| `SERIALIZABLE` isolation | Only commits schedules equivalent to serial execution per DBMS | Invariants needing serial semantics; may span multiple queries/rows | Transactions covering systems outside the DB; eliminating need for retries |
| UNIQUE/FK/CHECK | Database enforces valid state | Data must stay valid regardless of writer | Invariants not expressible as simple constraints |

In many applications, you need a **combination**:

- Mandatory database constraints.
- `@Version` for ordinary concurrent updates.
- Transaction-scoped locks or SERIALIZABLE for operations a single row version cannot protect.
- Retry policies, idempotency, and conflict responses.

No single JPA annotation replaces all of these pieces.

## 22. JPA Does Not Standardize Setting Transaction Isolation Levels

In JDBC, `Connection` has the API:

~~~java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED);
~~~

This is a **JDBC API**, not a standard JPA `EntityManager.setIsolation(...)`. In applications managing transactions with connection pools and frameworks, setting isolation properly usually happens **before a transaction starts** or through the datasource/transaction manager per infrastructure conventions.

### Spring Example

Spring provides:

~~~java
@org.springframework.transaction.annotation.Transactional(
    isolation = org.springframework.transaction.annotation
        .Isolation.SERIALIZABLE)
public void performCriticalOperation() {
    // Use JPA inside a Spring-managed transaction.
}
~~~

This configuration is **Spring-specific**. The isolation attribute may only apply when creating a new physical transaction; if the method joins an existing transaction under default propagation, actual isolation may remain that of the already opened transaction. Transaction manager config, proxy/self-invocation, and database driver behavior also matter.

### Jakarta EE / JTA Example

`jakarta.transaction.Transactional` has no `isolation` attribute matching Spring's annotation. If a specific isolation level is needed, configure the datasource, transaction manager, database, or environment-supported APIs.

### Avoid Tweaking Raw Connections Outside Management Mechanisms

In JPA applications with connection pools:

~~~java
Connection conn = ...; // Managed by pool/framework.
conn.setTransactionIsolation(...);
~~~

never arbitrarily change isolation mid-transaction or neglect resetting connection state when returning to the pool. Many stacks reset connections automatically, yet applications must respect the pool/transaction manager's contract. Unwrapping raw connections from EntityManager just to tweak isolation is non-portable and can break framework resource management.

## 23. Default Isolation Does Not Come from JPA

A common misconception is "JPA defaults to READ COMMITTED" or "Hibernate defaults to REPEATABLE READ." More accurately:

**JPA does not define a universal default isolation level for all applications.** The actual value usually comes from the database, datasource, JDBC driver/connection pool, or transaction manager/framework.

Environments can differ:

- PostgreSQL commonly uses `READ COMMITTED` as its default isolation.
- MySQL InnoDB commonly uses `REPEATABLE READ` as its default.
- An application may configure its pool or transaction manager to use a different level.
- An individual transaction may be escalated to `SERIALIZABLE` for a critical use case.

These examples only illustrate **differences among common DBMSs**, not that you can deduce current isolation solely from a datasource name. Inspect the configuration and documentation of your running DBMS/driver.

### How to Verify

Depending on the DBMS, run a SQL command inspecting transaction/session isolation or query connection metadata. PostgreSQL example:

~~~sql
SHOW transaction_isolation;
~~~

This is PostgreSQL syntax. On other DBMSs, use the corresponding command. Verify **on the actual connection/transaction used by the application**, not merely manually inside a SQL client with different session settings.

## 24. JDBC Transaction Isolation vs JPA Flush Mode in One Example

Suppose a service does:

~~~java
em.setFlushMode(FlushModeType.AUTO);

tx.begin();
Account a = em.find(Account.class, 10L);
a.withdraw(new BigDecimal("100.00"));

long total = em.createQuery(
        "SELECT COUNT(x) FROM Account x",
        Long.class)
    .getSingleResult();

tx.commit();
~~~

At the query, the provider decides whether to flush pending changes per `AUTO` so JPA results obey specification rules. Yet when another request reads Account#10's balance, whether it sees 400 before commit still depends on **DB isolation**.

Two independent control axes:

~~~text
JPA's AUTO/COMMIT
    -> Affects SQL synchronization timing inside T1.

DB's READ COMMITTED/REPEATABLE READ/SERIALIZABLE
    -> Affects how T2 views T1's data and what conflicts occur.
~~~

Never use one setting to infer the other.

## 25. Bulk JPQL UPDATE/DELETE Bypasses Managed Entity State

Suppose:

~~~java
Account account = em.find(Account.class, 10L);
BigDecimal before = account.getBalance();

int count = em.createQuery(
        "UPDATE Account a "
      + "SET a.balance = :balance "
      + "WHERE a.id = :id")
    .setParameter("balance", new BigDecimal("300.00"))
    .setParameter("id", 10L)
    .executeUpdate();
~~~

Bulk JPQL updates operate directly on the database via the query, without updating fields of **individual managed Account instances** the way calling setters and dirty checking does. After `executeUpdate()`:

~~~java
System.out.println(account.getBalance());
// May still print 'before'.
~~~

Even `@Version` is not automatically applied the way single-entity updates do: bulk DML follows its own rules and normally does not check/increment versions per managed entity.

### An Intentional Coordination Pattern

~~~java
em.flush(); // Sync pending managed changes before bulk.

em.createQuery(
        "UPDATE Account a "
      + "SET a.balance = :newBalance "
      + "WHERE a.id = :id")
    .setParameter("newBalance", new BigDecimal("300.00"))
    .setParameter("id", 10L)
    .executeUpdate();

em.clear(); // Clear potentially stale managed state.
~~~

The snippet above only illustrates persistence context boundaries, **not recommending bulk updates for modifying real account balances**; financial domains need atomicity, concurrency checks, and proper auditing. `clear()` detaches the entire context, making it unsuitable if dirty entities remain unhandled or code needs to keep using old managed references.

With bulk SQL, isolation is still enforced by the DBMS; clearing the context **does not raise isolation** and does not solve write skew.

## 26. Business Check Before INSERT Does Not Replace UNIQUE Constraints

A common pattern:

~~~java
boolean exists = em.createQuery(
        "SELECT COUNT(u) FROM UserAccount u "
      + "WHERE u.email = :email",
        Long.class)
    .setParameter("email", email)
    .getSingleResult() > 0;

if (!exists) {
    em.persist(new UserAccount(email));
}
~~~

Two transactions can both read "email does not exist" and then both INSERT.

~~~text
T1                                      T2
--------------------------------        --------------------------------
COUNT(email) = 0                        COUNT(email) = 0
persist(User(email=x))                  persist(User(email=x))
INSERT email=x                          INSERT email=x
                    UNIQUE(email)
           One transaction will conflict
~~~

**A pre-check JPA query does not guarantee uniqueness under concurrent execution.** Add:

~~~sql
ALTER TABLE user_accounts
ADD CONSTRAINT uq_user_account_email UNIQUE(email);
~~~

Database constraints protect every write path—JPA, JDBC, migrations, or other services. Applications should translate constraint errors into suitable responses or design DBMS-appropriate idempotent inserts when use cases require.

Trying to prevent a "check-then-insert" race using a transaction alone is insufficient if isolation/locking does not guard the "does not exist" condition. Predicate locking or SERIALIZABLE can help, yet a UNIQUE constraint remains the most direct and explicit protection for a business key.

## 27. Foreign Keys and CHECK Constraints Are Not JPA Isolation Features Either

JPA allows metadata:

~~~java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Yet actual enforcement of `FOREIGN KEY(customer_id) REFERENCES customers(id)` depends on the database schema.

Similarly:

~~~sql
CHECK (balance >= 0)
~~~

protects simple invariants even when a write path bypasses the entity's `withdraw()` method.

Distinguish:

- **Business validation in Java:** early feedback, clear error explanations, constructing valid app state.
- **Constraints in DB:** final line of defense across all transactions and write paths.
- **Isolation:** governs how concurrent transactions interact with each other.

A single-row CHECK constraint can block negative balances, yet cannot automatically guarantee a multi-row sum or cross-table invariant. Complex invariants require transaction/locking design or additional schema structures.

## 28. Updating the Owning Side Correctly Does Not Solve All Contention

Suppose:

~~~java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
~~~

In a bidirectional relationship, the field holding the FK is the owning side; the `mappedBy` collection on `Department` is the inverse side. For JPA to persist the link, update the owning side:

~~~java
employee.setDepartment(newDepartment);
~~~

However, if two transactions concurrently move the same Employee to two different Departments, **proper ownership mapping does not prevent lost updates**. You still need versioning/locking or business rules.

Separating concerns:

1. **Mapping:** which FK column must change?
2. **Persistence context:** is the entity managed and dirty?
3. **Transaction:** did SQL flush/commit?
4. **Isolation/concurrency:** is another transaction editing the same FK or invariant concurrently?
5. **Constraints:** are FK/UNIQUE/NOT NULL enforced by the database?

Never confuse "FK did not update because only inverse side was edited" with "two transactions raced on the same FK."

## 29. Isolation and Caches Outside the Persistence Context

Even after a transaction commits successfully, another API might still read stale data because:

- A managed entity in a long-lived persistence context is stale.
- The provider's second-level cache/query cache was not invalidated as expected.
- An application cache or HTTP cache holds old results.
- A read replica has replication lag.
- A read transaction holds a pre-commit snapshot.

These causes belong to **different layers**, and none are wholly solved by a `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` statement.

### Read-Your-Writes

Inside the same transaction and appropriate connection, a transaction usually reads its own executed changes per DBMS semantics. Still, JPA apps must remember pending state:

- If only setters ran, data may exist solely in RAM.
- JPQL under `AUTO` can reflect pending changes.
- Native SQL/JDBC on a separate connection will not necessarily see unflushed pending SQL or uncommitted writes.
- A subsequent request reading a **replica** may not see a fresh commit immediately under asynchronous replication.

To guarantee users "write then immediately read back" in a replicated architecture, design a **read routing/consistency policy**, not just primary database isolation.

## 30. Designing a Money Transfer Between Two Accounts

With an `Account` model having balance and version, a service can update both entities in one transaction:

~~~java
public void transfer(
        EntityManager em,
        long fromId,
        long toId,
        BigDecimal amount) {

    if (fromId == toId) {
        throw new IllegalArgumentException(
                "Both accounts must be different");
    }

    Account from = em.find(Account.class, fromId);
    Account to = em.find(Account.class, toId);

    if (from == null || to == null) {
        throw new IllegalArgumentException(
                "Account not found");
    }

    from.withdraw(amount);
    to.deposit(amount);
}
~~~

This snippet **must be called inside a transaction** managing both entities; it does not begin/commit itself. When the transaction commits cleanly, JPA synchronizes both changes per flush rules.

### Remaining Design Questions

1. If two transfers concurrently debit one account, do you use `@Version` or pessimistic locking?
2. When an optimistic conflict occurs, does the entire transaction roll back?
3. If using retries, is the request guaranteed to execute **once per intent** without double-transferring?
4. Is a ledger/audit record written atomically inside the same boundary?
5. Can transfers span two databases or services outside one transaction's scope?
6. Should locks be ordered by ID to reduce deadlocks?

In real payment systems, directly mutating a balance column is insufficient for auditing; normally you need a ledger, idempotency keys, transaction statuses, and reconciliation. This example only illustrates **JPA boundaries and database concurrency guarantees**.

### Business Rule Boundary Check

`withdraw()` checks balance on the managed object. If that object was loaded from stale state, the check could pass on an outdated balance. `@Version` helps reject certain conflicting writes, yet the application must handle failed transactions properly rather than ignoring exceptions.

## 31. Write Skew in Transfers or Aggregate Limits

Suppose two accounts belong to one group with the rule:

~~~text
Total group balance must always be >= 100.
~~~

Initial state:

~~~text
Account A: 100
Account B: 100
Total = 200
~~~

T1 reads both accounts and withdraws 80 from A, expecting a remaining total of 120. T2 reads the same snapshot and withdraws 80 from B, expecting a remaining total of 120.

~~~text
T1: SELECT A+B = 200        T2: SELECT A+B = 200
T1: UPDATE A = 20           T2: UPDATE B = 20
T1: COMMIT                  T2: COMMIT
Result: A+B = 40  --> violates minimum 100 limit
~~~

Each transaction updates a different row. Per-row `@Version` on `Account` does not detect a conflict. This is a multi-row invariant that can break under snapshot isolation without suitable protection.

### How to Handle

- Lock a shared **group row** before summing and updating, provided all competing operations lock that exact row.
- Use `SERIALIZABLE` and retry rejected transactions.
- Move the invariant to a model with a summary row/constraint and atomic update operations if business logic allows.

This is a **transaction isolation and data design** problem, not solved by calling `em.flush()` earlier.

## 32. Transaction Propagation Is Not Isolation

In Spring, attributes like `Propagation.REQUIRED`, `REQUIRES_NEW`, or `NESTED` govern **how a method joins or creates a transaction**. Meanwhile, `Isolation.READ_COMMITTED` and `Isolation.SERIALIZABLE` govern **how isolated a transaction is from other transactions**.

| Attribute | Question |
| --- | --- |
| Propagation | Does this method share the caller's transaction or open a new one? |
| Isolation | Under what rules does the transaction see/conflict with other transactions? |
| Timeout | How long may the transaction run per infrastructure? |
| Read-only | Hint/setting for read paths and optimizations depending on framework/DB |
| Rollback rules | Which exceptions cause the transaction to be marked for rollback? |

Example:

~~~java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    isolation = Isolation.READ_COMMITTED)
public void writeAuditRecord(...) {
    // ...
}
~~~

This is Spring syntax requiring Spring's annotation and enums. `REQUIRES_NEW` typically opens a separate physical transaction and suspends the outer one when supported by the transaction manager, though this can cause the audit record to commit **before** the outer business operation rolls back. Whether that is intentional or a severe bug depends on requirements.

Do not infer from propagation that isolation became stronger; the two attributes are independent.

### Self-Invocation in Spring

In normal proxy-based transactions, a method on the same object directly calling a `@Transactional` method may **bypass the transaction proxy**, causing expected isolation or propagation settings not to apply. When investigating, verify a transaction was actually created rather than just reading the annotation in source code.

## 33. Read-Only Transactions Do Not Define Isolation Either

Example:

~~~java
@Transactional(readOnly = true)
public AccountView getAccount(long id) {
    // Read data and return DTO.
}
~~~

In Spring, `readOnly = true` may influence flush mode, connection flags, or optimization hints depending on transaction manager/provider. **It is not a JPA guarantee that every write is rejected by the database**, and it does not mean `REPEATABLE READ` or `SERIALIZABLE`.

A read-only query can still encounter stale data, phantoms, or non-repeatable reads depending on isolation. If a report needs a consistent snapshot across multiple SELECTs, pick the appropriate transaction/isolation rather than merely marking read-only.

## 34. Transactions Do Not Automatically Cover Email, HTTP, and Non-DB Systems

Suppose:

~~~java
@Transactional
public void approveOrder(long orderId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
    order.approve();
    emailClient.sendOrderApproved(orderId);
}
~~~

If sending the email succeeds and then the database transaction rolls back, the user can receive a confirmation email for an **uncommitted** order. A JPA transaction does not undo already sent emails.

If an application spans multiple services/databases:

- One DB transaction does not automatically cover all external resources.
- JTA can coordinate multiple XA-compatible resources when configured; that **does not make every resource's isolation SERIALIZABLE**.
- Standard HTTP APIs do not automatically join JTA 2PC.
- For event publishing, use **transactional outbox** or post-commit/idempotent-consumer mechanisms.
- For workflows spanning services, sagas/compensation may be needed rather than one long transaction.

### Outbox Illustration

~~~text
BEGIN DATABASE TRANSACTION
  UPDATE orders SET status='APPROVED' WHERE id=...
  INSERT INTO outbox_events(...) VALUES (...)
COMMIT

Separate process:
  reads committed outbox event
  sends message
  records delivered status / idempotent retry
~~~

This approach ensures order status and event-sending intent commit atomically **inside one database**, though message delivery still needs retry and idempotency design. This goes beyond JPA isolation, yet is essential so you do not overstate what `@Transactional` guarantees.

## 35. Serializable Transactions Can Still Require Retries

One strategy when complex invariants cannot be protected by unique constraints or per-entity optimistic versions alone is using `SERIALIZABLE` transactions.

Pseudo-flow:

~~~text
attempt 1:
    begin SERIALIZABLE
    read record set
    check invariant
    update
    commit
    -> possible serialization failure

attempt 2 (new transaction):
    begin SERIALIZABLE
    re-read fresh data
    re-check invariant
    update
    commit
~~~

**Retries must repeat the entire read–check–write logic in a fresh transaction**, not merely re-run an UPDATE statement after the context is already stale.

### Retry Considerations

1. Retry only errors classified as retryable, such as serialization conflicts/deadlocks per stack contract.
2. Use a fresh transaction/persistence context; never reuse a rolled-back transaction.
3. Bound retry attempts and apply suitable backoff/jitter under heavy load.
4. Ensure operations are idempotent or use idempotency keys if external side effects exist.
5. Never emit irreversible email/HTTP events mid-attempt.
6. Verify final outcome and business conditions on the fresh snapshot.

For critical requests, a conflict failure may be returned to the client for user re-confirmation instead of blindly retrying until it wins at all costs.

## 36. A Two-EntityManager Experiment

To understand isolation, use **two separate EntityManagers and two separate transactions**, not just two variables pointing to the same managed entity.

Suppose the database already contains Account#10 with balance 500.

### Transaction T1 Updates Without Committing Yet

~~~java
EntityManager em1 = emf.createEntityManager();
EntityTransaction tx1 = em1.getTransaction();

tx1.begin();
Account a1 = em1.find(Account.class, 10L);
a1.withdraw(new BigDecimal("100.00"));
em1.flush();

// At this moment T1 may have UPDATEd balance=400,
// yet the transaction has not committed.
~~~

### Transaction T2 Reads in Its Own Context

~~~java
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

tx2.begin();
Account a2 = em2.find(Account.class, 10L);
System.out.println(a2.getBalance());
// Value or lock wait depends on isolation and DBMS.
~~~

### Finishing in the Desired Order

~~~java
try {
    tx2.commit();
    tx1.commit();
} finally {
    if (tx2.isActive()) tx2.rollback();
    if (tx1.isActive()) tx1.rollback();
    em2.close();
    em1.close();
}
~~~

The snippets above illustrate operations by milestone assuming no setup exceptions. In real tests, wrap the entire begin/find/flush/commit sequence in `try/catch/finally` to roll back and close both contexts on error.

**Do not conclude from a single run that every DBMS produces the exact same result.** Some DBMSs let T2 read an older committed version, some block SELECT on a lock, or statement/snapshot timings differ; verify your actual isolation.

### A More Accurate Non-Repeatable Read Experiment

To observe actual SQL values, after T2 has read and while T2 stays open:

1. T1 modifies the balance, flushes, and commits.
2. Inside T2, execute an **actual fresh SQL query** or `refresh(a2)` per transaction semantics.
3. Record the value read and compare with the first read.
4. Repeat the experiment across different isolation levels on your DBMS.

Merely calling `em2.find(Account.class, 10L)` a second time can return the managed instance without re-SELECTing, making it an unreliable isolation test.

## 37. Testing Concurrency Guarantees with Two Real Transactions

A unit test mocking `EntityManager.find()` produces no real DB locks, MVCC snapshots, or constraint violations. For concurrency/isolation, you need **integration tests** running against a DBMS close enough to production.

Items to verify:

- Does the test datasource have the same isolation as production?
- Do the two worker/test threads truly use **two separate connections/transactions**?
- Does the connection pool have enough connections for concurrent tests?
- Is an EntityManager shared across threads? **Never share an EntityManager across threads**, as it is not designed for concurrent use.
- Does the test clearly verify commit/rollback boundaries?
- Is data inspected in a fresh context rather than via getters on stale entities?
- Which error is mapped to conflict, and can the transaction continue?

### Defining Scenarios Instead of Relying on Sleep

With two threads, use `CountDownLatch` or `CyclicBarrier` in the test harness to coordinate milestones:

~~~text
T1 finishes read ─┐
                  ├─ Barrier: both have read
T2 finishes read ─┘

T1 updates       ─┐
                  ├─ Let both attempt flush/commit
T2 updates       ─┘
~~~

Lock experiments may need timeouts and cancellation to avoid hanging tests in infinite deadlocks. Never use arbitrary `Thread.sleep()` calls assuming the scheduler always interleaves in the intended order.

### Tests Should Assert Final Invariants

For balances:

- No negative balances if prohibited by domain.
- No lost updates when two transactions withdraw concurrently.
- Conflicts roll back and return appropriate error notifications.

For doctor schedules:

- After every transaction commits, at least one doctor remains on call.
- If a transaction is rejected due to serializable conflict, the app rolls back and follows a clear retry strategy.

The goal is **guaranteeing final state**, not asserting a single exact SQL log sequence.

## 38. Common Mistakes When Confusing JPA with DB Isolation

| Wrong Assumption | Why Wrong? | Accurate Understanding |
| --- | --- | --- |
| "JPA uses SERIALIZABLE automatically." | JPA does not standardize a universal default isolation | Isolation comes from DB/datasource/transaction manager |
| "Having `@Transactional` means no race conditions." | Transaction boundaries do not pick strong enough isolation by themselves | Identify anomalies and use constraints/locks/isolation |
| "`em.flush()` means other transactions see the data." | Flush is uncommitted | Visibility depends on isolation and commit |
| "`@Version` prevents every concurrency bug." | Does not protect multi-row invariants or bulk/native writes | Add locking/serializable/constraints |
| "Calling `find()` twice returning the same price proves REPEATABLE READ." | JPA has an identity map | Must execute real SQL reads to test isolation |
| "`refresh()` always fetches the absolute latest version." | Refresh remains subject to snapshots/isolation | Account for current transaction and caches |
| "Switching flush mode to COMMIT raises isolation." | Flush mode and isolation sit at different layers | Configure isolation in transaction infrastructure |
| "DB uses MVCC so write skew cannot happen." | Snapshot isolation can allow write skew | Use serializable or other invariant guards |
| "SELECT then INSERT is enough to prevent duplicates." | Two transactions both SELECT missing | UNIQUE constraint and conflict handling |
| "`PESSIMISTIC_WRITE` on one row locks the whole query set." | Row locks do not auto-lock arbitrary predicates/ranges | Lock shared resources or use suitable isolation |
| "JTA means every resource is serializable." | JTA coordinates transactions; it does not change resource isolation | Configure databases and XA separately |
| "Read-only transactions have a stable snapshot." | Read-only does not auto-select REPEATABLE READ | Pick isolation if consistent reporting is required |
| "Once committed, every replica has the new data." | Replication can be asynchronous | Design read routing/consistency policies |
| "A DB transaction rolls back already sent emails." | Email does not participate in the transaction | Outbox/idempotency/compensation |
| "Serialization errors can be retried in the same old transaction." | Transaction already failed and state can be stale | Roll back, open new context, re-run entire unit of work |

## 39. Process for Selecting the Right Guarantees for a Business Operation

When designing a write operation, follow this sequence:

1. **State invariants clearly:** e.g., "unique email," "non-negative balance," "only one person holds slot," "total limit not exceeded."
2. **Identify data scope:** one column/row, multiple rows in a table, multiple tables, or multiple services?
3. **Identify competing transactions:** two users registering, editing, withdrawing, or creating records simultaneously?
4. **Analyze possible anomalies:** dirty/non-repeatable/phantom reads, lost updates, write skew, check-then-act races.
5. **Add database constraints where expressible:** PK, UNIQUE, FK, CHECK, and DB-specific constraints.
6. **Choose entity strategy:** JPA managed entities, `@Version`, owning side/cascade, bulk JPQL, or native SQL?
7. **Choose isolation and locking:** use just enough; do not escalate the whole system to serializable if only one use case needs it.
8. **Ensure transaction boundaries:** start before read–check–write, commit when done; avoid calling slow services mid-transaction.
9. **Define conflict handling:** rollback, controlled retry, or returning a message asking the user to try again.
10. **Check caches/replicas:** if read-after-write is required, specify where reads go.
11. **Test two or more transactions on a real DBMS:** assert final invariants and failure paths.
12. **Monitor production:** lock wait times, deadlocks, serialization failures, optimistic lock conflicts, transaction timeouts, and retry rates.

A useful guiding question throughout: **"What mechanism actually prevents an invalid interleaving of two transactions?"** If the answer is only "because Java code checked beforehand," re-examine the design.

## 40. Applied Exercises

### Exercise 1 — Dirty Read and Flush

T1 loads Account#10, decreases its balance, calls `em.flush()`, yet has not committed. T2 queries using another EntityManager. Must T2 see the new balance?

**Hint:** No. Flush does not commit; DB isolation/locks determine what T2 can read.

### Exercise 2 — Two `find()` Calls

Inside the same EntityManager, T1 calls `em.find(Account.class, 10L)` twice and sees the same balance both times. Can you conclude the database is in `REPEATABLE READ`?

**Hint:** No. The first-level cache can return the same managed instance without sending a new SELECT.

### Exercise 3 — Lost Update

Two requests both load Account#10 at version 5 and edit the balance. What does `@Version` help detect?

**Hint:** A write based on a stale version can be rejected; the application must roll back and handle the conflict.

### Exercise 4 — Write Skew

Two doctors A and B are both on call. Each request sees the other is still on call and takes one off duty. Why might separate `@Version` fields on each Doctor be insufficient?

**Hint:** The two transactions edit different rows, so they do not conflict on the same version; collective invariant protection is needed.

### Exercise 5 — Check Email Then Insert

Two transactions both run `SELECT COUNT(email)` and both get 0. What prevents the database from holding two users with the same email after commit?

**Hint:** A UNIQUE constraint on email; handle conflict when one insert fails.

### Exercise 6 — Setting Isolation in JPA

Can you call `em.setIsolationLevel(SERIALIZABLE)` using standard JPA APIs?

**Hint:** No. Use database/datasource/transaction manager configuration or appropriate framework APIs.

### Exercise 7 — Spring Isolation

A Spring method declares `@Transactional(isolation = SERIALIZABLE)` yet is invoked while a `READ COMMITTED` transaction is already open. Is the current transaction guaranteed to escalate isolation?

**Hint:** No. With propagation joining an existing transaction, the requested isolation may not start a new transaction; check transaction manager behavior and validation settings.

### Exercise 8 — Read-Only

A report uses `@Transactional(readOnly = true)` and runs two COUNT queries in the same transaction. Are phantoms automatically prevented?

**Hint:** No. Read-only does not automatically pick strong enough isolation.

### Exercise 9 — Bulk Update

A JPQL bulk UPDATE changes balances in the DB, yet a managed Account object still shows the old value. Does setting SERIALIZABLE isolation make the object update itself?

**Hint:** No. Bulk DML does not auto-update managed state; use refresh/clear or a fresh context as needed.

### Exercise 10 — Locking One Row

You lock Account#10 with `PESSIMISTIC_WRITE` before updating. Does that stop another request from INSERTing an Order row with status PENDING into the Orders table?

**Hint:** Not automatically. A row lock on Account does not lock arbitrary predicates on other tables.

### Exercise 11 — SERIALIZABLE Conflict

A transaction at SERIALIZABLE fails at commit due to a serialization anomaly. Should you call `em.flush()` again inside the failed transaction keeping the old objects?

**Hint:** No. Roll back, open a new transaction/context, and rerun read–check–write if safe to retry.

### Exercise 12 — Read Replica

A service updates Account#10 on the primary and commits, yet a GET request reading a replica still sees the old value. Can `em.refresh()` on the replica fix this?

**Hint:** Not guaranteed. Replication lag and read routing are architectural issues outside persistence contexts and primary isolation.

### Exercise 13 — Transactions and Email

An application fails to commit after sending an "order approved" email. Can a single database transaction automatically roll back the email?

**Hint:** No. Consider outbox, post-commit sending, idempotency, and suitable distributed mechanisms.

### Exercise 14 — Protecting a Multi-Row Invariant

Two accounts belong to a group with a minimum total balance rule of 100. Two transactions both read total 200 and each withdraws 80 from different accounts. Is a per-row `CHECK(balance >= 0)` constraint sufficient?

**Hint:** No. Protect the aggregate invariant via serializable isolation, a shared lock, or a data model with appropriate aggregate constraints/atomic updates.

## Conclusion

**JPA and database isolation solve two different layers of problems.** JPA manages entities, persistence contexts, dirty checking, flushing, lifecycles, mappings, and optimistic/pessimistic locking APIs. The DBMS determines which transaction sees which version of data, resolves locks/conflicts, enforces physical constraints, and confirms or rolls back changes.

A managed entity can hold new state while the database has not flushed; the database may have executed an UPDATE without committing yet; another transaction may keep reading an older snapshot; and the same entity already managed in another context will not refresh automatically. Therefore, **flush mode is not an isolation level**, `@Version` does not turn every operation into serializable, and `@Transactional` does not automatically eliminate all race conditions.

To build reliable transactions, **state business invariants clearly, identify possible contention, use proper constraints and isolation/locking, manage real transactions properly, and prepare for conflicts or retries**. Only when these layers work together will a JPA application achieve true consistency rather than merely looking correct on a single isolated request.
