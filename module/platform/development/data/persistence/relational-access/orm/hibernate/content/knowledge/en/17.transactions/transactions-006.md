# Repeated Reads in a Context Do Not Equal Full Database Isolation Guarantees

In Hibernate/JPA, an entity managed by a **persistence context** is normally returned as **the exact same Java instance** when the application looks up the same entity type and primary key again. This can give the impression that repeated reads are always stable:

```java
Account first = entityManager.find(Account.class, 42L);
Account second = entityManager.find(Account.class, 42L);

System.out.println(first == second); // Typically true within the same persistence context.
```

From that observation alone, however, **you cannot conclude** that the transaction is running at `REPEATABLE_READ` isolation, that every SQL query returns the same results, or that the data is protected from concurrent updates. Hibernate holds an entity instance in memory; the database applies **transaction isolation** rules to SQL operations. These are two different layers of guarantees.

This lesson belongs to the **Transactions** section of Hibernate, focusing on distinguishing:

- Consistency of **identity and state of managed entities** within a persistence context.
- What a **database SELECT** is permitted to observe when another transaction modifies data.
- Concurrent write protection via **optimistic locking**, **pessimistic locking**, and database constraints.
- Behavior of `find`, JPQL/HQL, native SQL, `flush`, `refresh`, and `clear` when external data changes.

One guiding principle throughout: **first-level cache is not transaction isolation; repeated entity lookups are not proof of database repeatable read.**

## 1. Three Layers to Distinguish: Java Object, Persistence Context, and Database

Suppose a bank account with ID 42 starts with balance 1,000. In a Hibernate application, this data exists simultaneously in three forms:

1. **Java object**: an `Account` instance whose `balance` field currently equals 1,000.
2. **Persistence context**: tracks which managed object corresponds to `(Account, 42)`, its state, and pending changes.
3. **Database transaction**: when `SELECT` or `UPDATE` runs, the DBMS determines which data is visible and whether locks wait or conflicts are detected.

```mermaid
flowchart TD
    App["Application code"] --> Find["EntityManager.find(Account, 42)"]
    Find --> PC["Persistence context<br/>Identity map / managed state"]
    PC -->|"If no matching instance yet"| SQL["SQL SELECT"]
    SQL --> DB["Database<br/>Transaction isolation"]
    PC --> Return["Managed Account #42"]
    DB -->|"Visible rows"| PC
    T2["Other transaction"] -->|"UPDATE + COMMIT"| DB
```

**The persistence context decides which Java instance is returned. Database isolation decides the outcome of SQL operations executed in the transaction.** When `find` is satisfied from the identity map, a new SQL query may **never execute at all**, giving database visibility rules no chance to apply to fresh data.

### 1.1. Easily Confused Terms

| Term | Core Meaning | Not Synonymous With |
|---|---|---|
| Identity map / first-level cache | Consistent representation of an entity identity in a persistence context | Database transaction snapshot |
| Managed entity | Instance tracked by `EntityManager`/`Session` | Every read hitting the DB |
| Dirty checking | Detecting state changes on managed entities | Preventing other transactions from updating the same row |
| Flush | Synchronizing pending changes into SQL within a transaction | Commit |
| Transaction isolation | DBMS rules governing concurrent read/write visibility | Hibernate entity cache |
| Optimistic locking | Detecting update conflicts via version or matching predicate | `SERIALIZABLE` across all business operations |
| Pessimistic locking | Asking the DBMS to acquire locks within supported scope | Locking every related row in a Java graph |

To understand a read behavior accurately, verify **whether you are retrieving an object from the context or asking the database to evaluate a query**.

## 2. Data Model Used in This Lesson

Example accounts table:

```sql
CREATE TABLE account (
    id           BIGINT PRIMARY KEY,
    owner_name   VARCHAR(150) NOT NULL,
    balance      NUMERIC(15, 2) NOT NULL,
    version      BIGINT NOT NULL
);
```

Entity definition:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "account")
public class Account {

    @Id
    private Long id;

    @Column(name = "owner_name", nullable = false)
    private String ownerName;

    @Column(name = "balance", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal balance;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Account() {
    }

    public Long getId() {
        return id;
    }

    public String getOwnerName() {
        return ownerName;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String name) {
        this.ownerName = name;
    }

    public void changeBalance(BigDecimal nextBalance) {
        this.balance = nextBalance;
    }
}
```

Here:

- `id` is the primary key Hibernate uses to identify the account.
- `balance` is business data that can be read and updated.
- `version` supports optimistic locking, analyzed later.
- Every transaction must obey balance business rules; `@Version` alone does not enforce non-negative balances or balanced transfers.

Initial seed row:

```sql
INSERT INTO account(id, owner_name, balance, version)
VALUES (42, 'Lan', 1000.00, 0);
```

The concurrency examples below assume two independent transactions using separate persistence contexts against a DBMS configured as described.

## 3. Repeated Reads with `find`: Hibernate May Skip Querying

Inside a single persistence context:

```java
Account first = entityManager.find(Account.class, 42L);

// Other Java work...

Account second = entityManager.find(Account.class, 42L);

System.out.println(first == second);     // Usually true.
System.out.println(second.getBalance()); // Value on the managed instance.
```

While `first` remains managed in the same context, the second `find` typically retrieves the tracked object. That is **first-level cache / identity map** behavior.

Two consequences follow:

- The second lookup **does not prove** row 42 is unchanged in the database.
- If another transaction updated and committed, the managed instance may still retain its originally read value.

### 3.1. Two Identical `find` Calls Do Not Verify Isolation Level

Suppose the transaction's connection uses `READ_COMMITTED`. A second transaction updates the account and commits right between the two `find` calls.

Because the second `find` runs no SQL, Java still prints the initial value. That **does not turn `READ_COMMITTED` into `REPEATABLE_READ`**; Hibernate simply did not query the DB a second time.

See the distinction clearly:

```text
find(Account, 42) call #1:
  Persistence context does not have Account #42
  -> SELECT account ...
  -> creates managed instance balance = 1000

find(Account, 42) call #2:
  Persistence context already holds Account #42
  -> returns managed instance balance = 1000
  -> may issue no SELECT
```

Do not infer from seeing 1,000 printed twice that the database forbids non-repeatable reads.

### 3.2. Identity Map Scope Is Limited to Its Context

If two independent `EntityManager`s load `Account #42`:

```java
Account a = em1.find(Account.class, 42L);
Account b = em2.find(Account.class, 42L);
```

`a == b` is normally `false`, even though both represent the same primary key. Hibernate manages each instance within its respective context. Database isolation rules still depend on each corresponding transaction and connection.

A new context can also observe a different database snapshot than an old one; yet a new context **does not itself choose the isolation level**. Comparing object references alone cannot reveal transaction isolation.

## 4. Two Transactions: Counterexample Under `READ_COMMITTED`

Consider two transactions:

- **T1**: a request reading account 42's balance.
- **T2**: another request updating account 42's balance from 1,000 to 1,200 and committing.

Assume the DBMS uses `READ_COMMITTED`, where a SELECT in T1 can see data committed by T2 prior to that SELECT executing.

```mermaid
sequenceDiagram
    participant T1 as T1 — EntityManager A
    participant PC as T1's PC
    participant DB as Database
    participant T2 as T2 — EntityManager B
    T1->>PC: find(Account, 42)
    PC->>DB: SELECT balance
    DB-->>PC: 1000
    PC-->>T1: managed Account(balance=1000)
    T2->>DB: UPDATE balance = 1200
    T2->>DB: COMMIT
    T1->>PC: find(Account, 42) again
    PC-->>T1: same Account(balance=1000)
    Note over T1,PC: No new SQL necessarily sent
    T1->>DB: SELECT balance (native scalar)
    DB-->>T1: 1200 (under READ COMMITTED and stated assumptions)
```

T1 can observe two different results depending on the access path:

| Operation in T1 | Example Value | Why |
|---|---:|---|
| First `em.find(Account.class, 42L).getBalance()` | 1,000 | Read from DB before T2 committed |
| Second `em.find(Account.class, 42L).getBalance()` | 1,000 | Returned existing managed instance |
| Native SQL selecting scalar `balance` after T2 commit | 1,200 | Fresh SQL evaluated by DB under `READ_COMMITTED` |
| `em.refresh(account)` after T2 commit | Can become 1,200 | Forces state reload under current isolation |

These values illustrate the case with no pending writes in T1, no blocking locks, and no mechanisms altering query semantics. **`refresh` also does not "bypass" database isolation**; under stronger snapshot isolation, `refresh` can still see the old snapshot or hit conflicts depending on the DBMS.

Bottom line: **stable results from `find` can mask non-repeatable reads permitted by the database**.

## 5. JPQL Queries May Run SQL Yet Still Return Old Managed Instances

A subtler situation: the application re-runs a **JPQL query** rather than `find`.

Suppose T1 already loaded account 42 with `ownerName = "Lan"`. Then T2 renames it to `"Lan Nguyen"` and commits.

T1 executes:

```java
List<Account> accounts = entityManager.createQuery(
    "select a from Account a " +
    "where a.ownerName = :name",
    Account.class
)
.setParameter("name", "Lan Nguyen")
.getResultList();
```

Under `READ_COMMITTED`, the database can use the new name when evaluating the `WHERE` clause. Yet if account 42 is **already managed in T1's persistence context**, Hibernate normally reuses that managed instance instead of automatically overwriting all its fields with values from the query row.

This can produce a seemingly paradoxical outcome:

```java
Account account = accounts.get(0);

System.out.println(account.getOwnerName());
// May still be "Lan", even though SQL WHERE matched "Lan Nguyen".
```

This arises from two interacting mechanisms:

1. **The database** determines which rows match the query predicate at query time.
2. **The persistence context** determines which Java instance represents that row's entity identity, and does not treat every query as a `refresh`.

Hence, "the query ran again" does not guarantee "every field on returned entities was refreshed." Entity queries and scalar/projection queries behave differently.

### 5.1. Scalar Queries Do Not Necessarily Read Managed Entity State

A query like:

```java
BigDecimal actualBalance = entityManager.createQuery(
    "select a.balance from Account a where a.id = :id",
    BigDecimal.class
)
.setParameter("id", 42L)
.getSingleResult();
```

usually retrieves the scalar value evaluated by the database rather than calling `getBalance()` on the context's managed object.

Under `READ_COMMITTED` once T2 commits, the scalar value can be newer than the entity's in-context state in T1. Under `REPEATABLE_READ`/snapshot semantics, the database can still return the older snapshot value.

This shows why you must ask specifically: **are you re-reading via entity lookup, entity query, or scalar query?**

## 6. Transaction Isolation: Database-Level Guarantees

SQL transaction isolation defines how concurrent transactions affect one another's read/write visibility. Standard levels include:

- `READ_UNCOMMITTED`
- `READ_COMMITTED`
- `REPEATABLE_READ`
- `SERIALIZABLE`

These are DBMS and transaction manager concepts, not properties of `@Entity` or the managed entity lifecycle.

### 6.1. Anomalies to Recognize

**Dirty read:** T1 reads T2's uncommitted modification. If T2 rolls back, T1 observed data that was never confirmed.

**Non-repeatable read:** T1 reads the same row twice via DB queries; in between, T2 commits a modification, causing values to differ.

**Phantom read:** T1 repeats a predicate query; in between, another transaction inserts/deletes/modifies rows so **the set of matching rows** changes.

**Lost update:** Two transactions both read a state and overwrite each other's updates, causing one business change to vanish.

**Write skew:** Two transactions read the same overall condition and update **different rows**; each update alone is valid, yet combined they violate a multi-row invariant.

### 6.2. Isolation Level Reference Table

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom / Serialization Anomaly |
|---|---|---|---|
| `READ_UNCOMMITTED` | Permitted per standard | Possible | Possible |
| `READ_COMMITTED` | Prevented | Possible | Possible |
| `REPEATABLE_READ` | Prevented | Per standard definition, prevented for read rows | Phantoms and write skew depend on DBMS/implementation |
| `SERIALIZABLE` | Prevented | Prevented | Aims for serial-order equivalence; may require retries on conflict |

This table helps distinguish protective goals, **not replace your target DBMS documentation**. For example:

- PostgreSQL effectively treats `READ_UNCOMMITTED` as `READ_COMMITTED`, and its `REPEATABLE_READ` offers stronger snapshot semantics than the minimal SQL specification.
- MySQL/InnoDB has differing rules for consistent reads vs. locking reads; never treat every `SELECT` identically.
- SQL Server offers locking or row-versioning options for `READ COMMITTED`, alongside distinct snapshot modes.

Identical isolation names do not mean all query/lock types behave identically across every DBMS.

### 6.3. Isolation Does Not Fix Broken Business Code

Even at the strongest isolation level, transactions must handle serialization/deadlock errors and retry at the unit-of-work level when appropriate. A single line configuring isolation level cannot replace constraints, entity identity, and validation.

## 7. Non-Repeatable Read: The Context Can Mask the Issue

Suppose the DB runs at `READ_COMMITTED`:

```text
T1: SELECT balance FROM account WHERE id = 42  -> 1000
T2: UPDATE account SET balance = 1200 WHERE id = 42
T2: COMMIT
T1: SELECT balance FROM account WHERE id = 42  -> 1200
```

This is a **database-level non-repeatable read**.

Yet T1 code calling:

```java
Account a = em.find(Account.class, 42L);
// ... T2 commits ...
Account b = em.find(Account.class, 42L);
```

can print 1,000 both times because `a` and `b` are the same managed instance.

**You cannot use two successful `find` calls to test DB isolation.** To observe non-repeatable reads, execute **actual SQL queries** across two explicitly ordered transactions—for instance using native scalar queries or JDBC within T1's transaction/connection, rather than repeating managed-entity lookups.

### 7.1. Why Does This Difference Matter to Business Logic?

A service that reads an account, holds the managed object, and re-checks the balance using `find` may assume no one touched the data. In reality, it may merely be observing the cached persistence context instance.

When business logic depends on current state to authorize monetary, inventory, or permission changes, choose a real concurrency strategy—optimistic versioning, locking reads, atomic SQL, or stronger isolation—never just "read it a second time."

## 8. Phantom Reads: First-Level Cache Does Not Protect Result Sets

Consider a `purchase_order` table:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

In T1:

```java
Long firstCount = em.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.customer.id = :customerId",
    Long.class
)
.setParameter("customerId", 42L)
.getSingleResult();
```

T2 inserts an order for customer 42 and commits. T1 runs the same query again:

```java
Long secondCount = em.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.customer.id = :customerId",
    Long.class
)
.setParameter("customerId", 42L)
.getSingleResult();
```

Under `READ_COMMITTED`, `secondCount` can exceed `firstCount`. T1 may still hold the exact same managed `Customer #42` throughout; `Customer`'s identity map **does not lock matching `purchase_order` rows**.

```mermaid
sequenceDiagram
    participant T1 as T1
    participant DB as Database
    participant T2 as T2
    T1->>DB: COUNT(order WHERE customer_id=42)
    DB-->>T1: 3
    T2->>DB: INSERT order for customer 42
    T2->>DB: COMMIT
    T1->>DB: COUNT(order WHERE customer_id=42)
    DB-->>T1: 4 (example READ COMMITTED)
```

Phantoms can arise from inserts, deletes, or updates moving rows into or out of the predicate—not solely from "a new entity appearing in memory."

### 8.1. A Loaded Collection Is Not a Range Lock Either

If T1 initialized `customer.getOrders()`, that collection continues holding the elements loaded at that moment, even after T2 inserts a new order. That does not prove the DB blocked inserts or that `COUNT` queries stay constant.

Conversely, a later request opening a fresh persistence context will see the order T2 committed. Initializing a collection never creates a **predicate/range lock** in the database.

## 9. Lost Updates: Holding an Entity in Context Does Not Prevent Overwrites

Suppose two transactions both intend to add funds to a balance:

```text
Initial: balance = 1000

T1 reads 1000, intends +100 -> plans to write 1100
T2 reads 1000, intends +200 -> plans to write 1200
```

If both perform read-modify-write with no conflict detection:

```text
T1: SELECT balance = 1000
T2: SELECT balance = 1000
T1: UPDATE balance = 1100; COMMIT
T2: UPDATE balance = 1200; COMMIT
```

The final balance is 1,200 instead of 1,300: T1's change was overwritten. This is a **lost update**.

A persistence context tracking `Account #42`'s identity **does not automatically know another context is updating the same record**. Both contexts hold Java objects with stale values.

Depending on DBMS/isolation, some transaction modes block or detect such write conflicts automatically. To protect Hibernate applications deliberately, never assume the first-level cache or `READ_COMMITTED` prevents lost updates.

## 10. `@Version`: Optimistic Locking Prevents Many Same-Entity Update Conflicts

In `Account` from section 2:

```java
@Version
@Column(name = "version", nullable = false)
private long version;
```

Hibernate normally updates the row with a predicate matching the version read earlier:

```sql
-- Illustrating optimistic version checking logic.
UPDATE account
SET balance = 1100.00,
    version = 1
WHERE id = 42
  AND version = 0;
```

Once T1 succeeds and advances `version` from 0 to 1, T2—still holding version 0—cannot update the row with its stale predicate:

```sql
UPDATE account
SET balance = 1200.00,
    version = 1
WHERE id = 42
  AND version = 0;
-- Rows updated = 0 since current version is already 1.
```

Hibernate detects the optimistic locking conflict and throws an appropriate exception, such as `OptimisticLockException` in JPA or the corresponding Hibernate error. The exception can appear at flush or commit depending on when SQL runs.

**`@Version` does not make any transaction "automatically win cleanly."** It flags that an update based on an old version is no longer valid. The application must roll back the failed unit of work, report the conflict, or perform a bounded retry of **the entire business operation** against fresh state.

### 10.1. Usage in a Service

```java
@Transactional
public void increaseBalance(Long accountId, BigDecimal amount) {
    Account account = entityManager.find(Account.class, accountId);

    BigDecimal next = account.getBalance().add(amount);
    account.changeBalance(next);

    // Hibernate checks @Version when the UPDATE is flushed.
}
```

This illustrates basic optimistic locking, not a complete money-transfer implementation. Real financial operations require balance checks, idempotency, multi-account transactions, and audit ledgers.

### 10.2. You Do Not Need a Second `find` to Trigger Version Checking

Optimistic locking works by Hibernate putting **version** into the SQL update (or appropriate lock request), not by calling `find` twice in the context.

This is especially helpful because a second `find` would return the stale cached object anyway. With `@Version`, when T1 tries to flush against an outdated version, Hibernate detects the conflict instead of silently overwriting as unversioned mappings do.

### 10.3. When Is `@Version` Insufficient?

`@Version` typically protects concurrent updates to a single versioned entity. It **does not guarantee** invariants spanning multiple rows or tables. Two transactions updating two distinct entities—each with its own version—may produce no version conflict while collectively breaking a cross-row rule.

That is why you must still understand isolation, predicate locking, unique/check constraints, and locking strategies scoped to the business invariant.

## 11. Write Skew: Not Every Conflict Hits the Same Row

Consider a hospital shift schedule: at least one doctor must remain on call.

```text
doctor_on_call
id=1, on_call=true
id=2, on_call=true
```

Two concurrent transactions run:

- T1 sees two doctors on call and sets doctor 1 to `on_call=false`.
- T2 also sees two doctors on call and sets doctor 2 to `on_call=false`.

If both read the initial snapshot and update **different rows**, both doctors can end up off call. Even if each row has `@Version`, both updates can succeed because neither modifies the row touched by the other.

```mermaid
sequenceDiagram
    participant T1 as T1
    participant DB as Database
    participant T2 as T2
    T1->>DB: COUNT(on_call=true)
    DB-->>T1: 2
    T2->>DB: COUNT(on_call=true)
    DB-->>T2: 2
    T1->>DB: UPDATE doctor #1 on_call=false
    T2->>DB: UPDATE doctor #2 on_call=false
    Note over DB: If DB/isolation permits both commits,<br/>invariant "at least 1 on call" is violated
```

This is **write skew**. It demonstrates why:

- Hibernate's identity map does not solve the problem.
- Per-row optimistic versioning is insufficient when transactions modify different rows.
- Snapshot isolation transactions can still allow certain write-skew anomalies.
- You need protection for the **set-level invariant**, such as `SERIALIZABLE` transactions with retries, locking an appropriate decision scope, updating a guarded control row, or redesigning constraints/schema.

Not every DBMS handles `REPEATABLE_READ` or `SERIALIZABLE` identically; verify the exact capabilities of your DBMS and transaction manager.

## 12. `refresh`: Reloading an Entity from the Database Still Respects Isolation

JPA provides:

```java
Account account = entityManager.find(Account.class, 42L);

// Another transaction modifies account and commits...

entityManager.refresh(account);
```

`refresh` asks the provider to reload the managed entity's state with current data **permitted to be read by the active transaction**. This helps when the application knows an object may be stale and explicitly wants to re-query it.

Keep these distinctions clear:

- Under `READ_COMMITTED`, a fresh SELECT in T1 can see T2's committed changes.
- Under snapshot-based isolation levels, `refresh` can still observe T1's older snapshot.
- If locks are active in the transaction or DBMS, `refresh` may wait, fail, or behave per lock policy.
- `refresh` can overwrite unflushed changes on the managed entity with DB state. Verify that fits business intent.

**`refresh()` does not elevate isolation to `SERIALIZABLE`, lock a set of rows, or prevent lost updates.**

### 12.1. `refresh` with a Lock Mode

JPA provides overloads accepting a lock mode, for instance:

```java
entityManager.refresh(
    account,
    LockModeType.PESSIMISTIC_WRITE
);
```

This reloads state with an accompanying locking strategy; exact behavior depends on the DBMS and transaction. Avoid calling it unconditionally on every entity, as locks increase waits, hurt throughput, and risk deadlocks.

## 13. `clear` and `detach`: Dropping from Cache Does Not Change Isolation Level

To avoid getting the stale managed instance again:

```java
entityManager.clear();

Account reread = entityManager.find(Account.class, 42L);
```

After `clear`, the context no longer tracks previously managed entities, so the next `find` may load the entity anew. However:

- `clear` **does not commit or roll back** the transaction.
- `clear` can lose pending unflushed changes by detaching those entities.
- Any new SELECT still obeys **the current transaction's isolation**. If the transaction reads a fixed snapshot, the new query still need not see T2's commit.
- Second-level or query caches may alter actual SQL emitted depending on configuration.

```java
Account account = entityManager.find(Account.class, 42L);
account.changeBalance(new BigDecimal("1300.00"));

entityManager.clear(); // Risk losing unflushed changes.
```

Never use `clear` as a "data refresh trick" without checking pending state.

With `detach(account)`, only that instance (per cascade rules) is detached; other entities remain managed. Both APIs change **context management scope**, never connection or transaction isolation.

## 14. A New `EntityManager` Reference Does Not Guarantee a New Transaction

In frameworks, persistence context and transaction lifecycles are often paired, yet conceptually remain separate scopes.

Examples:

- **Transaction-scoped persistence context** normally tracks the current transaction/unit of work.
- **Extended persistence context** can span multiple transactions in supported JPA models.
- A Hibernate `Session` in custom setups may be reused across transactions if coded that way.
- A Spring-injected `EntityManager` is typically a proxy delegating to the current transaction's context, not a distinct physical instance per injection point.

Thus, obtaining or referencing an `EntityManager` in code **does not prove** you started a new transaction with a new snapshot.

If a task requires a new transaction, use the framework's transaction boundary mechanism. Conversely, **a new transaction** reading fresher state does not automatically clear or refresh an older, separate persistence context.

### 14.1. `@Transactional` Joining an Existing Transaction

Spring example:

```java
@Transactional
public void serviceA() {
    // Calls another @Transactional service
}
```

With default `REQUIRED` propagation, a `@Transactional` method invoked through a Spring proxy may **join the existing transaction** rather than creating a new one. Seeing an annotation on the inner method does not prove an independent database snapshot exists.

For workflows genuinely needing a fresh transaction, design propagation and bean calls properly while accounting for connections, locks, and error handling.

## 15. Setting Isolation at the Transaction Layer, Not on the Entity

JPA's `EntityManager` offers no portable property to set DBMS isolation per transaction. Isolation is controlled at **the transaction manager, `DataSource`/JDBC connection, or database configuration**.

Spring example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountReadService {

    @Transactional(
        readOnly = true,
        isolation = Isolation.REPEATABLE_READ
    )
    public BigDecimal readBalance(Long accountId) {
        Account account = entityManager.find(Account.class, accountId);
        return account.getBalance();
    }
}
```

Important notes:

- `Isolation.REPEATABLE_READ` requests transaction isolation if supported by the transaction manager, driver, and DBMS.
- If the method **joins an already-open transaction**, the outer transaction's isolation may remain in effect; depending on configuration, the inner declaration may not take effect as expected.
- `readOnly = true` does not mean "immutable database snapshot" and is not a separate isolation level.
- Still evaluate actual DBMS behavior and keep transactions short.
- In Spring proxy-based AOP, internal calls `this.someTransactionalMethod()` bypass the proxy so the transaction annotation may not apply.

Never substitute two `find` calls returning the same object for a proper transaction isolation check.

### 15.1. JDBC Isolation

At the JDBC layer, constants include:

```java
Connection.TRANSACTION_READ_COMMITTED;
Connection.TRANSACTION_REPEATABLE_READ;
Connection.TRANSACTION_SERIALIZABLE;
```

Isolation belongs to the connection/transaction per DBMS and transaction manager rules. When using Spring/Hibernate, let **the transaction manager manage connections** instead of fetching raw connections to alter isolation mid-transaction manually.

Some DBMSs define custom isolation levels or names, such as snapshot isolation. Configure those according to the specific engine's documentation.

## 16. Optimistic and Pessimistic Locks Solve Different Problems

JPA provides `LockModeType`, including:

- `OPTIMISTIC`
- `OPTIMISTIC_FORCE_INCREMENT`
- `PESSIMISTIC_READ`
- `PESSIMISTIC_WRITE`
- `PESSIMISTIC_FORCE_INCREMENT`

These modes are not synonymous with transaction-wide isolation levels. They request concurrency control when accessing or updating entities per JPA semantics and DBMS support.

### 16.1. Optimistic Locking

`@Version` paired with appropriate updates/locks detects changes to the same entity between read time and update/version-check time.

```java
Account account = entityManager.find(
    Account.class,
    42L,
    LockModeType.OPTIMISTIC
);
```

An application can request a version check even when no entity fields are modified. Exact detection timing and SQL details depend on the provider.

**Optimistic locks do not immediately block concurrent transactions from editing the entity**; they detect conflicts so the transaction can roll back or retry.

### 16.2. Pessimistic Locking

When business logic needs exclusive write access to a row within a transaction:

```java
Account account = entityManager.find(
    Account.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);
```

Hibernate/DBMS may emit SQL similar to `SELECT ... FOR UPDATE` or another locking mechanism. Other transactions trying to modify or lock the same row may wait or hit timeouts/deadlocks depending on the database.

```sql
-- Conceptual shape, not guaranteed exact Hibernate SQL:
SELECT id, balance, version
FROM account
WHERE id = 42
FOR UPDATE;
```

Pessimistic locks are normally held until transaction end per DBMS semantics. Because they can reduce concurrency, avoid using them indiscriminately on every read request.

### 16.3. Locking One Row Does Not Lock an Entire Business Condition

If you must enforce "no more than 100 pending orders," locking a `Customer` entity alone does not automatically block other transactions from inserting new orders. To use a "guard row," **every relevant write path must lock that row consistently** and evaluate/write inside an appropriate transaction boundary.

Similarly, an optimistic `@Version` on `Customer` does not automatically increment when a new `PurchaseOrder` is inserted in another table unless application logic or mappings update it. Cross-row invariants require deliberate design.

## 17. Flush and Commit Do Not Replace Isolation

Hibernate can hold new state in the persistence context without running SQL yet:

```java
Account account = entityManager.find(Account.class, 42L);
account.changeBalance(new BigDecimal("1100.00"));
```

On `flush`:

```java
entityManager.flush();
```

Hibernate synchronizes pending state into the database within the current transaction. However:

- Other transactions still cannot see uncommitted changes.
- The current transaction remains governed by DBMS isolation.
- Flush does not stop T2 from modifying the same row later without proper concurrency control.
- SQL constraints may be checked at flush or commit (e.g., deferred constraints).

```java
entityManager.flush();
entityManager.getTransaction().rollback(); // Resource-local JPA example.
```

If rolled back, flushed changes in that transaction are discarded per transaction semantics. `flush()` is not a "publish data" operation.

### 17.1. Flush Mode Affects Queries Run After Modifying Entities

Under `FlushModeType.AUTO`, Hibernate may auto-flush before JPQL/HQL queries if pending state could affect results. Under `FlushModeType.COMMIT`, JPA does not guarantee pending updates are visible to queries before commit in the same way as `AUTO`.

Therefore, when explaining query results within a transaction, distinguish **two sources of change**:

1. **T1's own changes** sitting unflushed in the persistence context.
2. **T2's committed changes** that T1 may or may not see depending on DB isolation.

Never attribute every difference between two queries to non-repeatable reads; a query may simply be seeing an auto-flushed pending update, or an entity may already hold modified state in context while SQL has not yet run.

## 18. Bulk JPQL/HQL and Native SQL Can Leave Context State Stale

Consider a bulk operation:

```java
Account account = entityManager.find(Account.class, 42L);

int updated = entityManager.createQuery(
    "update Account a " +
    "set a.ownerName = :name " +
    "where a.id = :id"
)
.setParameter("name", "Lan Nguyen")
.setParameter("id", 42L)
.executeUpdate();
```

Bulk JPQL/HQL updates the database directly and **does not automatically synchronize already-managed entities** the way setter/dirty checking does. You can observe:

```java
account.getOwnerName(); // May still hold the old value.
```

Even when the bulk update ran inside **the exact same transaction T1**, the Java object may fail to reflect the executed SQL.

This is another reason why:

> "Re-reading the same entity in a context" does not prove current database state, even with no second transaction involved.

### 18.1. Bulk Updates and `@Version`

Do not assume bulk JPQL updates automatically check or increment `@Version` the way single managed-entity updates do. Bulk operations generally bypass per-entity version rules unless explicitly designed into the query.

If a bulk update must protect optimistic concurrency, verify explicitly:

- Do you need `WHERE version = :expectedVersion`?
- Do you need to increment `version` explicitly?
- Did the updated row count match expectations?
- Should contexts holding old entities be cleared or refreshed?

Never mix bulk updates with pending managed-entity edits in the same context without understanding flush order and overwrite risks.

## 19. Second-Level Cache and Query Cache Are Not Isolation

Beyond the first-level cache, Hibernate can be configured with:

- Second-level cache for entities/collections.
- Query result cache for eligible query results.
- Application-managed caches.

These optimize performance with their own consistency and invalidation strategies. They **do not elevate DBMS isolation levels** to `REPEATABLE_READ` or `SERIALIZABLE`.

For example, an entity loaded from cache becomes managed in the current context. Yet having a cache does not:

- Prevent another transaction from updating via raw JDBC outside Hibernate.
- Enforce cross-row invariants.
- Replace optimistic versioning or database locking.
- Guarantee count/aggregate queries reflect a specific business point in time.

If multiple writers touch the data, understand cache eviction/expiration and non-ORM write paths. Never cite "the cache returned the same value" as proof of a stable transaction snapshot.

## 20. A Separate Issue: Loaded Entity Graphs vs. DB Collection Changes

Suppose `Customer #42` has an `orders` collection:

```java
Customer customer = entityManager.find(Customer.class, 42L);
int countInMemory = customer.getOrders().size();
```

When `size()` triggers normal collection initialization, Hibernate fetches matching rows as of that time. Afterward, T2 adds an order and commits.

If T1 keeps using the already-initialized collection:

```java
int countAgain = customer.getOrders().size();
```

the result stays unchanged because Hibernate reads the in-memory collection, **not a new `SELECT COUNT(*)`**.

Yet a JPQL count executed in T1:

```java
Long actualCount = entityManager.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.customer.id = :customerId",
    Long.class
)
.setParameter("customerId", 42L)
.getSingleResult();
```

can see the new order under `READ_COMMITTED`.

Thus both single entities and initialized collections can create **an illusion of stability**; they never substitute for database predicate/range isolation.

### 20.1. Never Use Loaded Collections to Enforce Concurrent Invariants

Business rule example: "a customer may have at most 5 `PENDING` orders." If T1 initializes `customer.orders` and counts in Java, T2 can insert another order concurrently, rendering T1's check stale.

When multiple transactions create orders concurrently, protect the invariant at the DB or via a concurrency protocol, such as:

- A versioned or locked quota/counter row.
- `SERIALIZABLE` isolation with transaction retries on conflict.
- Suitable DB constraints if expressible.
- A locking strategy applied **consistently across every write path**.

Never simply call `Hibernate.initialize(customer.getOrders())` and treat the set as globally frozen.

## 21. Repeated Reads and API Response Consistency

A single request might do:

1. Read `Account` as an entity.
2. Call a repository aggregate query for total transactions.
3. Re-read account via `find`.
4. Return JSON combining balance and transaction total.

If another transaction commits mid-request under `READ_COMMITTED`, the response can mix different points in time:

- Balance from the initially loaded managed entity.
- Transaction count from the later aggregate query.
- Final entity read still returning the initially loaded object.

Multi-query report consistency must be designed deliberately:

- Use appropriate transaction isolation if a single consistent snapshot is needed.
- Use a single projection/aggregate query when computable in one SQL statement.
- Use a version, cursor, or business timestamp if presenting an "as of" view.
- Separate read and write models if reporting needs diverge from transactional workflows.
- Control caching and transaction boundaries.

Never assume that sharing one `EntityManager` automatically gives the response snapshot consistency.

## 22. Running Two Independent EntityManagers

You can construct a manual resource-local JPA scenario to observe the contrast between entity caching and scalar SELECTs. **Crucial prerequisite:** the `DataSource`/DBMS must run at `READ_COMMITTED` isolation and the two transactions must interleave as coded using independent connections/transactions.

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    em1.getTransaction().begin(); // T1

    Account t1Account = em1.find(Account.class, 42L);
    String firstName = t1Account.getOwnerName();

    em2.getTransaction().begin(); // T2

    Account t2Account = em2.find(Account.class, 42L);
    t2Account.rename("Lan Nguyen");
    em2.getTransaction().commit(); // T2 commits.

    // T1 is still open.
    Account sameManaged = em1.find(Account.class, 42L);

    String repeatedName = sameManaged.getOwnerName();

    String scalarName = (String) em1.createNativeQuery(
        "select owner_name from account where id = 42"
    ).getSingleResult();

    System.out.println(firstName);
    System.out.println(repeatedName);
    System.out.println(scalarName);

    em1.getTransaction().rollback(); // End T1 in demo.
} finally {
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    if (em1.getTransaction().isActive()) {
        em1.getTransaction().rollback();
    }
    em2.close();
    em1.close();
}
```

On a typical `READ_COMMITTED` system, this prints:

```text
Lan
Lan
Lan Nguyen
```

T2 validly updates the `@Version` entity; T1 only reads, so it hits no update conflict. This output illustrates **the first-level cache keeping stale managed state while fresh scalar SQL observes T2's commit**.

Do not treat this output as constant across every database:

- Under `REPEATABLE_READ`/snapshot semantics, T1's scalar SELECT may still see `Lan`.
- Caches, locks, or custom settings can alter execution paths.
- If T1 previously modified `Account`, auto-flush may affect outcomes.
- If T2 failed to commit or did not actually use a separate transaction, the timeline differs.

### 22.1. What to Measure in Experiments

To separate root causes, record:

- Context/transaction IDs and effective isolation level.
- SQL generated at each step, especially whether a second SELECT ran.
- Values from `find`, entity queries, and scalar queries.
- Exact commit timing of T2.
- Version numbers before and after updates.
- Whether T1 had pending dirty state or triggered auto-flush.

Never screenshot two identical log lines and conclude "Hibernate guarantees repeatable read."

## 23. Concurrency Tests Must Coordinate Transaction Ordering

A sequential unit test:

```java
Account first = em.find(Account.class, 42L);
Account second = em.find(Account.class, 42L);
assertSame(first, second);
```

only verifies one aspect of the identity map. It tests neither concurrency nor isolation.

To test T2 committing between two reads, a test needs:

1. Two persistence contexts and two independent transactions.
2. Deterministic coordination once T1 completes its first read.
3. T2 executing update/insert and committing.
4. T1 executing its second read (`find`, scalar query, or `refresh`).
5. Assertions matching the configured isolation level and real DBMS.

You can use `CountDownLatch` in multi-threaded integration tests, while never sharing the same `EntityManager` across threads. `EntityManager`/`Session` is not designed for concurrent access.

**Do not use H2 or default in-memory test DBs to assert production concurrency behavior of PostgreSQL/MySQL/SQL Server**, since locking, MVCC, and isolation implementations differ. For critical rules, run integration tests against the target DBMS.

### 23.1. Test Scalar and Entity Queries Separately

A thorough test explicitly distinguishes **each read path** rather than guessing output:

```text
A. em.find(Account, 42)               -> managed entity identity
B. second em.find(Account, 42)        -> context cache
C. JPQL select a from Account a ...   -> SQL + identity resolution
D. JPQL select a.balance ...          -> scalar query
E. native SELECT balance ...          -> database query
F. em.refresh(a)                      -> reload entity per isolation
```

Comparing A–F shows why "repeated read" is too vague unless you specify both the API and the transaction.

## 24. When to Choose `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE`?

No single isolation level is optimal for all workloads. Start from **invariants and tolerance for retries/latency**.

| Use Case | Issue to Control | Tools to Consider |
|---|---|---|
| Displaying a user profile page | Tolerates newer data arriving between requests | `READ_COMMITTED`, DTO/projection, policy-driven cache |
| Editing an already-loaded entity | Lost updates between two requests | `@Version` and optimistic conflict handling |
| Checking and deducting inventory | Prevent negative stock and overselling | Atomic conditional update, locks/versioning, constraints |
| Multi-SELECT report needing snapshot consistency | Queries reading at different times | Appropriate isolation/snapshot transaction |
| Multi-row rules such as max order limits | Write skew, phantoms, creation races | `SERIALIZABLE` + retries, guard lock, or constraint design |
| Updates spanning multiple entities | Deadlocks / lost updates / partial writes | Properly scoped transaction, lock ordering, optimistic/pessimistic locks |
| Large read/export batch | Long transactions and mutating data | Snapshot/cursor/chunk design per requirements, bounded resources |

`SERIALIZABLE` provides strong isolation goals yet can trigger **serialization failures** or heighten resource contention; applications must implement bounded retries and idempotency where suitable. Never blindly enable the highest level on all requests without monitoring.

## 25. Atomic SQL Can Fit Better Than Entity Read-Modify-Write

If business logic simply deducts balance provided funds are sufficient, a conditional update avoids reading stale balance into Java and overwriting it.

Illustrative SQL:

```sql
UPDATE account
SET balance = balance - 100.00
WHERE id = 42
  AND balance >= 100.00;
```

The application checks the updated row count:

- `1`: the update applied to a matching row within the transaction.
- `0`: no matching row or balance condition failed at DB processing time.

This protects single-row deductions better than an unlocked `find → getBalance → setBalance` cycle. Still, money precision, two-account transfers, idempotency, and auditing must be addressed separately.

If the update runs via native SQL or bulk JPQL, any already-managed `Account` state becomes stale; use `refresh`, `clear`, or avoid touching the same managed instance afterward. If the entity has `@Version`, bulk SQL must maintain versions properly so other write paths do not break optimistic locking.

**Atomic updates are a database concurrency strategy, not an automatic consequence of the persistence context.**

## 26. Confusing Anti-Patterns

### 26.1. "Two `find` Calls Returning the Same Value Means the DB Uses `REPEATABLE_READ`"

False. Hibernate can return the object from the first-level cache without issuing a second SQL query.

### 26.2. "Sharing One `EntityManager` Means All JPQL Queries Share One Snapshot"

False. The identity map governs object identity; scalar/aggregate SELECTs are still evaluated by the DB per isolation and can observe fresh commits under `READ_COMMITTED`.

### 26.3. "`refresh` Always Sees the Latest Commit"

Incorrect. `refresh` only sees data permitted by transaction/DB isolation; snapshots or locks may yield unexpected results.

### 26.4. "`clear` Starts a New Transaction"

No. `clear` detaches managed entities; it does not change isolation, commit, or open an independent snapshot.

### 26.5. "`@Version` Equals `SERIALIZABLE`"

No. `@Version` detects update conflicts per versioned entity; it does not enforce arbitrary multi-row set invariants.

### 26.6. "`readOnly` Transactions Prevent All Changes"

Do not assume that. `readOnly` can guide the provider/transaction manager, yet is not a comprehensive database locking or permission enforcement policy.

### 26.7. "Once Flushed, Other Transactions See It"

No. Flush and commit differ; visibility still depends on DB isolation.

### 26.8. "Using `PESSIMISTIC_WRITE` on One Entity Locks the Whole Collection"

Not necessarily. Locks usually cover rows or DBMS-supported ranges, not automatically guarding arbitrary rows inserted into a related predicate/collection.

### 26.9. "Bulk JPQL Auto-Updates Managed Entities in Context"

No. Bulk DML can leave stale state in the persistence context; use explicit synchronization strategies.

### 26.10. "A Single-Transaction Test Proves Concurrency"

No. Testing the identity map and testing isolation are two distinct test categories.

## 27. Practice Exercise A — Distinguishing Entity Cache from SELECT

Suppose initially `account.balance = 1000`. T1 starts at `READ_COMMITTED` and runs:

```java
Account first = em1.find(Account.class, 42L);
```

Then T2 updates balance to 1,500 and commits. T1 executes:

```java
Account second = em1.find(Account.class, 42L);

BigDecimal dbValue = em1.createQuery(
    "select a.balance from Account a where a.id = :id",
    BigDecimal.class
)
.setParameter("id", 42L)
.getSingleResult();
```

**Questions:**

1. What is `first == second` normally?
2. Must `second.getBalance()` equal 1,500?
3. Can `dbValue` be 1,500?
4. Does this prove the DB enforces repeatable read?

**Answers:**

1. Usually `true` due to the single persistence context's identity map.
2. No; the already-managed instance may still hold 1,000.
3. Yes, under `READ_COMMITTED` when the scalar SQL runs after T2 commits.
4. No. Two `find` calls are not two independent DB SELECTs.

## 28. Practice Exercise B — `refresh` and Transaction Isolation

Suppose T1 loaded `account`, and T2 updated and committed. T1 calls:

```java
em1.refresh(first);
```

**Questions:**

1. Why might the account name change after `refresh` under `READ_COMMITTED`?
2. Why isn't the same result guaranteed under every `REPEATABLE_READ` transaction?
3. If T1 modified `balance` without flushing, what is the risk of calling `refresh`?

**Answers:**

1. Because `refresh` reloads state via SQL, and `READ_COMMITTED` usually allows seeing prior commits.
2. Because the DBMS may hold a fixed transaction snapshot; `refresh` does not break isolation boundaries.
3. `refresh` can overwrite unflushed edits on the managed entity. Confirm intent rather than refreshing unconditionally.

## 29. Practice Exercise C — Lost Updates and `@Version`

Two transactions read:

```text
balance = 1000
version = 0
```

T1 plans to write balance 1,100; T2 plans to write 1,200. T1 flushes/commits first. T2 tries to flush afterward.

**Questions:**

1. Without appropriate concurrency control, what bug can occur?
2. When the entity has `@Version` and Hibernate updates by expected version, what happens to T2?
3. After an optimistic conflict, should you call `flush()` again on the same broken `Session`?

**Answers:**

1. Lost update: one transaction's modification gets overwritten.
2. T2 hits an optimistic lock conflict because `version=0` no longer matches.
3. No; roll back the failed unit of work, handle the conflict, or retry in a fresh transaction against fresh state.

## 30. Practice Exercise D — Counting a Collection Does Not Lock a Row Set

A store allows each customer at most 5 unpaid orders. Two requests simultaneously read `count = 4` and each creates a `PENDING` order.

**Questions:**

1. If each request holds the same managed `Customer` throughout its transaction, is the rule automatically enforced?
2. If `Customer` has `@Version` and only `PurchaseOrder` is inserted, does `Customer`'s version necessarily change?
3. Which mechanisms can be considered?

**Answers:**

1. No; the first-level cache does not stop another transaction from inserting matching rows.
2. Not necessarily. Inserting a child row in another table does not guarantee parent version increments across all mappings/cases.
3. Protect the invariant at the DB or concurrency protocol level: `SERIALIZABLE` + retry, locked/versioned guard/quota row, or suitable schema constraints. Every order-creation path must follow the same rule.

## 31. Mental Checklist for Hibernate Transaction Flows

When encountering "re-read still shows stale data" or "two queries disagree," answer in order:

1. **How many transactions exist?** Are they truly independent?
2. **How many persistence contexts exist?** Is the entity managed, detached, or refreshed?
3. **Did the second read actually run SQL?** `find` can hit the first-level cache.
4. **Did the query return entities or scalars/DTOs?** Entity queries can reuse stale managed instances.
5. **What are the real DBMS and isolation level?** Do not guess from method/service names.
6. **Has the other transaction committed yet?** Flushing in another transaction is not committing.
7. **Does T1 have pending updates?** Auto-flush can affect subsequent queries.
8. **Are second-level/query caches enabled?** Caches change access paths without raising isolation.
9. **Are versioning or locks in place?** Especially when multiple transactions write.
10. **Is the invariant single-row or multi-row?** `@Version` on one entity may not prevent write skew.
11. **Did bulk SQL/JPA updates leave managed state stale?** Check refresh/clear and flush order.
12. **Are retries needed on optimistic/serialization failures?** Retries must be bounded and preserve business semantics.

These are structural questions about transactions and databases that can never be answered merely by checking whether `entityManager.find` returned the same object.

## 32. Summary

**Repeated reads of the same entity inside a Hibernate persistence context reflect identity map behavior**, helping Hibernate keep one consistent managed instance per identity in scope. While useful for performance and dirty checking, it can prevent the application from **immediately seeing** commits made by other transactions.

Meanwhile, **transaction isolation is a database mechanism** governing SQL visibility and concurrency. `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` carry different guarantees and trade-offs, with specifics depending on the DBMS. A second `find` call is not a valid test of those guarantees.

Key practical rules:

- Never equate first-level cache with a transaction snapshot.
- Distinguish `find`, entity queries, scalar queries, `refresh`, and `clear`.
- Never trust an initialized collection as representing all rows currently in the DB.
- Use `@Version`, locks, atomic SQL, or isolation/constraints tailored to the conflict type.
- Understand `flush` differs from `commit`, and bulk DML can leave managed entities stale.
- Test concurrency using independent transactions on the target DBMS, never just repeated `find` calls in one context.

Whenever deciding whether a Hibernate flow is safe under concurrency, ask: **which business rules was the database asked to protect, via which constraints/locks/isolation, and how will the application react when a conflict occurs?** The stability of a Java object in the persistence context can never substitute for that answer.
