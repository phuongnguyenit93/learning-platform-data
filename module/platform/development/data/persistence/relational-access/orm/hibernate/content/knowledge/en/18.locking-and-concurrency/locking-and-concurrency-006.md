# Lock Timeouts, Deadlocks, and Bounded Failure Handling in Hibernate ORM

## 1. The problem: same data, multiple transactions wanting to modify concurrently

In an ordering system, two customers can simultaneously purchase the last item. An employee adjusts stock right as the payment service confirms an order. A background job might also be locking records that an API needs to modify.

Hibernate ORM helps applications map entities to SQL, but **row locking, lock waiting, deadlock detection, transaction aborting, and resource allocation are a shared responsibility across Hibernate, the transaction manager, and the database**.

Suppose the Product table has two rows:

| id | sku | stock_quantity |
|---:|---|---:|
| 101 | KB-01 | 20 |
| 102 | MS-02 | 15 |

Two transactions both want to update both products:

- Transaction A locks product 101, then needs lock 102.
- Transaction B locks product 102, then needs lock 101.

Each transaction holds a resource the other needs. If neither can proceed, we have a **deadlock**. In a simpler scenario, A holds lock 101 for a long time while B only wants to update 101; B may **wait for the lock** and exceed the allowed wait time (**lock timeout**) without a deadlock.

This lesson focuses on the question: **When a transaction fails to acquire a lock, what must the application do to fail safely, within bounded time, without corrupting data further, and without retrying infinitely?**

### Objectives

After this lesson, you will be able to:

1. Distinguish lock contention, lock timeout, NOWAIT, deadlock, statement timeout, and transaction timeout.
2. Understand pessimistic locking in JPA/Hibernate, limitations of timeout hints, and database-dialect-dependent behaviors.
3. Read common PostgreSQL SQLSTATE codes to classify errors.
4. Explain why **a failed transaction in PostgreSQL usually must roll back before retrying**.
5. Implement **full unit-of-work** retries with max attempts, deadline, exponential backoff, and jitter.
6. Design stable lock ordering, short transactions, idempotency, and controlled error responses.
7. Use NOWAIT or SKIP LOCKED in the right scenarios and understand the risk of skipping work.
8. Diagnose deadlocks/lock waits using logs, PostgreSQL monitoring, and integration tests with two real transactions.

Examples use Java 17+, Jakarta Persistence API, Hibernate ORM 6.x, Spring Boot 3.x/Spring Data JPA, and PostgreSQL. Lock hint syntax, native SQL, and error codes in this lesson must be interpreted for your actual DBMS and version; they are not automatically identical on MySQL, SQL Server, Oracle, or H2.

## 2. Six concepts to keep separate

| Situation | Nature | Requires a circular wait cycle? | Possible outcome |
|---|---|---|---|
| **Lock contention** | One transaction waits for a resource held by another | No | Waits and acquires lock, or fails on timeout |
| **Lock timeout** | Lock wait time exceeds limit | No | Database cancels lock-waiting statement; transaction must handle appropriately |
| **NOWAIT** | Requests lock immediately; errors instead of waiting if busy | No | Fails fast when lock is currently held |
| **Deadlock** | Transactions wait on each other in a cycle; none can advance without intervention | **Yes** | DB picks a victim transaction to break the cycle |
| **Statement/query timeout** | A SQL statement runs or waits longer than statement limit | No | Cancels statement, even if caused by slow scan/sort rather than locks |
| **Transaction timeout / deadline** | Transactional unit of work exceeds allowed time | No | Framework/DB may mark rollback, cancel work, or reject commit |

An often-overlooked issue is **connection pool acquisition timeout**: the request could not get a connection from the pool and never sent any SQL. That is an application connection/resource shortage error, **not a PostgreSQL lock timeout**. Likewise, an API gateway's overall HTTP request timeout is not the same as a database lock-wait timeout.

### 2.1. Normal lock waiting

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: UPDATE Product #101
    Note over A,DB: A holds row lock
    B->>DB: SELECT Product #101 FOR UPDATE
    Note over B,DB: B waits for A to finish
    A->>DB: COMMIT
    DB-->>B: Grants lock after A releases
    B->>DB: UPDATE Product #101
    B->>DB: COMMIT
~~~

Waiting for a lock **is not necessarily an error**. If A finishes quickly and B still has sufficient time budget, waiting is normal concurrent behavior.

### 2.2. Deadlock is a dependency cycle

~~~mermaid
flowchart LR
    A["Transaction A holds Product 101"] -->|"waits for Product 102 lock"| B["Transaction B holds Product 102"]
    B -->|"waits for Product 101 lock"| A
~~~

Because both A and B are waiting on each other, merely increasing wait timeouts cannot resolve it. Databases typically detect the cycle and **roll back one victim transaction** so the other can proceed.

### 2.3. Lock timeout is not a deadlock

If A locks Product 101 and B waits for Product 101, while A needs nothing held by B, that is **one-way lock waiting**. B may time out because A takes too long; there is no wait cycle to call a deadlock.

**Remediation differs:** deadlocks usually suggest lock-ordering issues; lock timeouts can also stem from long transactions, slow queries, missing indexes, or resource contention. Both can be retried under suitable conditions, yet should not be lumped together as "random errors, just retry lots of times."

## 3. When does a row lock appear?

In Hibernate, editing a Java field does not mean the database immediately received SQL:

~~~java
Product product = entityManager.find(Product.class, productId);
product.decreaseStock(1);
// Hibernate may not emit UPDATE until flush.
~~~

If the application needs a **pessimistic lock before deciding based on stock**, it must request the lock via query/EntityManager or execute an appropriate atomic SQL operation. A Java setter is not equivalent to SELECT FOR UPDATE.

Row locks can be acquired when PostgreSQL executes statements such as UPDATE, DELETE, or SELECT ... FOR UPDATE. Locks are held until the transaction ends under the corresponding mechanism; releasing a connection from application code **without committing/rolling back** is not a safe way to release an open transaction.

### 3.1. EntityManager.find with PESSIMISTIC_WRITE

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;

Product product = entityManager.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);

if (product == null) {
    throw new IllegalArgumentException("Product not found");
}

product.decreaseStock(quantity);
~~~

This must run inside a valid transaction. Hibernate typically translates `PESSIMISTIC_WRITE` into a dialect-appropriate locking SELECT, such as **FOR UPDATE** in PostgreSQL. Complex mappings/fetch plans can alter how SQL is rendered, so inspect logs rather than asserting every query emits one exact FOR UPDATE statement.

### 3.2. Spring Data JPA with @Lock

~~~java
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;

public interface ProductRepository extends JpaRepository<Product, Long> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select p from Product p where p.id = :id")
    Optional<Product> lockById(@Param("id") Long id);
}
~~~

Calling **lockById()** must occur inside a **truly active** transaction. Never acquire a lock inside one `@Transactional` method and return the entity to edit in another transaction expecting the old lock to stay held.

### 3.3. PESSIMISTIC_WRITE does not solve all contention

Row locking is useful for read–check–write on **one or a small group of rows**. However, invariants spanning multiple rows, multiple tables, or external resources still require:

- DB constraints such as UNIQUE, CHECK, FOREIGN KEY.
- Consistent lock ordering across transactions.
- Isolation/locking strong enough for the relevant invariant.
- Checking affected row counts when using SQL conditional updates.
- Idempotency if requests can be resent.

For example, two transactions both see "no reservation yet" and both INSERT a new reservation: there is no existing row to lock via SELECT FOR UPDATE. **UNIQUE on a business key** or locking an appropriate owner row is what protects against that race.

## 4. PostgreSQL: lock_timeout, NOWAIT, and timeout layers

PostgreSQL supports configuring lock wait limits via **lock_timeout**. When a statement fails to acquire a lock within the limit, PostgreSQL aborts the statement with an appropriate error.

### 4.1. SET LOCAL lock_timeout

~~~sql
BEGIN;

SET LOCAL lock_timeout = '750ms';

SELECT id, stock_quantity
FROM products
WHERE id = 101
FOR UPDATE;

-- Execute business operations if lock acquired.

COMMIT;
~~~

**SET LOCAL** scopes the setting to the current transaction; after commit/rollback, it does not leak to subsequent transactions on pooled connections. This is a clean way to set per-use-case timeouts in PostgreSQL when database-layer enforcement is required.

Key points:

- **lock_timeout** applies when a statement has to wait to acquire a lock, not as an overall clock for all SQL work.
- PostgreSQL may wait on multiple locks in a single statement; lock_timeout applies to each lock wait per DB semantics.
- **lock_timeout = 0** in PostgreSQL means **no lock wait limit via this parameter**, **not NOWAIT**.
- Never arbitrarily run session-level **SET lock_timeout** on pooled connections, as it can affect later requests.
- If **statement_timeout** is less than or equal to lock_timeout, the SQL query can hit statement timeout first; both limits must be chosen coherently.

**Warning:** setting tiny timeouts like 1ms can turn normal lock waits into constant failures. Choose limits based on latency budgets, contention levels, and actual processing characteristics.

### 4.2. NOWAIT: fail immediately if lock cannot be acquired

~~~sql
BEGIN;

SELECT id, stock_quantity
FROM products
WHERE id = 101
FOR UPDATE NOWAIT;

COMMIT;
~~~

If another transaction holds a conflicting row lock, NOWAIT can immediately report **lock_not_available** (SQLSTATE **55P03**) instead of queueing to wait. This is useful for "try to acquire lock; if busy, tell user to try again later."

**NOWAIT does not mean the system can never wait on any kind of lock.** In PostgreSQL, NOWAIT for the row-lock clause does not eliminate all table-level lock or other resource waits. To bound total duration, coordinate lock_timeout, statement_timeout, and request deadlines.

### 4.3. JPA lock timeout hint

Jakarta Persistence defines a standard query hint:

~~~java
import jakarta.persistence.LockModeType;
import jakarta.persistence.QueryHint;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;

@Lock(LockModeType.PESSIMISTIC_WRITE)
@QueryHints(@QueryHint(
    name = "jakarta.persistence.lock.timeout",
    value = "0"
))
@Query("select p from Product p where p.id = :id")
Optional<Product> tryLockById(@Param("id") Long id);
~~~

The snippet sits on a repository with **Optional** and **@Param** imports as shown earlier. In the JPA API, a lock timeout hint value of **0** expresses **do not wait**; a positive value expresses wait duration in milliseconds per API contract. **Do not confuse it with PostgreSQL lock_timeout = 0**, which disables the timeout.

**Important limitation:** whether the provider supports a specific timeout value and translates it into the exact desired SQL **depends on Hibernate version and dialect/database**. Never treat an annotation hint as a millisecond-accurate hard deadline across all DBs. If PostgreSQL is the target DB and strict lock wait budgets are required, verify rendered SQL and consider **SET LOCAL lock_timeout** inside the transaction.

### 4.4. Other timeout layers

| Timeout | Scope | Example symptom |
|---|---|---|
| **PostgreSQL lock_timeout** | Time waiting to acquire a lock | SQLSTATE 55P03 when lock cannot be acquired |
| **PostgreSQL statement_timeout** | Statement execution time including waits per DB rules | SQLSTATE 57014 when canceled due to statement timeout |
| **Spring @Transactional(timeout = N)** | Framework-managed transaction limit, typically seconds | Statement timeout/rollback depending on transaction manager and resources |
| **JPA query timeout hint** | Hint limiting query execution duration | Provider/dialect may cancel statement or report query timeout |
| **JDBC socket/network timeout** | I/O wait time at connection/driver level | Driver/connection error; commit outcome on server may be unknown |
| **Connection pool acquisition timeout** | Waiting for a connection from the pool | Request fails before sending any SQL |
| **HTTP deadline** | End-to-end API request/operation | Proxy/client times out even while DB is still working |
| **idle_in_transaction_session_timeout** (PostgreSQL) | Session open in transaction yet idle too long | Server closes connection sitting idle in transaction |

Limits can **stack**. A 2-second HTTP deadline, 20-second transaction timeout, and 10-second lock_timeout will not guarantee a 2-second response. Design an **end-to-end latency budget** and allocate slices across connection acquisition, lock wait, SQL execution, retries, and serialization.

### 4.5. statement_timeout and deadlock_timeout differ

~~~sql
BEGIN;
SET LOCAL lock_timeout = '500ms';
SET LOCAL statement_timeout = '1500ms';
-- Subsequent SQL is bounded by both mechanisms.
COMMIT;
~~~

**statement_timeout** can cancel a slow query caused by scans, sorts, I/O, or locks; do not label every SQLSTATE 57014 as a "deadlock."

PostgreSQL also has **deadlock_timeout**, the wait interval before the server runs deadlock detection for a lock wait (also related to logging lock waits). It is **not** a cap on how long transactions are allowed to wait before always aborting. Tuning this parameter is database operations work, not a substitute for application retries or fixing lock order.

## 5. PostgreSQL SQLSTATE: classify accurately before deciding to retry

When a SQL statement fails, `SQLException`/`PSQLException` typically provides a **SQLSTATE**, which is far more stable than matching natural-language error message strings.

| SQLSTATE | Common name | Situation | Retry whole transaction? |
|---|---|---|---|
| **40P01** | deadlock_detected | DB chose transaction as deadlock victim | **Usually yes**, bounded and idempotent |
| **55P03** | lock_not_available | NOWAIT or lock_timeout failed to acquire lock | **Conditionally**, if contention is expected to be brief |
| **40001** | serialization_failure | Transaction aborted due to serializability conflict | **Usually yes**, must retry entire transaction |
| **57014** | query_canceled | Statement canceled, e.g., statement_timeout or user cancel | **Not automatically**; identify cause/latency budget |
| **23505** | unique_violation | Unique key violation | **Do not retry blindly**; may be duplicate request or business error |
| **23503** | foreign_key_violation | Invalid reference | Usually no; fix data/business logic |
| **23514** | check_violation | Value violates CHECK constraint | Usually no; fix logic/input |

**40P01** and **40001** are especially suited for **full-transaction** retries after rollback. **55P03** may suit brief retries or returning "busy" immediately depending on SLA. **57014** can stem from timeouts, user cancellations, or other causes; immediately retrying an already-timed-out query often adds more load.

**SQLSTATE alone is insufficient to infer business safety.** A DB-rolled-back transaction might have called a payment API or sent an email before failing. Retrying that transaction could **charge the card or send the email a second time** without idempotency.

### 5.1. JPA/Hibernate-layer exceptions

Exceptions an application may see include:

- **jakarta.persistence.LockTimeoutException**: JPA describes a lock acquisition failure rolling back only the statement rather than the entire transaction per API contract.
- **jakarta.persistence.PessimisticLockException**: used for lock failures causing the transaction to roll back per API contract.
- **jakarta.persistence.OptimisticLockException**: version/update conflict; distinct from lock wait/deadlock.
- Hibernate exceptions produced by JDBC exception conversion.
- Spring **PessimisticLockingFailureException**, **CannotAcquireLockException**, **QueryTimeoutException**, or other data-access exceptions depending on provider/translation.

**Crucial for PostgreSQL:** when a SQL statement fails inside a transaction, the transaction usually enters an **aborted** state; subsequent SQL receives "current transaction is aborted" until ROLLBACK. Therefore, never rely solely on the JPA class name **LockTimeoutException** to assume the old transaction can continue. With PostgreSQL, **roll back the transaction and execute a fresh attempt** is the standard safe path.

### 5.2. Do not classify by error message text

Avoid:

~~~java
if (ex.getMessage().contains("deadlock")) {
    retry();
}
~~~

Messages can change across driver versions and locales. In PostgreSQL systems, unwrap the cause chain to `SQLException` and inspect **getSQLState()**, or use tested exception translation. If an error cannot be positively identified as retryable, **fail safely** instead of retrying arbitrary `RuntimeException`s.

## 6. Transactions after lock errors: do not patch and commit

Consider a fundamentally flawed service:

~~~java
@Transactional
public void incorrectTransfer(Long sourceId, Long destinationId) {
    try {
        lockAndTransfer(sourceId, destinationId);
    } catch (Exception ex) {
        log.warn("Lock busy, continuing in current transaction", ex);
        // Continues with other database commands.
    }
    saveAuditAsSuccess();
}
~~~

There are at least three problems:

1. When PostgreSQL reports a statement error, the transaction may already be **aborted** and unable to run further normal SQL.
2. Spring/Hibernate may mark the transaction **rollback-only**; ultimately throwing `UnexpectedRollbackException` or another persistence error.
3. Even without a DB error, swallowing the exception and writing an audit as **success** falsifies business outcomes.

**Correct approach:** let the exception roll back the current transaction, then **in an outer scope** decide whether to open a new transaction for a retry. Each attempt must be a complete unit of work, reading fresh state and re-checking all conditions.

~~~mermaid
flowchart TD
    A[Receive request] --> B[Attempt #1: new transaction]
    B --> C{Outcome}
    C -->|Commit succeeds| Z[Return success]
    C -->|Retryable error| D[Roll back attempt]
    C -->|Non-retryable error| F[Return appropriate error]
    D --> E{Attempts and deadline left?}
    E -->|Yes| G[Backoff + jitter outside transaction]
    G --> H[Next attempt: new transaction]
    H --> C
    E -->|No| I[Return bounded failure]
~~~

Never sleep inside a transaction holding connections/locks. Never reuse a broken `EntityManager`/`Session` to "salvage" an attempt. **Java object mutations** in a failed attempt do not automatically revert to initial state, so the new attempt must read fresh DB state in a new persistence context.

## 7. Reducing deadlocks via consistent lock ordering

An effective technique is requiring every workflow that locks multiple Products to acquire locks in **a fixed order**, such as ascending `productId`.

### 7.1. Two locking orders

**Deadlock risk:**

~~~text
Transaction A: lock Product 101 -> then Product 102
Transaction B: lock Product 102 -> then Product 101
~~~

**Reduced risk:**

~~~text
Transaction A: lock Product 101 -> Product 102
Transaction B: lock Product 101 -> Product 102
~~~

With the same order, B must wait for A on Product 101 before holding Product 102, so the two transactions cannot form an opposing cycle on those two locks.

### 7.2. Illustration with EntityManager

~~~java
public void lockProductsInOrder(EntityManager em, Collection<Long> ids) {
    var sortedIds = ids.stream()
        .distinct()
        .sorted()
        .toList();

    for (Long id : sortedIds) {
        Product product = em.find(
            Product.class, id, LockModeType.PESSIMISTIC_WRITE);
        if (product == null) {
            throw new IllegalArgumentException("Product not found: " + id);
        }
    }
}
~~~

Assume the method runs inside a transaction and `Collection`/`EntityManager`/`LockModeType` are imported. Applications should validate IDs are non-null before sorting. If transactions also lock other tables (Order, Reservation, Ledger...), establish a **lock order across all resources**, not just two Products.

**Consistent lock ordering lowers risk; it does not guarantee zero deadlocks.** Triggers, foreign keys, index updates, other workflows, range/predicate locks, or queries locking under different DB plans can still create new dependencies. Hence production still requires bounded retries and monitoring.

### 7.3. Locking per ID or a single SELECT IN (...)?

A query:

~~~sql
SELECT id FROM products
WHERE id IN (101, 102)
ORDER BY id
FOR UPDATE;
~~~

usually expresses ordering intent. However, **actual lock acquisition order** can be affected by query plans/shapes; if guaranteed order is critical, locking sequentially per normalized ID is easier to observe and test. Do not assert that merely adding `ORDER BY` to complex queries completely eliminates deadlocks.

## 8. Designing the domain example: transferring stock between two products

To observe locking two rows and retrying, we use an operation **transferring stock quantity** between Product A and Product B. This is a pedagogical example; real domains typically have a `WarehouseStock` entity keyed by `(warehouseId, productId)` and a transfer history table.

### 8.1. PostgreSQL schema with a final constraint

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO products(sku, stock_quantity)
VALUES ('KB-01', 20), ('MS-02', 15);
~~~

`CHECK (stock_quantity >= 0)` protects the database from non-Hibernate code or concurrent update bugs. `UNIQUE(sku)` protects product identity; it does not replace transactional locking.

### 8.2. Entity with @Version

~~~java
package com.example.shop.inventory;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public int getStockQuantity() { return stockQuantity; }

    public void take(int quantity) {
        if (quantity <= 0 || quantity > stockQuantity) {
            throw new IllegalArgumentException("Insufficient quantity");
        }
        stockQuantity -= quantity;
    }

    public void put(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        stockQuantity = Math.addExact(stockQuantity, quantity);
    }
}
~~~

**`@Version`** serves optimistic version checks when Hibernate writes managed entities. Combining `@Version` with pessimistic locks is not forbidden, though each addresses a different aspect: pessimistic locks coordinate access before editing, while version detects overwrites based on stale state. Do not treat `@Version` as a lock-wait timeout mechanism.

### 8.3. A single attempt in its own transaction

~~~java
package com.example.shop.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.sql.Statement;

@Service
public class StockTransferAttempt {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transfer(Long fromId, Long toId, int quantity) {
        if (fromId == null || toId == null || fromId.equals(toId)) {
            throw new IllegalArgumentException("Products must be distinct");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // PostgreSQL only: scoped to the current transaction.
        em.unwrap(Session.class).doWork(connection -> {
            try (Statement statement = connection.createStatement()) {
                statement.execute("SET LOCAL lock_timeout = '400ms'");
                statement.execute("SET LOCAL statement_timeout = '1500ms'");
            }
        });

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        Product first = em.find(
            Product.class, firstId, LockModeType.PESSIMISTIC_WRITE);
        Product second = em.find(
            Product.class, secondId, LockModeType.PESSIMISTIC_WRITE);

        if (first == null || second == null) {
            throw new IllegalArgumentException("Product not found");
        }

        Product source = fromId.equals(first.getId()) ? first : second;
        Product target = toId.equals(first.getId()) ? first : second;

        source.take(quantity);
        target.put(quantity);
        // Dirty checking updates both entities on flush/commit.
        // Do not call HTTP or sleep inside the transaction.
    }
}
~~~

Here:

- **SET LOCAL** executes on the exact JDBC connection participating in the transaction via `Session.doWork`; it does not configure long-lived session timeouts on the pool.
- Both Products are locked in **ascending ID** order even when transferring from 102 to 101.
- `take`/`put` belong to the same transaction; if any step fails, flushed DB changes roll back.
- **Do not** hold the transaction open waiting on external APIs.
- **400ms/1500ms are illustrative parameters only**, not universal recommendations for every system.

If the application uses another database or multiple transaction managers, do not copy **SET LOCAL** verbatim. Use the equivalent timeout mechanism and ensure it runs on the same datasource/connection as the main transaction.

**Note on the Product name:** this example uses two Products as two rows with transferable quantities; in real warehouse domains, transferring between `WarehouseInventory` rows is usually more realistic, though the locking and retry techniques are identical.

## 9. Bounded retries: attempts, deadline, backoff, and jitter

A good retry policy is NOT:

~~~java
while (true) {
    try {
        transfer();
        break;
    } catch (Exception ignored) {
        // Retry forever.
    }
}
~~~

That loop can worsen system health:

- An already-congested database keeps receiving contending requests.
- Clients hang forever or until the HTTP gateway drops them.
- Risk of repeating operations with external side effects.
- Fails to distinguish business data errors from transient failures.
- Reuses the failed transaction/EntityManager to retry.

Instead, a policy needs:

| Component | Role |
|---|---|
| **maxAttempts** | Ceiling on transaction runs, e.g., 3 (including the initial attempt) |
| **overall deadline** | Do not start a new attempt once the request budget is exhausted |
| **per-attempt timeout** | Caps lock/statement waits for each individual attempt |
| **exponential backoff** | After each transient error, wait longer before the next attempt |
| **jitter** | Randomize wait duration so many requests do not retry at the exact same instant |
| **retryable classification** | Only retry SQLSTATEs/exceptions that can genuinely recover |
| **new transaction each attempt** | Roll back and discard old persistence context before the next attempt |
| **idempotency** | Protects system when requests/events re-execute or commit outcomes are uncertain |
| **error budget/fallback** | When attempts/deadline run out, return a meaningful error instead of masking it |

### 9.1. Example coordinator outside the transaction

~~~java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

@Service
public class StockTransferCoordinator {
    private static final int MAX_ATTEMPTS = 3;
    private static final long OPERATION_BUDGET_NANOS =
        TimeUnit.SECONDS.toNanos(2);

    private final StockTransferAttempt attempt;

    public StockTransferCoordinator(StockTransferAttempt attempt) {
        this.attempt = attempt;
    }

    // Intentionally NOT @Transactional on coordinator.
    public void transfer(Long fromId, Long toId, int quantity) {
        long deadline = System.nanoTime() + OPERATION_BUDGET_NANOS;
        RuntimeException lastFailure = null;

        for (int number = 1; number <= MAX_ATTEMPTS; number++) {
            if (System.nanoTime() >= deadline) {
                break;
            }

            try {
                // Via Spring proxy: each call opens a new transaction.
                attempt.transfer(fromId, toId, quantity);
                return;
            } catch (RuntimeException failure) {
                if (!isRetryableDatabaseFailure(failure)) {
                    throw failure;
                }
                lastFailure = failure;

                if (number == MAX_ATTEMPTS) {
                    break;
                }

                long remainingNanos = deadline - System.nanoTime();
                if (remainingNanos <= 0) {
                    break;
                }

                long baseMillis = 40L << (number - 1);
                long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(0, 41);
                long desiredMillis = baseMillis + jitterMillis;
                long remainingMillis = TimeUnit.NANOSECONDS
                    .toMillis(remainingNanos);
                if (remainingMillis <= 0) {
                    break;
                }

                try {
                    Thread.sleep(Math.min(desiredMillis, remainingMillis));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                        "Retry canceled because thread was interrupted", interrupted);
                }
            }
        }

        throw new OperationBusyException(
            "System is busy, operation did not complete", lastFailure);
    }

    private static boolean isRetryableDatabaseFailure(Throwable error) {
        for (Throwable cause = error; cause != null;
             cause = cause.getCause()) {
            if (cause instanceof SQLException sql) {
                String state = sql.getSQLState();
                if ("40P01".equals(state)
                        || "55P03".equals(state)
                        || "40001".equals(state)) {
                    return true;
                }
            }
        }
        return false;
    }
}

class OperationBusyException extends RuntimeException {
    OperationBusyException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This snippet illustrates synchronous retries in Spring. The coordinator sits **outside the transaction**, calling `StockTransferAttempt` on a separate bean via proxy. When the attempt's `@Transactional` method throws an exception, Spring rolls back/completes the attempt's transaction **before the coordinator catches the error and sleeps**.

**Do not put `@Transactional` on the coordinator** and do not call the attempt method via `this.transfer(...)` inside the same bean: self-invocation can bypass Spring's transaction proxy.

### 9.2. Limitations of the overall deadline in the example

The coordinator's deadline is a **gate preventing a new attempt after the budget expires**. It **does not preemptively abort** an in-flight running statement. Per-attempt `lock_timeout`/`statement_timeout`, transaction manager timeouts, and request deadlines are complementary layers needed to meet end-to-end SLAs. Total elapsed time can exceed 2 seconds slightly if an attempt begins near the deadline, or due to rollback time, logging, or slow networking.

Therefore, this example **must not be advertised as a hard real-time deadline**. For strict control, coordinate DB/driver/pool/request timeouts and consider asynchronous architectures where appropriate.

### 9.3. Do not retry every RuntimeException

The example classifier retries only when finding a `SQLException` with a SQLSTATE in the selected set. Errors such as:

- Insufficient stock.
- Product not found.
- Unique constraint violation.
- Validation failure.
- A business method rejecting a state transition.

must **fail immediately**, without generating extra DB attempts. With Spring exception translation, sometimes the cause is wrapped or SQLSTATE does not sit directly in the simple cause chain above; in production, test thoroughly and build a classifier covering your provider/database.

**SQLSTATE 55P03 should not be retried blindly everywhere.** If a client intentionally uses NOWAIT for "fail immediately if busy," retrying multiple times synchronously may violate UX/SLA. Classifiers should also account for the **use case** and endpoint policy.

## 10. Retries and idempotency are two distinct concerns

Within a local DB transaction, when the server reports a deadlock or serialization failure and rolls back cleanly, the whole transaction can be re-run because the attempt's DB changes were undone.

Now consider:

~~~java
@Transactional
public void purchase() {
    paymentProvider.chargeCard(); // Side effect outside the database.
    reserveStock();               // Can deadlock.
}
~~~

If `chargeCard` succeeded yet `reserveStock` hits a deadlock, **retrying the whole method will invoke chargeCard a second time**. A DB rollback does not refund charged money.

### 10.1. Classifying operations

| Operation type | Retry after DB rollback | Required condition |
|---|---|---|
| Transfer quantity between two rows in same DB | Usually safe | All updates inside transaction, no external side effects |
| Create order with unique requestId | Safe, must check duplicates | Business idempotency key, new transaction after unique conflict |
| Send email inside method then update DB | **Unsafe if re-run blindly** | Outbox/move email post-commit, deduplicate |
| Call payment gateway | Only when provider supports key-based idempotency and workflow reconciles | Durable idempotency key, payment state tracking |
| Publish message | Can duplicate on retry/crash | Outbox + idempotent consumer |
| Write audit log reflecting success | Must choose right commit boundary | Outbox or audit transaction with clear semantics |

A key design principle: **attempt transactions should contain DB changes that can roll back together**. External side effects should flow through a **transactional outbox**, message worker, or saga with compensation/idempotency.

### 10.2. Idempotency keys and unknown commit outcomes

Not every connection error around COMMIT lets the client know for sure whether the transaction rolled back. If the connection drops right as the DB is committing, the client cannot tell whether the change became durable.

In an **outcome unknown** case:

- Do not assume it is safe to re-execute a non-idempotent operation.
- Use a unique **`requestId` / `operationId`** persisted in the same DB transaction as the mutation.
- Query the outcome by `operationId` in a fresh transaction before deciding what to do.
- With payment gateways, query transaction status using the idempotency key or provider transaction ID.

Retries at the HTTP transport, broker, or load balancer layers can happen independently of database-layer retry policies; all layers must agree on idempotency.

## 11. Alternative strategies: optimistic locking and atomic SQL

Not every use case needs `PESSIMISTIC_WRITE`. Pessimistic locking prevents some race conditions at the cost of lock waits, so compare it with two alternatives.

### 11.1. Optimistic locking with @Version

~~~java
@Version
private long version;
~~~

Hibernate may generate SQL:

~~~sql
UPDATE products
SET stock_quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If version changed, the update matches zero rows and Hibernate reports an optimistic lock conflict. This is **not a lock timeout**; the application can still consider retrying the whole business unit when reloading and recomputing are valid. With low contention and short transactions, optimistic locking reduces lock hold time prior to writing.

**Do not automatically retry OptimisticLockException infinitely.** It may reflect real business contention; retries must reload state and be bounded, or return 409 Conflict if clients are editing the same resource.

### 11.2. Atomic conditional UPDATE

For single-row stock deduction, you can use:

~~~sql
UPDATE products
SET stock_quantity = stock_quantity - :qty,
    version = version + 1
WHERE id = :productId
  AND stock_quantity >= :qty;
~~~

If **row count = 1**, the update took place. If **row count = 0**, the product does not exist or lacks sufficient stock; the app can query to distinguish as needed. The UPDATE is an atomic DB operation, avoiding the uncontrolled **SELECT quantity → compute in Java → UPDATE** pattern.

However:

- The UPDATE can still **wait on a row lock** when another transaction is writing.
- If a managed `Product` is in the persistence context, JPQL/native bulk UPDATEs can leave its Java state **stale**.
- SQL version increments must align with how Hibernate manages version across other write paths.
- Across multiple Products with shared invariants, you still need transactions, operation ordering, idempotency, and deadlock handling.

**Conclusion:** atomic UPDATE shrinks the critical section, yet does not "turn off" database deadlocks or lock contention.

## 12. NOWAIT or SKIP LOCKED: do not misuse them

Two PostgreSQL options often mentioned together in high-concurrency systems:

### 12.1. NOWAIT for fast interactive operations

~~~sql
SELECT id, stock_quantity
FROM products
WHERE id = 101
FOR UPDATE NOWAIT;
~~~

If busy, the application can return "resource is currently being processed" instead of waiting long. Suitable for endpoints needing low latency that do not want automatic queueing.

### 12.2. SKIP LOCKED for job queues

~~~sql
BEGIN;

SELECT id, status
FROM jobs
WHERE status = 'PENDING'
ORDER BY id
FOR UPDATE SKIP LOCKED
LIMIT 20;

-- Mark selected jobs as PROCESSING within the same transaction.
COMMIT;
~~~

**SKIP LOCKED** skips rows currently locked by other transactions, allowing workers to pick available jobs without waiting. This fits queue/table processing where picking the exact busy row on that poll is **not mandatory**.

However, if the use case is "transfer funds from account A to B," **skipping account A because it is locked and processing the rest** violates atomicity. Never use SKIP LOCKED to hide missing data in a business transaction that must see all required rows.

### 12.3. Atomic job claiming with PostgreSQL

~~~sql
WITH selected AS (
    SELECT id
    FROM outbox_events
    WHERE status = 'PENDING'
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 20
)
UPDATE outbox_events e
SET status = 'PROCESSING',
    claimed_until = now() + INTERVAL '30 seconds'
FROM selected s
WHERE e.id = s.id
RETURNING e.id, e.event_type, e.payload;
~~~

Assumes `outbox_events` already has columns **status**, **claimed_until**, **payload**. The claim statement should run in a short transaction and commit. Only afterward does the worker perform external I/O; never hold row locks across API calls.

The system also needs:

- A mechanism to reclaim jobs when **claimed_until** expires.
- **Idempotency** when a job is re-processed after a crash.
- Bounded per-job retry/backoff and dead-letter/quarantine once thresholds are exceeded.
- Monitoring for stuck/starved jobs.

**SKIP LOCKED intentionally provides an incomplete view of locked rows**, so do not use it for consistent reporting or whole-dataset checks. A row continuously held by another worker or failing repeatedly can be skipped for a long time without lease/retry/fairness policies.

## 13. Avoid keeping transactions open while waiting on external APIs

A common bug:

~~~java
@Transactional
public void checkout(Long productId) {
    Product product = repository.lockById(productId).orElseThrow();
    product.reserve(1);
    paymentGateway.charge(); // Waits 3–10 seconds over HTTP.
    saveOrder();
}
~~~

While `paymentGateway.charge()` runs, the transaction may hold a row lock on Product as well as a JDBC connection/resource. Other requests block; lock timeouts spike. If the gateway succeeds yet the database transaction rolls back, the system can charge the customer with no order recorded.

Alternative design:

~~~mermaid
flowchart TD
    A[Transaction 1: check and reserve stock] --> B[COMMIT; write outbox in same transaction]
    B --> C[Worker calls payment gateway; does not hold old DB transaction]
    C --> D{Outcome}
    D -->|Success| E[Transaction 2: confirm payment]
    D -->|Failure| F[Transaction 3: cancel and release stock]
    E --> G[Publish fulfillment event]
    F --> H[Notify cancellation / retry per policy]
~~~

This is a **multi-step business transaction**. Each short DB step has durable state, idempotency, and compensation when needed. Never stretch a single ACID transaction across a payment gateway just to feel like "everything happens at once."

## 14. Real-world deadlocks can involve more than two rows

Suppose an order update involves:

1. Lock PurchaseOrder.
2. Update Product stock.
3. Insert OrderItem.
4. Write PaymentAttempt.
5. Update a summary table.

Another workflow might go in reverse order:

1. Lock Product.
2. Write PaymentAttempt.
3. Lock PurchaseOrder.

Even if all Products are locked in ascending ID order, the two workflows can still create a **PurchaseOrder ↔ Product** wait cycle.

### 14.1. System-wide lock ordering convention

Example convention:

~~~text
1. Lock PurchaseOrder if the operation depends on order status.
2. Lock Product / WarehouseStock in ascending ID order.
3. Lock Reservation by ID.
4. Write ledger/event/outbox.
5. Commit and release locks.
~~~

All use cases sharing a resource set must follow the same order or have a verified reason to differ. Even so, certain operations, triggers, or FK checks can acquire internal database locks not obvious from Java code, so retries remain necessary.

### 14.2. Indexes affect lock duration

An UPDATE/DELETE lacking suitable indexed predicates can scan many rows, touch more rows/locks than needed, or keep transactions open longer. Adding the right index speeds access, though too many indexes add maintenance overhead on INSERT/UPDATE and can introduce other lock paths.

Example:

~~~sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE status = 'PENDING_PAYMENT'
  AND expires_at < now();
~~~

Updating hundreds of thousands of orders at once can hold many locks and cause contention. A controlled ID/limit batching strategy with an index supporting the WHERE clause and separate commits per batch is usually better.

### 14.3. Foreign keys and unique constraints also participate in locking

INSERTing an OrderItem referencing Product or DELETEing a Product can trigger locks/contention to enforce referential integrity. INSERTing rows with the same unique key can also wait for another transaction to commit or roll back.

Therefore, "only SELECT FOR UPDATE takes locks" is false. **Every SQL write can acquire locks**, and DB constraints can create dependencies not immediately visible in Java code.

## 15. Building a bounded failure policy at the API layer

Once `maxAttempts` or the deadline is exhausted, the application must **terminate** rather than continuing an unbounded retry loop.

### 15.1. Return semantically accurate errors

| Situation | Appropriate API response | Meaning to client |
|---|---|---|
| Valid request but resource temporarily contended | **503 Service Unavailable** or app code "temporarily busy" | May retry per Retry-After when server permits |
| Action cannot proceed because version/state changed | **409 Conflict** | Client needs to reload state or adjust request |
| Insufficient stock | **409 Conflict** / structured business error | Retrying identically will usually not succeed |
| Client sends too many requests | **429 Too Many Requests** | Back off per rate-limit contract |
| Request waits past gateway SLA | Gateway/proxy may return 504 | Client must query outcome by requestId, never assume rollback |

There is no single mandatory HTTP status mapping for every ORM exception. What matters is:

- Never expose stack traces/SQL/bind values to clients.
- Provide a **machine-readable error code**, appropriate message, and correlationId.
- Define a clear **retryable** rule with backoff/Retry-After guidance where appropriate.
- For uncertain commit outcomes, provide a lookup endpoint by **operationId/idempotency key**.

Example response:

~~~json
{
  "code": "RESOURCE_BUSY",
  "message": "Request could not be processed because the resource is busy",
  "retryable": true,
  "requestId": "transfer-2026-001"
}
~~~

**`retryable: true`** must only be returned if the contract guarantees that a client resending the exact **`requestId`** will not execute the logical operation twice. Without API idempotency, telling clients "please retry" risks double-processing.

### 15.2. Circuit breakers and backpressure

If the database begins accumulating hundreds of requests waiting on the same row, retrying each request three times multiplies load severalfold. Beyond attempts/deadlines, the system may need:

- Concurrency limits per resource or tenant.
- Queueing work when synchronous responses are unnecessary.
- Rate limits/bulkheads to keep connection pools and threads from exhausting.
- Circuit breakers when dependencies fail beyond transient thresholds.
- Reducing concurrency or switching to optimistic/atomic UPDATEs if the workload fits.

Never use retries to mask root causes: overly long transactions, mismatched lock orders, bulk update jobs, or missing indexes.

## 16. Diagnosing PostgreSQL: finding who is blocking whom

When lock timeouts spike, the first questions are: **which request is waiting, which transaction is it waiting on, and what is the lock-holding transaction doing?**

### 16.1. pg_stat_activity and pg_blocking_pids

An inspection query:

~~~sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    age(clock_timestamp(), a.xact_start) AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 180) AS sql_text
FROM pg_stat_activity a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
ORDER BY a.xact_start NULLS LAST;
~~~

Interpretation:

- **wait_event_type = 'Lock'** indicates the backend is waiting on a lock reported by PostgreSQL.
- **pg_blocking_pids(pid)** shows PIDs potentially blocking that process.
- Long **transaction_age** can indicate a transaction holding locks for too long.
- **state = 'idle in transaction'** is a major red flag: the application opened a transaction, stopped running SQL, yet still holds state/locks.

Permissions to view queries and full details may be restricted by role; SQL text can contain sensitive data. Never automatically run `pg_terminate_backend` on a process just because it holds a lock without evaluating rollback/business impact.

### 16.2. pg_locks

~~~sql
SELECT pid, locktype, mode, granted,
       relation::regclass AS relation_name
FROM pg_locks
WHERE pid <> pg_backend_pid()
ORDER BY pid, granted;
~~~

This gives one view into held/awaited locks. In PostgreSQL, **not every row-level lock is always displayed directly as a tuple row in `pg_locks`**, because much row-lock metadata resides in tuple headers on disk. Combine `pg_blocking_pids` and logs/plans alongside `pg_locks` instead of scanning `pg_locks` visually and concluding none exist.

### 16.3. Deadlock logs and operational parameters

PostgreSQL can log deadlocks with process and statement details; proper logging configuration, **`log_lock_waits`**, and **`deadlock_timeout`** help observe waits. Additionally, `pg_stat_database.deadlocks` is a database-level counter that reveals trends without pinpointing the offending endpoint.

During analysis, combine:

- Error logs with **SQLSTATE 40P01/55P03**.
- Request trace/correlationId.
- Use case name and locked resource/ID order.
- Transaction start/end timestamps.
- Connection pool utilization and wait times.
- SQL statements and EXPLAIN plans for slow queries.

Do not leave bind parameter logging enabled by default in production when data contains customer details, payments, or secrets. Diagnostic logs require proper masking, retention, and access controls.

### 16.4. Measuring actual Hibernate SQL

~~~yaml
spring:
  jpa:
    open-in-view: false
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
    org.springframework.transaction: TRACE
~~~

Enable TRACE only in appropriate environments and briefly. **Hibernate Statistics** reports entity updates/statements/flushes, but does not directly measure how long a row lock was held. Pinpointing lock waits requires DB metrics and tracing around transactions.

### 16.5. Metrics to collect

| Metric | Used to detect |
|---|---|
| SQLSTATE 40P01 counts by endpoint/use case | Which workflows suffer increasing deadlocks? |
| SQLSTATE 55P03 counts | Locks unobtainable within timeout/NOWAIT |
| Serialization failures 40001 | Contention under strong isolation |
| Lock-wait latency p50/p95/p99 | How long resources are typically waited on |
| Transaction duration p95/p99 | Are transactions holding locks too long? |
| Retry attempts/successes/exhausted | Are retries helping or only adding load? |
| Connection pool utilization/waits | DB locks vs. connection exhaustion? |
| PostgreSQL deadlock count | Database-level deadlock trends |
| HTTP latency/timeouts/queue depth | Real user impact |
| Duplicate operationId counts and deduplications | Is idempotency functioning properly? |

**Distinguish retry success rate from overall performance.** An endpoint with a 99% retry success rate whose p99 latency exceeds several seconds and triples DB load is still a problem needing improvement.

## 17. Experimenting with deadlocks using two PostgreSQL sessions

This is a hands-on exercise to observe the phenomenon; **run it only on a test database** with two independent connections/transactions.

### 17.1. Setup

~~~sql
CREATE TABLE lock_demo (
    id BIGINT PRIMARY KEY,
    counter INTEGER NOT NULL DEFAULT 0
);
INSERT INTO lock_demo(id) VALUES (1), (2);
~~~

Open two `psql` windows or two JDBC connections.

### 17.2. Sequence creating a wait cycle

| Time | Session A | Session B |
|---|---|---|
| T1 | BEGIN | BEGIN |
| T2 | UPDATE lock_demo SET counter = counter + 1 WHERE id = 1; | — |
| T3 | — | UPDATE lock_demo SET counter = counter + 1 WHERE id = 2; |
| T4 | UPDATE lock_demo SET counter = counter + 1 WHERE id = 2; (waits for B) | — |
| T5 | — | UPDATE lock_demo SET counter = counter + 1 WHERE id = 1; (waits for A) |
| T6 | PostgreSQL detects deadlock and aborts one transaction | The other transaction can proceed |

One session may receive:

~~~text
ERROR: deadlock detected
SQLSTATE: 40P01
~~~

After the error, the aborted transaction must **ROLLBACK**; the surviving session can continue and COMMIT. If you set **`lock_timeout` too low**, a transaction may cancel with 55P03 **before** PostgreSQL runs deadlock detection, so choose timeouts/timing suitably to observe 40P01.

### 17.3. Testing fixed lock ordering

Re-run, but have both A and B UPDATE **`id = 1` first, `id = 2` second**. B may wait on `id=1`, yet no longer holds `id=2` before acquiring `id=1` along the designed path. This experiment demonstrates lock ordering's benefit, **not proof that the entire system can never deadlock**.

## 18. Experimenting with lock timeout and NOWAIT

On the test database with `lock_demo`:

**Session A:**

~~~sql
BEGIN;
UPDATE lock_demo SET counter = counter + 1 WHERE id = 1;
-- Do not COMMIT yet; keep transaction open briefly to test.
~~~

**Session B:**

~~~sql
BEGIN;
SET LOCAL lock_timeout = '250ms';
UPDATE lock_demo SET counter = counter + 1 WHERE id = 1;
-- May fail with 55P03 after waiting past the limit.
ROLLBACK;
~~~

Then Session A COMMITs or ROLLBACKs. Repeat the test using:

~~~sql
BEGIN;
SELECT * FROM lock_demo WHERE id = 1 FOR UPDATE NOWAIT;
ROLLBACK;
~~~

While A still holds the lock, B usually fails immediately with 55P03. Compare the wait durations of both cases.

**Never leave a sleeping/open transaction in production to "test locks."** It can block other requests and cause an outage. Use isolated test data and databases, set timeouts on both sessions, and ensure `finally` blocks roll back/close even if assertions fail.

## 19. Hibernate/Spring integration tests with two real transactions

### 19.1. Why is a single-threaded test insufficient?

A simple test:

~~~java
@Transactional
@Test
void transferWorks() {
    // Call transfer and assert stock.
}
~~~

can prove functional logic, yet **cannot prove deadlock/timeout handling under concurrency**. One transaction cannot create a real row-lock conflict between two sessions simply by calling the same repository twice inside one persistence context.

### 19.2. Two-worker test design

Use PostgreSQL Testcontainers, two independent threads/connections, and a barrier to coordinate:

1. T1 opens transaction A, acquires lock on Product 101.
2. T2 opens transaction B, acquires lock on Product 102.
3. Barrier lets both proceed to their second lock acquisition.
4. A requests 102, B requests 101.
5. Assert one receives SQLSTATE 40P01 or the configured timeout behavior; the other commits.
6. Roll back/close all sessions in `finally`.

For NOWAIT tests, hold Product 101 locked in A and have B use **`PESSIMISTIC_WRITE`/NOWAIT** on 101. Assert B fails fast and DB state has no partially committed transaction B.

### 19.3. Avoid misusing outer test transactions

If a test method runs inside Spring **`@Transactional`**, inner `REQUIRED` services can join the outer transaction and roll back together at test end. This can obscure where real transaction boundaries lie. For concurrency integration tests:

- Do not let the test runner accidentally wrap the entire test in a single transaction.
- Use two separate transactions/EntityManagers or two worker bean calls managed by the transaction manager.
- Use `CountDownLatch`/Phaser/barriers with timeouts so tests never hang forever.
- Use **`Future.get(timeout)`** for worker threads.
- Verify final data **in a fresh transaction/context**, not relying on old managed objects.

Deadlock tests are flaky if driven merely by `Thread.sleep(100)`; barriers synchronizing exact lock-acquisition timing are essential.

### 19.4. Testing the retry budget

Decouple classifier and retry coordinator logic from SQL code using interfaces/beans so they can be unit-tested:

| Test | Expected result |
|---|---|
| First attempt succeeds | Executes exactly once |
| Attempt 1 fails 40P01, attempt 2 succeeds | Rolls back attempt 1, tries new transaction, 2 attempts total |
| Three attempts all fail 55P03 | Stops at maxAttempts, throws OperationBusyException |
| An IllegalArgumentException | Stops immediately, no sleep/retry |
| Deadline already expired before next attempt | Opens no additional transaction |
| Thread interrupted during backoff | Restores interrupt flag and exits |
| Two requests with same operationId | One logical operation, duplicate recognized |
| Connection drops at commit with unknown outcome | Queries by operationId, does not blindly run a second time |

To test deadlines without depending on wall-clock timing, inject a **`Clock`/ticker/sleeper** abstraction; avoid tight timing benchmarks on overloaded CI runners. What matters is **no infinite retries and no transactions held open during backoff**.

## 20. Production retry decision checklist

Before enabling retries on an endpoint, answer:

1. **Is the error truly transient?** Deadlock 40P01, serialization 40001, or `lock_not_available` 55P03 per policy? Or a validation/constraint bug that will never self-heal?
2. **Has the old transaction finished rolling back?** Are a fresh EntityManager and fresh transaction used for the next attempt?
3. **Are there external side effects?** Do email, payment gateway, HTTP, or broker calls have idempotency/outbox/compensation?
4. **Is there a durable operationId?** If the client retries after a timeout unaware of commit status, how is the old outcome confirmed?
5. **What are the attempt count and deadline?** Who enforces the total budget?
6. **Does backoff include jitter?** Does retrying occur outside any transaction?
7. **Is lock order consistent?** Are there resources beyond Product (Order, Reservation, FKs) that could still form cycles?
8. **Are lock wait/deadlock rates measured?** Do you know which endpoint and SQL cause contention, or only that "the database is slow"?
9. **Are meaningful errors returned when budget is exhausted?** Can the client distinguish retryable failures from business conflicts?
10. **Was it tested on the real database?** H2's locking and SQLSTATEs do not fully represent PostgreSQL.

### 20.1. Quick selection rules

| Goal | Mechanism to consider |
|---|---|
| Prevent two concurrent requests from passing stock check | Atomic UPDATE / row lock / `@Version` per design |
| Wait for a lock at most briefly | PostgreSQL `SET LOCAL lock_timeout`, appropriate JPA/Spring timeouts |
| Respond immediately if busy | NOWAIT and resource-busy response |
| Multiple workers claiming independent jobs | `SKIP LOCKED` + lease claim + idempotency |
| Avoid deadlocks when locking multiple rows | System-wide lock ordering + short transactions |
| Recover from deadlock/serialization conflict | Retry **in a brand-new transaction**, with maxAttempts/deadline/backoff |
| Coordinate DB with payment/email/broker | Outbox, saga/compensation, idempotency |
| Long transaction due to HTTP calls | Move I/O outside transaction and persist intermediate state |
| Identify blockers | `pg_stat_activity`, `pg_blocking_pids`, `pg_locks`, DB logs |

## 21. Common misconceptions

| Misconception or symptom | Why it is wrong | Remediation |
|---|---|---|
| "Long lock wait means deadlock." | Could just be one transaction holding a lock for a long time without a cycle. | Inspect SQLSTATE, blocking PIDs, and logs. |
| "PostgreSQL lock_timeout = 0 means NOWAIT." | In PostgreSQL, 0 disables lock_timeout. | Use `FOR UPDATE NOWAIT` or supported hint. |
| "JPA lock timeout hint is always accurate to 500ms." | Provider/dialect and lock type govern execution. | Inspect generated SQL, pair with DB timeouts. |
| "Deadlocks clear up if you wait longer." | A wait cycle cannot advance unless one transaction is aborted. | Lock ordering, bounded retry after rollback. |
| "Catch SQL exception and continue the transaction." | PostgreSQL typically marks the transaction aborted after errors. | Roll back, open a new transaction. |
| "Retrying only means calling the repository method again." | May reuse the failed transaction, stale entities, or duplicate side effects. | Retry full use case in a new context, with idempotency. |
| "Three retries will definitely succeed." | Locks may stay busy; errors may be permanent. | Set deadlines, fallbacks, metrics, and exhaustion handling. |
| "JDBC batching eliminates deadlocks." | Batching does not replace lock ordering or transaction boundaries. | Inspect SQL order and real conflicts. |
| "`@Version` is `PESSIMISTIC_WRITE`." | Version primarily detects update conflicts; it does not lock rows at read time. | Choose optimistic/pessimistic per workload. |
| "`SKIP LOCKED` retrieves all data without waiting." | It intentionally skips locked rows, returning an incomplete set. | Use only for appropriate queues/claims. |
| "SQLSTATE 57014 is always retryable." | Could be a slow query, user cancel, or expired deadline. | Classify cause and check budget. |
| "HTTP request timeout means DB rolled back." | DB may have committed while the response was lost. | OperationId and outcome-lookup API. |
| "If card is charged and DB rolls back, money auto-refunds." | Payment API sits outside the local DB transaction. | Idempotency, outbox, and compensation. |
| "Growing the connection pool always reduces lock waits." | More connections can actually allow more contending transactions simultaneously. | Shorten transactions, add backpressure, optimize queries. |
| "An endpoint succeeding on retry is good enough." | Retries can severely inflate p99 latency and DB load. | Track exhausted retries, attempts, DB waits, and business outcomes. |

## 22. Comprehensive hands-on lab

Build a Spring Boot + Hibernate + PostgreSQL application with `Product` and a stock-transfer service between two rows to observe locking. Never call real payment gateways or intentionally induce deadlocks in production.

### Part A — Distinguish four failures

1. Create Product 101 and 102; hold a row lock on 101 in session A.
2. In session B, run **`FOR UPDATE NOWAIT`**; record timing and SQLSTATE.
3. In session B, use **`SET LOCAL lock_timeout = '300ms'`** and try locking 101; observe the wait-time difference.
4. Create a wait cycle A:101→102 and B:102→101; record the deadlock victim with SQLSTATE 40P01.
5. Force a slow query to hit `statement_timeout` to distinguish SQLSTATE 57014 from lock timeout errors.

### Part B — Improve the workflow

1. Build a transfer service locking in input order (deadlock-prone).
2. Switch to locking in ascending ID order.
3. Add **`@Version`** and `CHECK(stock_quantity >= 0)`.
4. Bound `lock_timeout` in the transaction using `SET LOCAL`.
5. Add a retry coordinator with max 3 attempts, overall budget, and jitter.
6. Verify each failed attempt rolls back and never sleeps inside a transaction.

### Part C — Guarantee business outcomes

1. Assign a unique **`operationId`** to each transfer request.
2. Add a `transfer_operations` table with a unique constraint on `operationId` inside the same DB transaction.
3. Resend the same `operationId` multiple times and prove stock is not transferred twice.
4. Simulate connection loss after a transaction may have committed; query by `operationId` before retrying.
5. Try calling an external system inside the transaction and analyze the risk; redesign using an outbox.

### Part D — Monitoring and conclusion

1. Collect SQLSTATE 40P01/55P03/40001 counts by use case name.
2. Collect transaction durations and retry attempts.
3. Observe `pg_blocking_pids`, `idle in transaction` states, and connection pool waits.
4. Run controlled concurrent requests and compare p95/p99 latency before/after lock ordering.
5. Document which errors should retry, which must fail immediately, and why `maxAttempts` and `deadline` must coexist.

**Target outcome:** a concurrent operation that never corrupts stock, never hangs indefinitely, never continues an errored transaction, never duplicates side effects, and returns clear errors when resources are temporarily unavailable.

## 23. Guiding principles

**Locks guarantee correctness, yet waiting for locks must have a budget.** When a system runs many concurrent transactions:

1. **Normal lock contention** resolves when the lock-holding transaction commits/rolls back.
2. **Lock timeout** is a failure from exceeding the wait budget; **NOWAIT** proactively refuses to wait.
3. **Deadlock** is a wait cycle between transactions; the database must break the cycle, usually by aborting one transaction.
4. **Statement timeout, transaction timeout, pool timeout, and HTTP timeout** are distinct layers; never collapse them into a single policy.
5. In PostgreSQL, **40P01, 55P03, 40001, and 57014** help classify causes, yet retries must still consider business semantics.
6. **Roll back the old transaction before retrying.** Each new attempt needs a fresh transaction/persistence context, reloaded state, and re-verified invariants.
7. **Bound attempts, deadlines, backoff, and jitter**; once the budget is spent, fail in a controlled way instead of retrying forever.
8. **Consistent lock ordering and short transactions** usually reduce contention/deadlocks more effectively than merely raising timeouts.
9. **Idempotency** protects outcomes when the same request is resent, especially when a commit or API call succeeded yet the client missed the response.
10. **Inspect actual SQL, PostgreSQL blockers, and two-transaction tests** to understand what the system is waiting on before optimizing.

A resilient Hibernate system is not one that "never has deadlocks." It is one that **lowers deadlock probability through consistent design, detects and rolls back cleanly when one happens, performs bounded retries when safe, and fails transparently when completion remains impossible**.
