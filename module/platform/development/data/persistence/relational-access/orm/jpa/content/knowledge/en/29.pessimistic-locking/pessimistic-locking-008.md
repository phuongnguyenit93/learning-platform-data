# Reducing Deadlocks with Consistent Access Ordering in JPA Pessimistic Locking

When using **pessimistic locking** in Jakarta Persistence (JPA), an application asks the database to prevent certain competing operations on records currently being processed. This mechanism is useful when multiple concurrent transactions want to modify the same dataset, yet it can also create **deadlocks**: transaction A waits for a lock held by B, while B waits for a lock held by A.

One of the most important practical principles for **reducing deadlock probability** is:

> **If transactions must acquire multiple locks, define a global lock order and require every business flow to acquire locks in that exact order, regardless of the data order passed in by the user.**

For example, when transferring money between accounts #10 and #20, always lock **the account with the smaller ID first**, then lock the account with the larger ID. Whether transferring from #10 to #20 or from #20 to #10, both attempt to lock #10 first and #20 second.

This lesson belongs to the **Pessimistic Locking** chapter of the **Data Persistence Relational Access ORM JPA** module. It explains how deadlocks form, how to standardize access ordering, designing JPA code with `LockModeType.PESSIMISTIC_WRITE`, Spring/JTA transactions, handling timeouts and deadlock victims, multiple tables/aggregates, impacts of flush and query optimizers, concurrent testing, and the limits of the technique.

**First point to remember:** Consistent access ordering helps *eliminate one common deadlock cause*—**inverting lock acquisition order across the same resources**. It **does not** guarantee the database will have zero deadlocks, because providers, SQL optimizers, foreign keys, indexes, triggers, and other transactions may acquire additional locks in an order outside direct application control.

---

## 1. Pessimistic locking and the need to acquire multiple locks

An entity can be read and modified inside a transaction:

```java
Account account = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_WRITE
);

account.withdraw(amount);
```

`LockModeType.PESSIMISTIC_WRITE` requests an appropriate lock to protect reading/writing the entity inside the transaction against competing transactions. On many DBMSs, underlying SQL may resemble `SELECT ... FOR UPDATE` or an equivalent locking mechanism.

If business logic modifies **only one record**, lock waiting is usually one-directional: B waits for A to release the lock on that same record.

However, real business operations often involve **multiple records**:

- Money transfer: lock source and destination accounts.
- Inventory transfer: lock source and destination warehouses.
- Seat swap: lock two seats.
- Reassignment: lock two teams or two units.
- Order update: lock the order alongside its allocation record.
- Parent–child updates: may touch parent, children, join tables, or related constraints.

When two or more locks are needed, **lock acquisition order** becomes part of concurrency design.

### 1.1. Locks are held within transaction scope

In a normal transaction, the database holds necessary transaction locks until the transaction ends per isolation rules and lock types.

Simple diagram:

```text
BEGIN
   |
   v
LOCK Account#10
   |
   v
LOCK Account#20
   |
   v
Validate + change balances
   |
   v
FLUSH / COMMIT
   |
   v
Database releases transaction locks
```

Closing a Java variable or letting an object go out of scope **does not automatically release** database locks. Release depends on the transaction/DBMS. Thus, a transaction performing slow network calls after locking data can force other transactions to wait long.

### 1.2. Pessimistic locking is not a Java mutex

A `synchronized` block or `ReentrantLock` only coordinates threads within the corresponding JVM/process. In multi-instance systems, database locks can coordinate multiple application nodes accessing the same database.

Conversely, pessimistic locking does not replace all Java synchronization mechanisms, nor does it protect resources outside the database unless they participate in the same transaction.

## 2. What is a deadlock?

A deadlock occurs when a set of transactions **wait on each other in a closed cycle** and no transaction in the cycle can advance to release the resource needed by another.

Example:

- Transaction A holds a lock on account #10.
- Transaction B holds a lock on account #20.
- A requests lock #20 and must wait for B.
- B requests lock #10 and must wait for A.

```text
               WAIT-FOR GRAPH

           +------------------+
           | Transaction A    |
           | holds Account#10 |
           +------------------+
                    |
                    | needs Account#20
                    v
           +------------------+
           | Transaction B    |
           | holds Account#20 |
           +------------------+
                    |
                    | needs Account#10
                    v
           +------------------+
           | Transaction A    |
           +------------------+

                     A → B → A
```

This is a **wait cycle**. Databases typically have deadlock detection/resolution (such as picking one transaction as a *deadlock victim* and rolling it back), though details depend on the DBMS.

### 2.1. Deadlock vs ordinary lock wait

**Simple lock wait:**

```text
A holds #10
B waits #10
A commits
B obtains #10
```

B can continue immediately once A finishes. There is no wait cycle.

**Deadlock:**

```text
A holds #10, waits #20
B holds #20, waits #10
```

Neither transaction voluntarily releases its held lock before acquiring the next lock. A cycle-breaking mechanism is needed.

### 2.2. Deadlock vs timeout

**Lock timeout** means an operation waiting for a lock exceeded the enforced wait limit. It can happen even with **no wait cycle**.

**Deadlock detection** identifies dependency cycles between transactions. The database can proactively roll back one side without waiting for the full timeout to expire.

| Situation | Wait cycle? | Possible outcome |
|---|---|---|
| B waits for A editing one record | No | B continues after A commits, or times out |
| A waits for B, B waits for A | Yes | Database detects deadlock, picks victim |
| A runs a very slow query without waiting on B | Not necessarily | Query timeout, not necessarily deadlock |
| Many transactions contend on one hot row in the same order | Does not by itself create a two-lock cycle | Lock contention, high latency |

**Reducing deadlocks does not mean eliminating lock contention or timeouts.**

## 3. The ABBA pattern: the most common cause

Suppose there are two accounts:

```text
Account#10: balance = 1,000
Account#20: balance =   500
```

Two transactions:

- A transfers 100 from #10 to #20.
- B transfers 50 from #20 to #10.

An implementation prone to deadlocks is **always locking the source account first and destination second**.

### 3.1. Risky code

```java
@Transactional
public void transfer(long fromId, long toId, BigDecimal amount) {

    Account from = em.find(
        Account.class,
        fromId,
        LockModeType.PESSIMISTIC_WRITE
    );

    Account to = em.find(
        Account.class,
        toId,
        LockModeType.PESSIMISTIC_WRITE
    );

    from.debit(amount);
    to.credit(amount);
}
```

Business intent is clear, yet lock order depends on the request's **source/destination roles**.

Transaction A:

```text
lock #10
lock #20
```

Transaction B:

```text
lock #20
lock #10
```

If the two transactions interleave at the right moment, a wait cycle forms.

### 3.2. Detailed timeline

| Time | Transaction A: 10 → 20 | Transaction B: 20 → 10 |
| --- | --- | --- |
| t1 | Locks #10 | |
| t2 | | Locks #20 |
| t3 | Waits for #20 held by B | |
| t4 | | Waits for #10 held by A |
| t5 | **Wait cycle A ↔ B** | **Wait cycle B ↔ A** |
| t6 | Database may pick a victim | Remaining transaction proceeds after lock release |

The final state can remain consistent after one side rolls back, yet requests fail, latency rises, and retries add extra load.

### 3.3. Why can valid business logic still deadlock?

Both A and B check balances and update both accounts accurately if run sequentially. A deadlock does not necessarily prove the debit/credit math is wrong. It is a **resource ordering coordination bug** under concurrent execution.

Therefore, separate:

1. **Business invariants:** total balance conservation, non-negative balances, no duplicate transfers.
2. **Locking strategy:** which records must be locked, and in what order.
3. **Transaction policy:** when to begin, commit, roll back, and retry.
4. **Performance:** shortening lock hold times, avoiding hot rows and unnecessary queries.

## 4. Principle of locking in global order

Given a group of resources of the same type and an identifier with a total order—such as ascending Account ID—every transaction must:

1. Determine the **set of IDs to operate on**.
2. Normalize and deduplicate IDs.
3. Sort by a **shared rule**.
4. Acquire locks in that order.
5. Only after acquiring all locks, check business conditions and update state.
6. End the transaction as early as possible.

For two accounts:

```text
firstId  = min(fromId, toId)
secondId = max(fromId, toId)
```

Both transactions A and B execute:

```text
lock #10
lock #20
```

### 4.1. Why does this eliminate the ABBA cycle?

If A already holds lock #10, B wanting #10 must wait **before having a chance to acquire #20**.

```text
A: lock #10 -> lock #20 -> commit
B: wait #10 -> lock #10 -> lock #20 -> commit
```

In this sequence, B does not hold #20 for A to wait on, so **the A↔B cycle on those two accounts cannot form**.

### 4.2. Global order does not have to be ascending ID

You can pick:

- Ascending ID.
- Descending ID.
- Resource type then ID.
- Tenant ID, aggregate type, aggregate ID.
- Partition ID then record ID.

What matters is that **all code paths follow the exact same defined rule**, not whether it is ascending or descending.

### 4.3. "Global" matters more than "consistent within one method"

If method A sorts IDs ascending while method B in another module still locks source first, the system can still create ABBA.

Likewise, if the Java service uses ascending order while a stored procedure, scheduler, or ETL job locks in reverse order, deadlocks can still happen.

The rule must be shared across:

- API requests.
- Scheduled jobs.
- Message consumers.
- Batch processing.
- Native SQL/JDBC paths.
- Stored procedures.
- Other services writing to the same database.

## 5. JPA model: two accounts and a transfer

To focus on pessimistic locking, the example uses a simple entity.

### 5.1. Account entity

```java
package com.example.banking;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    private Long id;

    @Column(nullable = false, length = 3)
    private String currency;

    @Column(
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal balance;

    @Version
    private Long version;

    protected Account() {
    }

    public Long getId() {
        return id;
    }

    public String getCurrency() {
        return currency;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public void debit(BigDecimal amount) {
        requirePositive(amount);

        if (balance.compareTo(amount) < 0) {
            throw new InsufficientFundsException(
                "Insufficient account balance"
            );
        }

        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    private static void requirePositive(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }
    }

    public static final class InsufficientFundsException
            extends RuntimeException {

        public InsufficientFundsException(String message) {
            super(message);
        }
    }
}
```

`@Version` can be combined with pessimistic locking to support version control per JPA, yet **the goal of this lesson is not catching optimistic lock exceptions**. This lesson focuses on **ordering `PESSIMISTIC_WRITE` locks**. Even when an entity has `@Version`, physical lock wait cycles can still happen if lock acquisition order is inconsistent.

### 5.2. Illustrative DDL

PostgreSQL example:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    currency CHAR(3) NOT NULL,
    balance NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_account_balance_nonnegative
        CHECK (balance >= 0)
);
```

Suppose both accounts share the same currency:

```text
Account#10, USD, 1000.00
Account#20, USD,  500.00
```

Production systems also need a ledger, transfer request IDs, statuses, and reconciliation. Those are discussed later; the basic example focuses purely on locking two Accounts.

## 6. Wrong way: locking in source → destination order

```java
public void transfer(
        EntityManager em,
        long fromId,
        long toId,
        BigDecimal amount) {

    Account from = em.find(
        Account.class,
        fromId,
        LockModeType.PESSIMISTIC_WRITE
    );

    Account to = em.find(
        Account.class,
        toId,
        LockModeType.PESSIMISTIC_WRITE
    );

    from.debit(amount);
    to.credit(amount);
}
```

Using `PESSIMISTIC_WRITE` fits the goal of protecting the accounts, yet **choosing lock order by `from`/`to` role** is risky.

### 6.1. Two concurrent requests

```text
transfer(10, 20, 100)
transfer(20, 10,  50)
```

The two transfers do not conflict in terms of **business argument ordering**, yet they conflict in **lock ordering**.

### 6.2. Do not fix with sleep()

An unreliable approach:

```java
Account from = lock(fromId);
Thread.sleep(50);
Account to = lock(toId);
```

Sleeping can **increase** how long the first lock is held and widen the deadlock window. It does not establish a shared ordering rule.

### 6.3. Do not fix by raising lock timeout

Increasing lock timeout can make requests wait longer; it does not eliminate the wait cycle. The database deadlock detector will still have to roll back a victim.

**Fixing the order** is the right structural remedy for ABBA. Timeout/retry are complementary recovery mechanisms.

## 7. Right way: normalize ID order before acquiring locks

A transfer transaction between two accounts can lock in ascending ID order:

```java
long firstId = Math.min(fromId, toId);
long secondId = Math.max(fromId, toId);

Account first = em.find(
    Account.class,
    firstId,
    LockModeType.PESSIMISTIC_WRITE
);

Account second = em.find(
    Account.class,
    secondId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Only after acquiring both locks, map back to roles:

```java
Account from =
    fromId == firstId ? first : second;

Account to =
    toId == firstId ? first : second;
```

Then:

```java
from.debit(amount);
to.credit(amount);
```

**Lock order depends on IDs, not source/destination roles.**

### 7.1. Clearly separate "lock order" from "transfer direction"

A transfer is a directed relationship:

```text
from -> to
```

Lock order, however, is a technical rule:

```text
min(ID) -> max(ID)
```

Never reverse business direction just because you sorted the locks. Transferring from #20 to #10 must still debit #20 and credit #10, even though #10 is locked first.

### 7.2. Handling self-transfer

If `fromId == toId`, both IDs refer to the exact same entity. Check the business rule before acquiring locks:

```java
if (fromId == toId) {
    throw new IllegalArgumentException(
        "Source and destination must differ"
    );
}
```

Do not lock the same entity twice assuming they are two separate resources. Some domains might allow internal same-account transfers, in which case use a dedicated branch rather than meaningless debit/credit pairs.

### 7.3. Handling non-existent IDs

`em.find(...)` can return `null` if the entity does not exist; not every lookup locks a valid entity.

```java
if (first == null || second == null) {
    throw new IllegalArgumentException(
        "Account does not exist"
    );
}
```

Inside a transaction, concurrent row deletion/modification also depends on DBMS isolation/locking semantics. Handle errors cleanly; never proceed on `null`.

## 8. Complete resource-local Java SE service

The snippet below illustrates a unit of work managed with `EntityManagerFactory` and `EntityTransaction`. Each invocation creates its own transaction, locks both accounts by ID, and then updates balances.

```java
package com.example.banking;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

public final class BankTransferService {

    private final EntityManagerFactory emf;

    public BankTransferService(
            EntityManagerFactory emf) {
        this.emf = Objects.requireNonNull(emf);
    }

    public void transfer(
            long fromId,
            long toId,
            BigDecimal amount) {

        if (fromId <= 0 || toId <= 0) {
            throw new IllegalArgumentException(
                "Invalid account ID"
            );
        }
        if (fromId == toId) {
            throw new IllegalArgumentException(
                "Cannot transfer to same account"
            );
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                long firstId =
                    Math.min(fromId, toId);

                long secondId =
                    Math.max(fromId, toId);

                // Lock order is always ascending ID.
                Account first = em.find(
                    Account.class,
                    firstId,
                    LockModeType.PESSIMISTIC_WRITE
                );

                Account second = em.find(
                    Account.class,
                    secondId,
                    LockModeType.PESSIMISTIC_WRITE
                );

                if (first == null || second == null) {
                    throw new IllegalArgumentException(
                        "Account not found"
                    );
                }

                Account from =
                    fromId == firstId ? first : second;

                Account to =
                    toId == firstId ? first : second;

                if (!from.getCurrency()
                        .equals(to.getCurrency())) {
                    throw new IllegalArgumentException(
                        "Currency mismatch"
                    );
                }

                from.debit(amount);
                to.credit(amount);

                // Sync changes within transaction.
                em.flush();

                // Transaction locks released when DB finishes
                // transaction per matching semantics.
                tx.commit();

            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackEx) {
                        ex.addSuppressed(rollbackEx);
                    }
                }

                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

### 8.1. Key properties

1. Input is validated before opening the transaction.
2. Does not lock `fromId` first and `toId` second.
3. Both `em.find(..., PESSIMISTIC_WRITE)` calls happen **sequentially** by ID.
4. Debit/credit roles are resolved **after** acquiring locks.
5. No network calls happen between lock acquisitions.
6. `flush()` and `commit()` sit inside a block that rolls back on error.
7. `EntityManager` is closed in `finally`.

### 8.2. Why not call em.flush() between the two locks?

Suppose the persistence context already contained prior pending changes. A flush or auto-flush could execute SQL DML and acquire extra locks **before the application completes the intended lock order**.

A clean design is:

```text
Begin transaction
    |
Lock all resources in order
    |
Validate state
    |
Apply changes
    |
Flush / commit
```

Do not modify multiple entities and only then try to "lock in order" afterward; by then the transaction may already hold locks from earlier SQL.

### 8.3. Balance controls and idempotency must be handled separately

This sample code ensures a consistent transfer between two accounts within its managed state. It **does not solve**:

- Duplicate transfer requests from client retries.
- The same business transfer executed twice across two requests.
- Fees, exchange rates, or rounding.
- Ledger postings and auditing.
- External payment gateways.
- Regulatory/reconciliation rules.

A real financial system must have a **unique transfer request ID** and appropriate ledger/constraints to prevent duplicate transfers. Lock ordering is only one part of data protection.

## 9. Why is sequential locking better than an IN query with ORDER BY?

A seemingly equivalent approach:

```jpql
SELECT a
FROM Account a
WHERE a.id IN :ids
ORDER BY a.id ASC
```

with:

```java
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
```

The query has `ORDER BY a.id`, yet you must distinguish:

- **The order rows are returned** to the application.
- **The order the database actually acquires locks** while executing the plan.

These two **are not necessarily identical**.

### 9.1. ORDER BY is not a portable lock-order guarantee

The database optimizer can:

- Scan an index/heap in a different order.
- Collect/lock rows before sorting the output.
- Pick a different plan depending on statistics/parameters.
- Take additional locks on related indexes/foreign keys.
- Apply the SQL locking clause in a DBMS/provider-specific way.

Thus **JPQL `ORDER BY` does not guarantee physical lock acquisition order** for a bulk locking query across all DBMSs.

### 9.2. Acquiring locks one ID at a time in sorted order

Application-controlled approach:

```java
for (Long id : sortedIds) {
    Account account = em.find(
        Account.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
    // Keep reference to locked account.
}
```

One call per ID issues a clearer request sequence. For suitable models/DBMSs, it reduces the risk of inverting root entity lock order compared to a set-based query.

**Still not an absolute guarantee:** the provider can use its own execution strategy, and the database still has secondary locks, triggers, constraints, index locks, or lock escalation. Verify on the target DBMS.

### 9.3. When is a batch locking query appropriate?

An `IN` query with `ORDER BY` can cut round trips drastically when thousands of rows are needed. If you must optimize that way:

- Know the exact SQL generated by the provider.
- Inspect the DBMS query plan/lock acquisition behavior.
- Measure actual deadlock rates.
- Have a rollback/retry mechanism.
- Never use an arbitrary input list order as an implicit order.

This is a **trade-off between order control and round-trip cost**, not a choice to make just because the query returns sorted rows.

## 10. Locking N resources in a consistent order

Example processing a batch of multiple accounts:

```text
Input IDs: [40, 10, 30, 10, 20]
```

Steps needed:

1. Reject null/invalid IDs per contract.
2. Deduplicate.
3. Sort.
4. Lock each ID in order.

```text
Normalized IDs: [10, 20, 30, 40]
Lock sequence:   10 → 20 → 30 → 40
```

### 10.1. Java helper

```java
import jakarta.persistence.*;
import java.util.*;

public final class OrderedAccountLocker {

    public Map<Long, Account> lockAll(
            EntityManager em,
            Collection<Long> requestedIds) {

        Objects.requireNonNull(em);
        Objects.requireNonNull(requestedIds);

        List<Long> ids = requestedIds.stream()
            .map(id -> Objects.requireNonNull(
                id, "Account ID must not be null"
            ))
            .distinct()
            .sorted()
            .toList();

        Map<Long, Account> locked = new LinkedHashMap<>();

        for (Long id : ids) {
            Account account = em.find(
                Account.class,
                id,
                LockModeType.PESSIMISTIC_WRITE
            );

            if (account == null) {
                throw new IllegalArgumentException(
                    "Account missing: " + id
                );
            }

            locked.put(id, account);
        }

        return locked;
    }
}
```

Assumes `Account`/`EntityManager` classes are defined. The helper **does not begin/commit transactions**: the caller must own an active transaction so all locks live together until the end of the unit of work.

### 10.2. Why is distinct() necessary?

If input contains duplicate IDs, locking the same record again usually brings no benefit, while it can:

- Make code harder to follow.
- Break business logic if "each input item" is treated as a unique resource.
- Increase operations/provider calls.

**Deduplicating locks** does not mean **deduplicating business lines**. If a batch command has two lines with the same account ID and each carries an amount to apply, aggregate/sum/apply business semantics separately rather than silently dropping valid entries.

### 10.3. Why must sorted() be deterministic?

For `Long`, natural ordering gives a clear order. For composite keys or UUIDs, define one stable comparator shared across all services.

Do not rely on:

- `HashMap`/`HashSet` iteration order.
- Client JSON array order.
- Database return order without `ORDER BY`.
- "Whichever row was selected first" per business case.

### 10.4. What if there are multiple tenants?

An ID may only be unique within a tenant. Resources must be identified by a **complete identifier**:

```text
(tenantId, accountId)
```

The rule can sort by `tenantId`, then `accountId`. More importantly, queries and authorization must filter the tenant properly; sorting does not replace permission checks or prevent cross-tenant access.

## 11. Global ordering across multiple entity types

An inventory transfer workflow may touch:

- `Warehouse`.
- `InventoryBalance`.
- `Reservation`.
- `Order`.
- `AuditLog`.

Sorting IDs within each entity type is not enough if different use cases **lock different types in opposite order**.

Example:

```text
Transaction A:
  lock Warehouse#1
  lock InventoryBalance#10

Transaction B:
  lock InventoryBalance#10
  lock Warehouse#1
```

Even with only one ID per type, an ABBA cycle occurs because **cross-type order** is inconsistent.

### 11.1. Define order by type, then by ID

An example policy:

```text
1. Warehouse (sorted by warehouseId)
2. InventoryBalance (sorted by warehouseId, productId)
3. Order (sorted by orderId)
4. Reservation (sorted by reservationId)
```

Every transaction touching these resources must follow a compatible order.

Note: the policy table above is an **example design convention**, not an order mandated by JPA. A real system must identify its own resource groups and update paths.

### 11.2. Resources with composite keys

If an inventory balance is identified by:

```text
(warehouseId, productId)
```

then consistent ordering is:

```text
compare warehouseId, then productId
```

Do not use unstable comparisons like `key.toString()` if representations differ across services or languages.

### 11.3. Avoiding reverse-order cycles from higher-level workflows

Suppose `OrderConfirmationService` locks Order then Inventory, while `InventoryAdjustmentService` locks Inventory then Order. Two opposing transactions can deadlock.

Fixing this is not just editing one method. Align:

- Application-level conventions.
- Repository queries.
- Stored procedures and triggers.
- Batch jobs.
- Flush timing.
- Creation/update order of auxiliary records.

## 12. Do not hold locks while doing non-database work

A common mistake:

```text
BEGIN
LOCK Account#10
Call external currency API (500 ms)
LOCK Account#20
Call notification service (800 ms)
UPDATE + COMMIT
```

During the 1.3 seconds of network calls, the first lock remains held and other transactions must wait.

### 12.1. Move preparatory work before locking

```text
Validate input
Compute amount / currency rules
Call read-only external services if truly required
BEGIN
LOCK #10
LOCK #20
Check latest balances / invariants
Update both accounts
COMMIT
Send notification asynchronously after commit
```

Checks depending on **mutable data** (such as available balance) must still be verified **after locking** rather than relying solely on a prior snapshot.

### 12.2. Side effects do not roll back with the database

If you call a payment gateway or send an email inside a transaction and a deadlock victim rolls back, the external side effect has already happened.

Possible solutions include:

- Transactional outbox.
- Idempotency keys.
- Pending/stateful workflows.
- Sagas when coordinating multiple systems.

**Reducing deadlocks via lock ordering does not protect the application from duplicate or non-rollbackable side effects.**

### 12.3. Lock hold duration

From acquiring the first lock until commit/rollback, avoid:

- Long network I/O.
- Unnecessary file I/O.
- Heavy computation loops.
- Waiting on user interaction.
- Sleeping/backing off.
- Response rendering/serialization.
- Reading unnecessary data.

**Acquire locks as late as safely possible and end transactions as soon as work is done**—a rule complementary to lock ordering.

## 13. Auto-flush can disrupt the intended order

The JPA persistence context performs dirty checking. Under `FlushModeType.AUTO`, certain query operations can cause the provider to auto-flush pending changes when needed.

Example:

```java
Account a = em.find(Account.class, 20L);
a.credit(amount);

// Later attempt to lock #10 and #20 in order.
Account first = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_WRITE
);
```

If the transaction already executed DML for #20 before acquiring lock #10, the "always lock #10 first" strategy **is no longer upheld across all acquired locks**.

### 13.1. "Lock before mutate" rule

When using explicit lock ordering:

```text
Determine IDs
    |
Sort IDs
    |
Acquire pessimistic locks in order
    |
Validate latest state
    |
Mutate managed entities
    |
Flush once as needed
    |
Commit
```

Do not mutate entities in the same lock domain before acquiring all locks the operation depends on.

### 13.2. Flush order can still differ from Java setter order

Even if you call:

```java
account10.debit(...);
account20.credit(...);
```

the provider may batch or reorder SQL UPDATEs under its own rules. Modifying Java objects in a given order **is not a guarantee of JDBC statement order**.

Acquiring locks **before mutating**, in global order, controls lock order on main rows better than trying to guess provider flush order.

### 13.3. Queries themselves can trigger secondary SQL

Loading entities with `EAGER` relationships, triggers, or database constraints can touch extra rows/indexes. This explains why application-level ordering rules only **reduce**, rather than eliminate, deadlocks at every layer.

## 14. Why can't you promise "zero deadlocks"?

Even if every code path owned by your team sorts locks in ascending ID order, deadlocks can still happen due to other lock sources.

### 14.1. SQL optimizer and query plans

A statement:

```sql
UPDATE accounts
SET balance = ...
WHERE id IN (10, 20);
```

does not guarantee the database takes all row/index locks in `10 → 20` order. Execution plans can vary with statistics/indexes.

### 14.2. Indexes and secondary structures

Updating an indexed column may require locking or updating multiple index structures. Two transactions operating on different rows can still contend on index pages or metadata structures depending on the DBMS.

### 14.3. Foreign keys and constraints

INSERT/UPDATE on a child table may check FKs pointing to a parent. Constraint-related locks can enter the wait-for graph outside the entities directly locked by Java code.

### 14.4. Triggers and stored procedures

A trigger updating another table can acquire locks in an order incompatible with the application. Global lock order must account for database-side writers.

### 14.5. Lock escalation

Some DBMSs escalate locks from many row/page locks to coarser granularity under load. This introduces new contention not captured by ID ordering.

### 14.6. Range/predicate locks

At certain isolation levels/DBMSs, range or conditional queries acquire extra locks protecting ranges/predicates. Entity ID order does not describe all such resources.

### 14.7. Concurrent DDL/maintenance

Schema migrations, index maintenance, or administrative tasks can take locks unaccounted for by a transfer service.

### 14.8. Why still do it?

Because **ABBA from reversed lock order** is a common, understandable, and easily fixable deadlock cause. Global ordering removes a specific class of wait cycles across controlled resources. Remaining deadlocks are handled via DBMS observability, transaction rollback, and complementary design.

## 15. PESSIMISTIC_READ, PESSIMISTIC_WRITE, and PESSIMISTIC_FORCE_INCREMENT

JPA provides pessimistic lock modes:

```java
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
LockModeType.PESSIMISTIC_FORCE_INCREMENT
```

### 15.1. PESSIMISTIC_READ

Requests protecting entity reads under pessimistic read-lock semantics. Physical lock details and coexistence with other locks depend on the DBMS/provider.

Example:

```java
Account account = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_READ
);
```

### 15.2. PESSIMISTIC_WRITE

Requests a lock protecting read/write operations intending to update:

```java
Account account = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_WRITE
);
```

This is the main mode in the money-transfer example.

### 15.3. PESSIMISTIC_FORCE_INCREMENT

Similarly requests a pessimistic lock with update intent and adds **force version increment** semantics when the entity is suitably versioned.

```java
Account account = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

Do not use force-increment merely to prevent deadlocks; it can generate extra writes/version changes. Choose the mode by data protection goal, then manage lock ordering.

### 15.4. Lock mode does not replace global order

Whether using `PESSIMISTIC_READ` or `PESSIMISTIC_WRITE`, if transaction A takes X then Y while B takes Y then X, certain lock combinations or *lock upgrades* can still deadlock.

Order and lock mode are **two separate design dimensions**.

## 16. Lock upgrades and the read-first, write-later strategy

A scenario:

```text
Transaction A:
  read-lock #10
  read-lock #20
  later request write-lock #10

Transaction B:
  read-lock #10
  read-lock #20
  later request write-lock #10
```

Two transactions both holding shared/read locks can create a wait cycle when both try to upgrade to write/exclusive locks, depending on DBMS and lock semantics.

### 16.1. Lock appropriately from the start

If you know the workflow will modify the rows, usually acquire `PESSIMISTIC_WRITE` in consistent order right during the locking phase, instead of taking read locks and upgrading in bulk later.

### 16.2. Do not use write locks overly broadly

The opposite is also important: never write-lock an entire entity list just to read it. Write locks reduce concurrency.

Decision guide:

- Consistent read-only → look at isolation and read locks.
- Will update → consider appropriate write locks.
- Need to check then update multiple rows → lock only resources truly protecting the invariant, in a shared order.

## 17. Lock ordering when creating and deleting

Not every resource involved in locking already exists.

For example, creating a new Reservation may:

1. Lock Product.
2. Check stock.
3. Insert Reservation.
4. Update Inventory.
5. Insert Audit.

`INSERT` and `DELETE` can take extra locks on indexes/FKs even though the app could not `find(..., PESSIMISTIC_WRITE)` a non-existent row.

### 17.1. Rule for existing entities

When root entities need protection, lock them in the defined order **before** creating/deleting dependent child entities, where semantics permit.

### 17.2. Rule for additional DML operations

Global ordering design should encompass all tables touched by actual DML—not only explicit pessimistic lock API calls.

Example:

```text
1. Lock Warehouse
2. Lock Product / InventoryBalance
3. Validate
4. Insert Reservation
5. Insert Audit
6. Commit
```

If a batch job instead does:

```text
Insert Audit
Lock InventoryBalance
Lock Warehouse
```

and the Audit insert takes dependent FK/index locks, it can introduce another source of contention/wait cycles.

### 17.3. You cannot lock a non-existent row with find()

`em.find(Entity.class, id, PESSIMISTIC_WRITE)` returns `null` when the entity does not exist. In some use cases, you need to protect **non-existence** (e.g., "create at most one reservation"). Row-locking a non-existent record does not suffice.

Additional tools needed:

- Unique constraints.
- Appropriate isolation/range locking.
- Locking an existing aggregate/root.
- Atomic `INSERT` with conflict handling.
- DBMS-specific advisory locks if truly appropriate.

Lock ordering solves one class of problems; uniqueness on insert is a separate problem.

## 18. Lock timeout and deadlock handling in JPA

Pessimistic locking can throw exceptions such as:

- `jakarta.persistence.PessimisticLockException`.
- `jakarta.persistence.LockTimeoutException`.
- `jakarta.persistence.PersistenceException` or framework/provider-wrapped exceptions.
- `RollbackException` if a transaction fails at commit.

### 18.1. PessimisticLockException

Under the JPA contract, `PessimisticLockException` pertains to pessimistic locking failures causing a **transaction-level rollback**.

Never continue and commit a transaction that failed in this way.

### 18.2. LockTimeoutException

`LockTimeoutException` describes a lock failure resulting in a **statement-level rollback** in JPA. It may not automatically mark the entire transaction rollback-only per matching semantics.

However, never conclude:

> "Just catch `LockTimeoutException` and you can continue any workflow in the same transaction."

Because:

- The DBMS and provider may set a different transaction state based on the actual error.
- The unit of work may already hold other state/locks and no longer preserve business invariants.
- Framework transaction rules may mark rollback if an exception escapes an interceptor.
- Some vendor errors are wrapped differently from the expected JPA exception.

**The safe policy for multi-row money transfers is rolling back the entire failed attempt and deciding whether to retry in a new transaction.**

### 18.3. Lock timeout hint

JPA provides the standard hint:

```java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout",
    1000
);

Account account = em.find(
    Account.class,
    10L,
    LockModeType.PESSIMISTIC_WRITE,
    properties
);
```

Values are normally expressed in **milliseconds** per the JPA hint contract, though **exact enforcement or ignoring the hint depends on the provider/DBMS**. Do not treat `1000` as an absolute wait guarantee across all environments.

The snippet requires `java.util.Map` and Jakarta Persistence imports, and the caller must have an appropriate transaction.

### 18.4. Timeouts do not replace lock ordering

If deadlocks persist, raising timeouts only increases latency or wait duration in certain scenarios. Prioritize fixing lock order and reducing lock hold times.

## 19. Handling deadlock victims and retries

Even with global ordering applied, a recovery policy is still needed because:

- The DBMS may still take auxiliary locks.
- Stored procedures/triggers may use another order.
- The query optimizer may change execution plans.
- Multiple use cases might not yet comply with the same policy.

When the database picks a deadlock victim, **the victim's transaction is rolled back or uncommittable** per database/driver rules. The application must detect the error, roll back / let the transaction manager handle it, and then consider retrying.

### 19.1. Retry the entire unit of work

Do not retry only:

```java
em.find(Account.class, secondId, PESSIMISTIC_WRITE);
```

inside the failed transaction. Retry as:

```text
New transaction
  -> Determine resource IDs
  -> Lock in global order
  -> Re-check balances and business rules
  -> Apply all modifications
  -> Flush/commit
```

### 19.2. Do not equate every lock exception with deadlock

`PessimisticLockException`, `LockTimeoutException`, and vendor exceptions have distinct semantics. A deadlock may be wrapped in `PersistenceException` or Spring `DataAccessException`. Classify **for the specific provider/driver/DBMS**, verified with tests, rather than relying on one class name.

### 19.3. Do not retry infinitely

A policy may allow a few attempts with external backoff/jitter. Still, if a hot row is continuously contended, excessive retries can worsen congestion.

### 19.4. Idempotency before retrying transfers

This is the most critical point in financial workflows:

If the client is unsure whether the first request committed due to a lost connection right at response time, retrying without an **idempotency key** can transfer money twice.

Every business transfer should carry a unique request/transfer ID protected by a DB constraint and managed alongside the transaction/ledger.

Deadlock victims typically roll back, yet a general retry mechanism must not confuse **known rollback** with **unknown commit outcome**.

## 20. Spring @Transactional: ordered locking

In Spring Data JPA, an example service:

```java
package com.example.banking;

import jakarta.persistence.*;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transfer(
            long fromId,
            long toId,
            BigDecimal amount) {

        if (fromId <= 0 || toId <= 0 || fromId == toId) {
            throw new IllegalArgumentException(
                "Invalid account pair"
            );
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        Account first = em.find(
            Account.class,
            firstId,
            LockModeType.PESSIMISTIC_WRITE
        );

        Account second = em.find(
            Account.class,
            secondId,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (first == null || second == null) {
            throw new IllegalArgumentException(
                "Account not found"
            );
        }

        Account from =
            fromId == firstId ? first : second;
        Account to =
            toId == firstId ? first : second;

        if (!from.getCurrency().equals(to.getCurrency())) {
            throw new IllegalArgumentException(
                "Currency mismatch"
            );
        }

        from.debit(amount);
        to.credit(amount);
    }
}
```

The transaction interceptor manages commit/rollback when the method is invoked properly through the Spring proxy and transaction manager.

### 20.1. Why not call getTransaction()?

With a Spring/container-managed `EntityManager`, do not call:

```java
em.getTransaction().begin();
```

to replace the transaction manager. Use `@Transactional` or appropriate programmatic transactions.

### 20.2. Errors can appear after the method returns

The JPA provider may emit SQL UPDATE/flush at commit time. Therefore, deadlocks or constraint violations can occur **when the transaction interceptor completes the invocation**, not necessarily at `find` or setters.

If retries are needed, the coordinator must wrap **the entire transactional call including commit**, not just try/catch one repository line.

### 20.3. Self-invocation and proxies

In Spring proxy-based transaction mode, calling `this.transfer(...)` within the same bean can bypass the transaction interceptor. Lock calls can then happen outside the intended transaction and fail or fail to hold locks properly.

Ensure transactional methods are invoked via proxies or use appropriate transaction management.

## 21. Spring retry: a new transaction per attempt

A clean structure:

```text
TransferRetryCoordinator (no outer transaction)
     |
     +-- attempt 1
     |      TransferTransactionalWorker.transferOnce()
     |      begin -> lock -> mutate -> commit/rollback
     |
     +-- attempt 2 (only if retryable)
            TransferTransactionalWorker.transferOnce()
            begin -> lock -> mutate -> commit/rollback
```

**Do not** wrap the entire retry loop in one `@Transactional` and try to continue after a deadlock victim; the transaction is already rolled back or rollback-only.

### 21.1. Worker executing one attempt

```java
@Service
public class TransferTransactionalWorker {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transferOnce(
            long fromId,
            long toId,
            BigDecimal amount) {

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        Account first = em.find(
            Account.class,
            firstId,
            LockModeType.PESSIMISTIC_WRITE
        );

        Account second = em.find(
            Account.class,
            secondId,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (first == null || second == null) {
            throw new IllegalArgumentException(
                "Account missing"
            );
        }

        Account from =
            firstId == fromId ? first : second;
        Account to =
            secondId == toId ? second : first;

        from.debit(amount);
        to.credit(amount);
    }
}
```

This fragment illustrates transaction boundaries; a real service also validates inputs, currencies, authorization, and idempotency. In the example, picking `to` via `secondId == toId` is equivalent to picking the remaining account since caller checks already ensure the two IDs differ.

### 21.2. Coordinator deciding retries

```java
@Service
public class TransferRetryCoordinator {

    private final TransferTransactionalWorker worker;
    private final DatabaseFailureClassifier classifier;

    public TransferRetryCoordinator(
            TransferTransactionalWorker worker,
            DatabaseFailureClassifier classifier) {
        this.worker = worker;
        this.classifier = classifier;
    }

    public void transfer(
            long fromId,
            long toId,
            BigDecimal amount) {

        int maxAttempts = 3;

        for (int attempt = 1;
                attempt <= maxAttempts;
                attempt++) {

            try {
                worker.transferOnce(
                    fromId, toId, amount
                );
                return;
            } catch (RuntimeException ex) {
                if (!classifier.isRetryableDeadlock(ex)
                        || attempt == maxAttempts) {
                    throw ex;
                }
                // Next attempt uses a new transaction.
            }
        }
    }
}
```

`DatabaseFailureClassifier` here is an application-built interface/service tailored to the **exact DBMS/driver/provider**; there is no complete portable classifier relying solely on standard exception classes.

### 21.3. Conditions for the example's transaction handling to be valid

- The coordinator must not run inside an outer transaction that all attempts share.
- The worker must be invoked through a separate Spring bean/proxy.
- Each `transferOnce` must finish its transaction before returning control.
- The classifier must not treat every database error as a deadlock.
- An idempotency policy must exist for business transfers.
- After a deadlock, never reuse entities/proxies from the failed attempt.

If an outer transaction exists, design propagation/transaction boundaries carefully; `REQUIRES_NEW` is not free because it can create commits independent of the outer workflow.

## 22. Both Java SE and Spring require rollback on error

A pessimistic lock error can leave a transaction uncommittable depending on exception and DBMS. Even though `LockTimeoutException` under JPA semantics may only roll back a statement, a multi-account business transfer **should usually roll back the entire attempt** to prevent inconsistent state.

### 22.1. Resource-local

```java
try {
    tx.begin();
    doBusinessWithOrderedLocks(em);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This is a minimal pattern; production code should preserve the original exception if rollback also fails, and close the `EntityManager`.

### 22.2. Spring/JTA

Let exceptions propagate out of the transaction interceptor to roll back per the configured policy. Do not catch and return success inside a failed transaction.

### 22.3. Do not use clear() to release locks

`EntityManager.clear()` detaches entities and can discard pending changes, yet does not commit/roll back the transaction. It **is not an API for releasing database locks** on an unfinished transaction.

## 23. Lock ordering in queries with business priorities

A frequent question:

> "Business rules want high-priority orders processed first. Must we acquire locks by priority instead of by ID?"

**Business processing order** and **lock acquisition order** do not need to be the same.

A batch can:

1. Gather the orders to process.
2. Lock the orders in ascending ID order.
3. Once all locks are held, process them in business priority order.
4. Commit.

However, ensure priority processing **does not issue additional major lock requests in a conflicting reverse order**.

### 23.1. Do not let business order implicitly dictate lock order

Example:

```java
for (Order order : ordersSortedByPriority) {
    em.lock(order, PESSIMISTIC_WRITE);
}
```

Priorities can change between requests, and two batches can have different orders. This does not ensure a global ID-based order.

### 23.2. Lock all then process

A clean way:

```java
List<Long> ids = ordersToProcess.stream()
    .map(Order::getId)
    .distinct()
    .sorted()
    .toList();

for (Long id : ids) {
    em.find(
        Order.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
}

// Then process in the appropriate business order.
```

If processing introduces a new child entity needing a lock, integrate it into the global ordering strategy if possible or restructure the transaction.

## 24. Another example: moving inventory between two warehouses

Model:

```text
InventoryBalance(warehouseId, productId, quantity)
```

A command:

```text
moveStock(sourceWarehouse=7,
          targetWarehouse=2,
          productId=101,
          quantity=5)
```

If code locks source warehouse before destination, opposing commands `7→2` and `2→7` can form ABBA.

### 24.1. Sorting composite keys

Define key:

```java
public record InventoryKey(
    long warehouseId,
    long productId
) implements Comparable<InventoryKey> {

    @Override
    public int compareTo(InventoryKey other) {
        int byWarehouse =
            Long.compare(warehouseId, other.warehouseId);

        if (byWarehouse != 0) {
            return byWarehouse;
        }

        return Long.compare(productId, other.productId);
    }
}
```

Given two keys:

```text
(2,101)
(7,101)
```

Always lock:

```text
(2,101) -> (7,101)
```

regardless of transfer direction.

### 24.2. Locking by composite ID

When `InventoryBalance` uses `@EmbeddedId InventoryKey`, you can call `em.find(InventoryBalance.class, key, PESSIMISTIC_WRITE)` in `Comparable` order. Exact entity/ID mappings must be defined separately; this example focuses on key comparison.

### 24.3. Do not skip invariant checks

After locking both balances:

- Verify source has sufficient quantity.
- Verify the two keys differ.
- Validate product/tenant.
- Subtract from source and add to target in the same transaction.
- Enforce constraints preventing negative quantities.
- Record movement entries per idempotency/business contracts.

Lock ordering reduces deadlocks; it does not replace these checks.

## 25. Limiting lock count and transaction size

A batch transaction locking 10,000 entities in ascending ID order avoids certain ABBA cycles, yet:

- Holds massive numbers of row locks.
- Increases wait times for other transactions.
- Can trigger lock escalation.
- Keeps connections/transactions open long.
- Widens rollback scope if a late step fails.

### 25.1. Split batches when business rules permit

If records are independent and do not require whole-batch atomicity, split into smaller units with clear idempotency/commits.

**Never split batches arbitrarily** if business rules demand all 10,000 rows update atomically. In that case, consider another architecture or throttle throughput.

### 25.2. Choose minimal lock scope

Lock only rows genuinely involved in the invariant. Do not read and `PESSIMISTIC_WRITE` an entire list just to edit a small subset.

### 25.3. Optimize indexes and queries

An unindexed query can scan many rows/tables and inflate lock counts. Creating indexes aligned with filters reduces execution time, though not every index speeds up every UPDATE: extra indexes also incur maintenance overhead.

## 26. Observing deadlocks from the database

When deadlocks occur, real data is needed to identify the wait cycle. Looking only at a Java stack trace is rarely enough.

Information sources depending on the DBMS:

- Deadlock graphs or deadlock diagnostics.
- Transaction/connection IDs.
- Running SQL statements.
- Involved tables/indexes/lock resources.
- Lock wait events.
- Query plans.
- Lock timeout/deadlock counters.
- Application trace/request/transfer IDs.

### 26.1. Describing an incident

Suppose logs show:

```text
T1: UPDATE accounts id=10
T2: UPDATE accounts id=20
T1: waiting on id=20
T2: waiting on id=10
```

This clearly indicates an ABBA cycle.

However, if logs only show:

```text
T1: UPDATE inventory_balance ...
T2: INSERT reservation ...
```

inspect actual locks (FKs/indexes/triggers) before concluding which ordering is wrong.

### 26.2. Do not guess lock order from Java source without verification

The JPA provider can flush in an order differing from Java property access. The SQL optimizer can take locks outside result-set order. For hard issues, use database telemetry to confirm the wait-for graph.

### 26.3. Which metrics should be recorded?

- Deadlocks per minute/hour.
- Lock wait time.
- Requests rolled back as deadlock victims.
- Retry attempts and success-after-retry.
- Transaction duration.
- Top related SQL statements.
- Hot entities/indexes.
- p95/p99 latency of write endpoints.

A lock-order change should be evaluated by **actual deadlock reduction and performance**, not merely because the code "looks sorted."

## 27. Testing deadlocks concurrently with two transactions

A unit test mocking `EntityManager` does not prove real SQL locks and wait cycles. You need **integration tests on the target DBMS**.

### 27.1. Two distinct tests

**Test A — Reproduce ABBA (wrong lock order):**

- Transaction A locks #10.
- Transaction B locks #20.
- A requests #20.
- B requests #10.
- Database may detect a deadlock or hit configured timeouts.

**Test B — Consistent ordering (ordered locks):**

- Transaction A requests #10 first, then #20.
- Transaction B also requests #10 first, then #20.
- B may wait for A at #10, without holding #20 in reverse order.
- Both complete sequentially if no other errors occur.

### 27.2. Why must out-of-order tests be cautious?

A test deliberately inducing a deadlock can **hang** or run long without proper timeouts/cleanup. Run it only in controlled test environments, never against production databases.

### 27.3. Pseudocode coordinating two threads

```text
Thread A:
  txA.begin()
  lock Account#10
  signal "A has 10"
  await "B has 20"
  lock Account#20
  txA.commit()

Thread B:
  txB.begin()
  lock Account#20
  signal "B has 20"
  await "A has 10"
  lock Account#10
  txB.commit()
```

This pseudocode explains the ABBA schedule. In real tests, use two independent EntityManagers/connections, timed synchronization primitives, and transaction cleanup in `finally`.

### 27.4. Testing standardized ordering

Do not place two barriers **after each thread acquires its first lock** if both try to lock #10: B must wait right at #10 and never reaches its barrier, causing the test itself to hang even though the code is correct.

Instead:

1. Let A start and hold #10.
2. Let B start and verify B is attempting #10 without holding #20.
3. Let A lock #20 and commit.
4. Verify B proceeds, locks #10 then #20, and commits.
5. Check final balances and recorded transfer count.

This test scenario avoids **artificial synchronization deadlocks** in the test harness.

### 27.5. Test on a real DB instead of an in-memory simulator

Lock semantics depend on DBMS and isolation, so a different-vendor in-memory database does not prove how production PostgreSQL/Oracle/SQL Server/MySQL behaves.

If using Testcontainers, pick the DBMS/version matching production, apply migrations, and configure safe timeouts.

### 27.6. Postconditions

After two successful transfers:

```text
Initial:
  A=1000
  B=500

Transfer 1:
  A -> B: 100

Transfer 2:
  B -> A: 50

Expected:
  A=950
  B=550
  Total=1500
```

In real business workflows, also check ledger entries and idempotency—not just "the test threw no deadlock exception."

## 28. Testing consistency of global ordering

In addition to concurrency tests, test invariants of the lock helper itself.

### 28.1. Both directions yield one order

```text
input (10,20) -> [10,20]
input (20,10) -> [10,20]
```

### 28.2. N IDs with duplicates

```text
input [9,3,9,1] -> [1,3,9]
```

### 28.3. Composite keys

```text
input [(7,2),(3,9),(3,1)] ->
      [(3,1),(3,9),(7,2)]
```

### 28.4. Ensure the full resource set is covered

If a transaction touches accounts #10, #20, and `FeeAccount#99`, the locking rule must include `FeeAccount` or a global resource order covering it. Checking only source/destination accounts is insufficient if a fee posting is written in the same transaction.

### 28.5. Do not acquire locks in helper methods in unexpected orders

If `transfer()` locks #10 and #20, yet `calculateFeeAndSave()` locks another table in an order creating ABBA with a batch job, global order can be violated deeper down the call stack.

Identify all repositories/services participating in the transaction.

## 29. Common misconceptions and mistakes

### Mistake 1 — Locking source then destination because it matches business flow

Opposing requests create ABBA.

**Right way:** Normalize lock order by ID or global comparator first.

### Mistake 2 — Thinking PESSIMISTIC_WRITE automatically eliminates deadlocks

`PESSIMISTIC_WRITE` coordinates data contention yet can still deadlock when acquiring multiple locks in opposite order.

### Mistake 3 — Sorting inside only one repository method

If another workflow reverses the order, wait cycles still occur.

**Right way:** a global convention across all relevant writers.

### Mistake 4 — Using HashSet iteration to decide lock order

`HashSet` guarantees no ascending order. Use an explicit comparator/sort.

### Mistake 5 — Using ORDER BY in an IN query and claiming the DB locks in that order

`ORDER BY` specifies output order, not a portable lock acquisition order guarantee.

### Mistake 6 — Mutating entities first and locking later

Pending changes/auto-flush may have already locked rows in another order.

### Mistake 7 — Assuming setter order dictates flush SQL order

The JPA provider can batch/reorder DML.

### Mistake 8 — Using sleep to avoid deadlocks

Sleeping inside a transaction lengthens lock hold time without removing wait cycles.

### Mistake 9 — Raising lock timeout to fix an ABBA cycle

Timeouts only end waits; they do not fix structural cycles.

### Mistake 10 — Catching deadlock and continuing in the old transaction

The victim transaction may already be rolled back or rollback-only. Finish the attempt and retry in a new transaction if safe.

### Mistake 11 — Retrying all lock errors indiscriminately

Deadlocks, lock timeouts, and constraint violations have different causes and semantics.

### Mistake 12 — Retrying money transfers without an idempotency key

If commit outcome is unclear, the same command may execute twice.

### Mistake 13 — Acquiring locks before calling an external API

Network delays prolong lock holding and contention.

### Mistake 14 — Locking only two root entities, ignoring FK/trigger/ledger locks

Auxiliary locks can create other wait cycles.

### Mistake 15 — Assuming ascending ID order guarantees zero deadlocks

Query optimizers, indexes, triggers, range locks, and other code paths can still deadlock.

### Mistake 16 — Locking all rows "just to be safe"

Over-broad locking increases contention and lock escalation; use proper scope.

### Mistake 17 — Calling em.clear() to release database locks

`clear()` only detaches persistence context state; it does not end the transaction.

### Mistake 18 — Calling @Transactional methods via this.method()

Spring proxy-based transaction interceptors may not run, altering boundaries unexpectedly.

### Mistake 19 — Using one EntityManager from multiple threads

`EntityManager` is not designed to be shared across concurrent threads; transaction and lock state can break. Each unit of work needs its own context.

### Mistake 20 — Relying solely on mock unit tests to prove deadlocks are gone

Mocks do not simulate DB lock managers or execution plans. Integration tests and real deadlock metrics are required.

## 30. Practice exercises

### Exercise 1 — Identifying ABBA

A holds lock #5 and waits on #9; B holds #9 and waits on #5.

**Answer:** There is an A↔B wait cycle. With a shared ascending-ID locking rule, both must request #5 before #9.

### Exercise 2 — Bidirectional transfers

```text
transfer(30, 10, 100)
transfer(10, 30, 50)
```

**Answer:** Both lock #10 then #30. Debit/credit roles still follow each request's direction.

### Exercise 3 — HashSet

Code uses:

```java
for (Long id : new HashSet<>(ids)) {
    em.find(Account.class, id, PESSIMISTIC_WRITE);
}
```

**Answer:** No stable order is guaranteed. Use `distinct().sorted()` or `TreeSet` with an explicit comparator.

### Exercise 4 — ORDER BY in JPQL

Query `SELECT a FROM Account a WHERE a.id IN :ids ORDER BY a.id` uses `PESSIMISTIC_WRITE`.

**Question:** Does this guarantee the database grants locks in ID order?

**Answer:** Not portable. SQL optimizers and locking strategies vary. When explicit order control is needed, lock each ID sequentially in order and test on the actual DBMS.

### Exercise 5 — Mutating before locking

Code updates `Account#20` and then tries to lock `#10` and `#20`.

**Answer:** Auto-flush/DML may have already touched `#20` first. To maintain global order, acquire all required locks before mutating records in the lock domain.

### Exercise 6 — N accounts

Input IDs `[8,3,8,2,5]`.

**Answer:** Normalize to `[2,3,5,8]` before acquiring locks.

### Exercise 7 — Composite keys

`(warehouseId, productId)`. Input: `(3,5)`, `(2,8)`, `(3,1)`.

**Answer:** Ordering by warehouse then product locks `(2,8)`, `(3,1)`, `(3,5)`.

### Exercise 8 — Two entity types

Workflow A locks Order then Inventory. Workflow B locks Inventory then Order.

**Answer:** ABBA risk exists even if IDs are sorted within each type. Global ordering across types is needed.

### Exercise 9 — Lock wait without deadlock

B waits for A to release #10; A does not wait for B.

**Answer:** This is lock contention/waiting, not a deadlock cycle. B may proceed or time out.

### Exercise 10 — Deadlock victim

The database rolls back transaction A due to deadlock.

**Answer:** Do not retry inside failed A. Roll back/close context properly, start a new transaction, recheck all business rules and idempotency.

### Exercise 11 — LockTimeoutException

A statement fails to acquire a lock within the wait limit.

**Answer:** Distinguish statement-level timeout from transaction-level failure. Despite different JPA semantics, a multi-account workflow should usually roll back the attempt and handle retries at the transaction boundary.

### Exercise 12 — Network call after first lock

A method locks `Account#10` and calls an exchange-rate service before locking `#20`.

**Answer:** Necessary exchange-rate lookups/computations should happen beforehand when possible; then acquire locks in order and validate mutable data inside the transaction.

### Exercise 13 — Two data collections

A batch job locks Parent and deletes Child, while another job processes Child then Parent.

**Answer:** Can create wait cycles outside root ID lists. Evaluate FK/index/trigger locks too and standardize cross-type order.

### Exercise 14 — Transferring across 100 accounts

100 accounts must be processed in one transaction.

**Answer:** Sort keys and lock in order if atomicity is required. Also evaluate transaction length, round trips, lock escalation, and whether business rules allow batch splitting.

### Exercise 15 — Testing deadlock

Two threads intentionally create ABBA using barriers.

**Answer:** Use a real DB, separate EntityManagers/transactions, timeouts, and cleanup. Never run intentional deadlock tests in production.

### Exercise 16 — Testing standard order

Two threads both lock `#10` before `#20`.

**Answer:** Do not use a barrier requiring both to have "acquired the first lock," because thread B waits on `#10`. The test must coordinate the waiting state properly and let A commit so B can proceed.

### Exercise 17 — Side effects

A transfer updates the DB and sends an email before commit, then hits a deadlock.

**Answer:** The email does not roll back. Use an outbox and idempotency when sending notifications.

### Exercise 18 — Updating the same account without pessimistic locks

One transaction uses a `@Version` managed entity, another uses `PESSIMISTIC_WRITE`.

**Hint:** Writers are not necessarily fully serialized as intended if code paths lack compatible transaction/version policies. Consider dirty checking/SQL locking/optimistic conflicts and business invariants.

### Exercise 19 — Unsuitable index

A locking query scans many rows due to a missing index.

**Answer:** Can inflate lock footprint and latency. Examine query plan, indexes, and lock scope rather than only tweaking timeouts.

### Exercise 20 — Metrics after change

After enforcing global order, deadlock count drops yet p99 latency stays high.

**Explanation:** Wait cycles decreased, yet hot-row contention remains high. Measure lock waits, transaction duration, index performance, and throughput.

## 31. Self-check questions

**1. What is a deadlock?**

A circular dependency among transactions waiting on resources held by each other so none can advance on its own.

**2. How does a deadlock differ from a simple lock wait?**

A simple lock wait has no cycle; a deadlock has a cycle A→B→A or longer.

**3. What is the ABBA pattern?**

A acquires X then wants Y; B acquires Y then wants X.

**4. What is the main mitigation in this lesson?**

Every transaction acquires multiple locks in the exact same global order.

**5. Why lock by ID instead of source/destination?**

Opposing transfers reverse source/destination order, whereas ID order stays identical.

**6. What must be done before locking N resources?**

Identify the key set, deduplicate, and sort using a consistent comparator.

**7. Does sorting Java IDs guarantee the database will never deadlock?**

No. Auxiliary locks, query plans, and other code paths still exist.

**8. Does ORDER BY in an IN query guarantee lock acquisition order?**

Not portably; `ORDER BY` primarily governs result ordering.

**9. Why is locking one ID at a time helpful?**

It expresses lock request order on root entities more explicitly.

**10. Why not mutate before acquiring all locks?**

Auto-flush and DML can acquire locks in a different order.

**11. Does setter order determine SQL UPDATE order?**

Not necessarily; the provider may batch or reorder statements.

**12. Which pessimistic lock mode is typically used when updating entities?**

`LockModeType.PESSIMISTIC_WRITE`.

**13. Does PESSIMISTIC_WRITE automatically prevent all deadlocks?**

No. Deadlocks can still occur when locking multiple resources in reverse order or via auxiliary locks.

**14. Do LockTimeoutException and PessimisticLockException have the same transaction semantics?**

Under JPA, they distinguish statement-level vs transaction-level rollback; in practice, consider provider/DBMS behavior and business atomicity.

**15. When a deadlock victim is rolled back, should you continue the old transaction?**

No. End the attempt and only retry in a new transaction if safe.

**16. Why do transfer retries require idempotency?**

To avoid recording duplicate transfers when request/commit outcome is uncertain or the client retries.

**17. Should you call external APIs while holding multiple database locks?**

Avoid if possible; it extends lock duration and external side effects do not roll back.

**18. How should cross-type lock order be defined?**

A global rule across entity types and keys, consistent across all code paths.

**19. Does global ordering eliminate hot-row lock contention?**

No. It reduces one class of deadlocks; it does not eliminate multiple transactions waiting on the same row.

**20. Why can FKs and triggers cause deadlocks even when root IDs are sorted?**

They can lock other tables/indexes in orders beyond direct control of root-entity code.

**21. Should you raise lock timeout as the primary fix for ABBA?**

No. Fix lock ordering and reduce transaction duration.

**22. Do mock unit tests prove deadlocks are eliminated?**

No. Integration tests with a real DBMS/driver/provider are required.

**23. When testing global order, why not block two threads at a barrier after both lock #10?**

Because one thread must wait on `#10`; such a barrier causes a test deadlock itself.

**24. Should you use em.clear() to release DB locks?**

No. Database locks are tied to transactions, not just managed objects.

**25. When should batches be split?**

When pieces can commit independently per the domain contract and splitting reduces lock hold time/footprint.

**26. Is business processing order the same as lock order?**

Not necessarily. You can lock in global order first and then process in business priority order without breaking lock ordering.

**27. For two transfers 10→20 and 20→10, what is the right ascending-ID lock order?**

Both lock `#10` then `#20`.

**28. What is the most accurate statement of this technique's benefit?**

Global lock ordering **reduces deadlock risk caused by inverted lock order**, yet does not guarantee eliminating all deadlocks or timeouts.

## 32. Synthesis scenario: safe money transfers under concurrent load

A realistic transfer request may carry:

```java
public record TransferCommand(
    String requestId,
    long fromAccountId,
    long toAccountId,
    BigDecimal amount,
    String currency
) {}
```

Beyond lock ordering, the workflow needs:

- Verify caller authorization on the source account.
- Enforce unique and idempotent `requestId`.
- Disallow same-account transfer if unsupported by contract.
- Validate currency and amount.
- Lock both accounts in global order.
- Verify latest balances.
- Debit/credit within the same transaction.
- Write matching ledger rows in the same transaction.
- Write outbox event.
- Commit and return result.
- Bounded retries for deadlock victims without creating duplicate transfers.

### 32.1. Proposed flow

```text
HTTP / Message TransferCommand
             |
             v
Authorization + Validation
             |
             v
Resolve requestId / Idempotency policy
             |
             v
BEGIN TRANSACTION
             |
             v
Normalize account IDs:
  first = min(from,to)
  second = max(from,to)
             |
             v
PESSIMISTIC_WRITE first
             |
             v
PESSIMISTIC_WRITE second
             |
             v
Check latest balances + currency
             |
             v
Debit source / Credit destination
             |
             v
Insert ledger + idempotency record
             |
             v
Insert outbox event
             |
             v
FLUSH / COMMIT
             |
          +--+--+
          |     |
       success  deadlock/lock failure
          |     |
          v     v
       Return   Rollback
       receipt     |
                   v
             New transaction retry
             only when safe
```

### 32.2. Tricky point: the idempotency record is also a lock resource

If `requestId` is written to an idempotency table before or after account locks, all code paths handling the same command and related jobs must enforce a sensible lock order on that resource too.

Do not optimize only account lock order while ignoring ledger/outbox/idempotency inserts when actual deadlock graphs show them in the cycle.

### 32.3. With a ledger and multiple tables

Sorting account IDs removes ABBA on accounts, yet ledger inserts can contend on indexes/FKs; monitor the DBMS and keep transactions short.

If a unique request must create a ledger entry with a unique key, declare a unique constraint on `requestId`/business key. Idempotency should not rely only on `SELECT` "not found yet" before `INSERT`, because two transactions can both see it missing.

### 32.4. Postconditions

After transfers commit:

- Sum of both account balances is conserved per currency rules (excluding fees).
- No negative balances when disallowed.
- One business request is never recorded twice.
- Ledger entries match accurately.
- Outbox contains only events from committed transactions.
- Rolled-back transactions leave no partial updates.
- Locks are acquired in global order on controllable paths.
- Deadlock rate and lock wait latency stay within operational thresholds.

## 33. Summary

**Deadlocks when using pessimistic locks** often arise when transactions need multiple resources yet **acquire locks in inconsistent orders**. The classic example is two opposing money transfers: each locks its source account first, creating **`A→B` and `B→A`** orderings.

Structural solution:

1. **Identify all resources needing locks** in a unit of work.
2. **Define a global lock order** by type/key/ID; for two Account IDs, `min(id)` then `max(id)`.
3. **Normalize, deduplicate, and sort keys** before acquiring locks.
4. **Acquire locks sequentially in order**, e.g., `em.find(Entity.class, id, PESSIMISTIC_WRITE)` per ID.
5. **Mutate only after acquiring all locks**, avoiding early auto-flush or DML that breaks the sequence.
6. **Keep transactions short**, never making network calls or sleeping while holding locks.
7. **Apply the policy across every writer**, not just one service method.
8. **Roll back and retry with bounds** when hitting an actual deadlock victim, in a new transaction with idempotency for repeatable operations.
9. **Inspect real deadlock graphs and executed SQL** because FKs, indexes, triggers, isolation, optimizers, and lock escalation can still form other wait cycles.
10. **Test on a real DBMS** with timed concurrent schedules rather than mocks or simple query counts.

Most important conclusion: **consistent access ordering is an effective deadlock-reduction technique, not a certificate that the system "never deadlocks."** Overall safety also requires proper transaction boundaries, business invariants, DB constraints, retry strategies, idempotency, and real-world monitoring on the operating DBMS.
