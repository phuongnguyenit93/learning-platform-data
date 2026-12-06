# Transaction Duration and Held Resources

A database transaction might execute only two SQL statements yet still stay open for tens of seconds if the application waits on external services, waits for user input, or leaves the connection idle. During that time, the transaction can hold locks, hold sessions, and slow down other users' operations. Therefore, **transaction lifetime** is a key persistence design factor alongside ensuring correct commit and rollback behavior.

This lesson belongs to the **Transactions** topic in the **DATA_PERSISTENCE_FUNDAMENTALS** module. Its goal is understanding which resources transactions hold, spotting overly long transactions, and designing short, safe transaction boundaries for Java applications. The analysis applies to relational DBMSs in general; exact locking, MVCC, and timeout mechanisms vary across PostgreSQL, MySQL/InnoDB, SQL Server, and other engines.

## 1. How Is Transaction Duration Measured?

**Transaction duration** (*transaction lifetime*) is the time a transaction remains active, from when it starts until it finishes via `COMMIT` or `ROLLBACK`. Some DBMSs only start counting or assigning a transaction ID when the first statement that actually requires a transaction executes. Therefore, when measuring, specify whether timestamps come from the application or from database monitoring.

A transaction may spend time:

1. Running SQL and waiting for read/write results.
2. Waiting to acquire locks held by another transaction.
3. Executing Java computations or logic **between SQL statements**.
4. Waiting on HTTP, RPC, message brokers, files, or external resources.
5. Doing nothing while the application has not sent the next command: a state commonly called *idle in transaction*.

Example where two SQL calls take only 20 ms each, yet the application calls an API taking 4 seconds in between:

```text
Start transaction
  UPDATE inventory ...          20 ms
  Call payment API           4,000 ms
  INSERT order ...              20 ms
COMMIT

Total transaction time: ~4,040 ms + overhead
Total SQL execution time: ~40 ms
```

Tuning a query from 20 ms down to 10 ms barely addresses the real problem. The transaction boundary itself is what keeps resources held for so long.

### Three Easily Confused Durations

| Concept | Start and End Points | Practical Meaning |
| --- | --- | --- |
| **Statement/query time** | From sending one SQL command until it finishes or fails | Includes execution and potentially lock waits; depending on measurement, may include result transfer |
| **Transaction age** | From transaction start to `COMMIT`/`ROLLBACK` | Determines how long transaction-bound resources can remain held |
| **Connection checkout/hold time** | From borrowing a `Connection` from the pool until returning it | Occupies a pool slot, even after the transaction has ended |

These three intervals can overlap yet are **not identical**. An application can borrow a connection early, do unrelated work, start a transaction late, commit, and still hold the connection for a while before closing. Conversely, a system using a transaction manager may tie physical connection acquisition to the first database access.

## 2. What Resources Does an Open Transaction Hold?

Not every DBMS or every SQL statement holds the exact same resources. The table below shows common cost categories:

| Resource or State | When It May Be Held | Impact If Transaction Runs Long |
| --- | --- | --- |
| **Database connection/session** | A JDBC transaction typically requires one `Connection` throughout the transaction | Other requests wait on the connection pool; increases timeout risk |
| **Data locks** (*row/table/key/range locks*) | On writes, locking reads, or DDL; also depends on DB engine and isolation | Other transactions wait or conflict; throughput drops |
| **MVCC snapshots/versions** | When a transaction needs a snapshot per the DB's consistency mechanism | Can delay cleanup of old versions, increasing storage and maintenance work |
| **Undo, transaction state, logs, and internal structures** | When modifying data and per DB storage mechanics | Creates memory, I/O, storage, or recovery pressure |
| **Cursors, statements, result sets** | When the app leaves query resources open without releasing them | Can retain memory, server-side resources, and connections longer than needed |
| **Threads/tasks and app context** | Depends on JDBC, framework, and pool management | Threads wait on locks or I/O; increases latency and reduces capacity |

### 2.1. Locks Can Persist Until Transaction End

Many databases retain write locks on modified rows until the transaction commits or rolls back. Observe two sessions:

```text
Time            Transaction A               Transaction B
-------------------------------------------------------------------
T0              BEGIN
T1              UPDATE accounts id=7
T2              Waiting on external API...
T3                                          UPDATE accounts id=7
T4                                          ... forced to wait on A
T5              COMMIT
T6                                          UPDATE proceeds
T7                                          COMMIT
```

The bottleneck is not that A's `UPDATE` statement was slow. A finished writing yet has not committed, so B remains blocked. B's wait time roughly equals A's **remaining lifetime** after B began waiting.

Many ordinary `SELECT` statements read via MVCC without holding write-style row locks; `SELECT ... FOR UPDATE`, updates, DDL, or different isolation levels can acquire specific locks. Do not conclude either that every read blocks every write or that every read has zero resource-retention cost.

### 2.2. MVCC Still Has Costs Without Visible Direct Locks

**MVCC (Multiversion Concurrency Control)** allows transactions to read data versions matching their visibility state, reducing many read/write conflicts. However, a transaction holding an old snapshot open for a long time can prevent the DBMS from cleaning up older row versions. Depending on the engine, consequences include table/index bloat, undo growth, delayed vacuum/purge work, or gradual performance degradation.

Thus, `SELECT` inside a long-running read transaction is also worth watching. Exact impact depends on isolation level, when the snapshot is established, and database internals; not every transaction keeps the exact same snapshot from start to finish.

### 2.3. Pooled Connections Are Finite Resources

Suppose a pool has 20 connections. If 20 requests all begin transactions and wait 5 seconds on an HTTP API, a 21st request may fail to obtain a connection even though the database is executing almost no SQL. Increasing pool size merely pushes more connections and load onto the database; it is no substitute for fixing transaction boundaries.

Closing a `Connection` in pooled JDBC usually means **returning the connection to the pool**, not necessarily closing the physical socket. The application must release connections promptly and let the pool/transaction manager manage reset state for reuse.

## 3. What Harm Do Long Transactions Cause?

### Lower Throughput Due to Lock Contention

When two transactions must update the same resource, the second may have to wait on the first. Holding locks longer increases average wait time; as concurrent request volume rises, queues can grow rapidly. A few long transactions touching hot records can make entire features respond sluggishly.

### Pool Exhaustion and Longer Application Wait Times

A request holding a connection without running SQL still occupies a slot. Other requests wait for connections and hit pool acquisition timeouts before executing their first SQL statement. Adding more request-handling threads usually does not solve this bottleneck.

### Higher Probability of Conflicts, Deadlocks, and Expensive Rollbacks

The longer a transaction lives, the more likely it overlaps with other transactions. This raises the risk of lock waits, deadlocks, or optimistic concurrency conflicts. If a transaction modifies large amounts of data before failing, rolling back and restoring state can itself consume substantial resources.

### Delayed Cleanup of Old Data Versions

In MVCC/undo systems, long-lived transactions increase the age of versions that must be retained and hinder maintenance tasks. The impact does not always appear immediately during SQL calls; it can surface later as growing tables and slower queries.

### Unpredictable Response Times

A transaction waiting on the database, HTTP, or users can breach timeouts across multiple layers. Poorly classified timeouts also trigger uncontrolled retries, amplifying load. Dropping a connection right at `COMMIT` can also leave the application unsure whether the transaction succeeded.

## 4. Spotting Long Transactions in Java Source Code

The following example shows an overly broad transaction boundary:

```java
@Transactional
public void checkout(CheckoutRequest request) {
    var order = orderRepository.createPending(request);
    inventoryRepository.reserve(request.items());

    // External API outside database: may wait many seconds or time out.
    paymentGateway.charge(request.payment(), order.id());

    orderRepository.markPaid(order.id());
    emailClient.sendReceipt(order.id());
}
```

When this method actually runs inside a database transaction, the initial data writes can hold locks and connections while `charge` and `sendReceipt` perform network I/O. Moreover, if the email was sent or the payment gateway charged the card and then a database step rolls back, the database transaction cannot automatically undo those two external actions.

A better design typically splits work into short stages, each with a clear business status:

```mermaid
flowchart TD
    A[Validate request and input data] --> B[Short DB TX: create PENDING order, reserve stock, write outbox]
    B --> C{Commit succeeded?}
    C -- No --> D[Return error or reconcile when outcome is unknown]
    C -- Yes --> E[Separate process executes payment]
    E --> F{Payment succeeded?}
    F -- Yes --> G[Short DB TX: mark PAID, write outbox]
    F -- No --> H[Short DB TX: cancel/release stock reservation]
    G --> I[Emit receipt-sending event]
```

In this diagram, a **transactional outbox** can record events inside the same transaction as order status. Another worker publishes events to a message broker after commit, and receivers handle duplicates safely. If payment succeeded yet the response was lost, look up/reconcile before charging again. Intermediate states and compensating actions must follow real business rules.

There is no single maximum duration valid for every transaction. Tolerating a batch transaction lasting a few minutes differs from online user requests targeting hundreds of milliseconds. Define targets per workload category and measure actual durations.

## 5. Designing Short Transaction Boundaries Without Breaking Correctness

### Move Non-Transactional Work Outside

Format checks, authorization checks not needing DB reads, preparing statement inputs, pure Java computation, and external service calls should be placed **before or after** the transaction whenever possible. Open the transaction only when ready to execute the DB operations requiring atomicity.

Pre-transaction validation only screens inputs. Data can change between check time and write time, so critical invariants like "non-negative stock" must be re-verified/enforced inside the transaction, ideally via conditional SQL updates or DB constraints.

### End the Transaction Right After Invariants Are Protected

Place changes that must succeed together inside one transaction; execute SQL and commit/roll back immediately afterward. Avoid long calculations, `sleep`, HTTP calls, or scanning huge datasets while a transaction is open. When processing high volumes, consider chunked batches, checkpoints, and recoverable designs; each batch must preserve its own invariants.

### Access Data in a Consistent Order

When multiple transactions modify multiple objects, accessing them in a stable order—such as ascending ID—reduces opportunities for lock-wait cycles. This does not eliminate all deadlocks, so the application still needs error handling, rollback, and controlled retries.

### Distinguish Duration Tuning from Consistency Guarantees

Never split one transaction into two just to shave off milliseconds if doing so permits an invalid intermediate state to commit. If a business process spans multiple states or systems, model meaningful intermediate states, constraints, and compensation/reconciliation. A short transaction with the wrong boundary is still a broken design.

## 6. JDBC Example: Reserving Stock and Inserting a Record in a Short Transaction

Suppose the database has two tables:

- `inventory(product_id, available)` with non-negative `available`.
- `reservations(order_id, product_id, quantity)` with a unique constraint on `order_id` in a simplified model where each order reserves one product.

Request preparation and all non-database API calls have already taken place elsewhere. The service below executes only the two DB operations that must succeed together:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long orderId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Check condition and reduce stock in the same SQL statement.
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE inventory SET available = available - ? " +
                        "WHERE product_id = ? AND available >= ?")) {
                    update.setInt(1, quantity);
                    update.setLong(2, productId);
                    update.setInt(3, quantity);
                    if (update.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Product does not exist or insufficient stock");
                    }
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO reservations(order_id, product_id, quantity) " +
                        "VALUES (?, ?, ?)")) {
                    insert.setLong(1, orderId);
                    insert.setLong(2, productId);
                    insert.setInt(3, quantity);
                    insert.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

In this example, the `Connection` is acquired only when DB access is actually needed. The SQL operations share the same connection and transaction. If inserting the reservation fails, the deducted inventory quantity is rolled back. `UPDATE ... WHERE available >= ?` avoids checking inventory with a read followed by an uncontrolled overwrite; database constraints remain necessary.

The example assumes a transactional database, an appropriate `order_id` constraint, and a connection pool returning connections to a standard clean state upon reuse. When using plain JDBC outside a pool/framework, manage `autoCommit` restoration and connection lifecycle per system contract. For connection errors occurring right at commit, do not assume the transaction rolled back; real designs should use a unique request ID and result lookup before retrying.

### Why Not Measure SQL Duration Alone?

Measuring two separate intervals is more informative:

```java
long checkoutStarted = System.nanoTime();
try (Connection connection = dataSource.getConnection()) {
    long connectionAcquired = System.nanoTime();
    // Begin transaction and execute SQL statements ...
    // Also record marks right before COMMIT and after COMMIT finishes.
} finally {
    long end = System.nanoTime();
    // Emit metrics: connection acquisition, transaction, connection hold time.
}
```

This is a measurement outline, not a complete method: `checkoutStarted` to `connectionAcquired` shows connection acquisition wait time, while transaction duration should be measured from actual transaction start to commit/rollback. Tracking `Connection` until close/pool return helps spot cases where connections are held long after the transaction ended.

## 7. Spring: Placing `@Transactional` at the Business Data Layer

With Spring and a properly configured transaction manager, `@Transactional` methods typically express transaction boundaries in the service layer. To avoid extending transactions, move external service calls outside the transactional method:

```java
@Service
public class CheckoutService {
    private final ExternalCatalogClient catalog;
    private final ReservationTxService reservations;

    public CheckoutService(
            ExternalCatalogClient catalog,
            ReservationTxService reservations) {
        this.catalog = catalog;
        this.reservations = reservations;
    }

    public void startCheckout(long orderId, long productId, int quantity) {
        // External non-DB I/O before transaction boundary.
        catalog.validateProductForSale(productId);
        reservations.reserveAndRecord(orderId, productId, quantity);
    }
}

@Service
public class ReservationTxService {
    private final InventoryRepository inventory;
    private final ReservationRepository reservationRepository;

    public ReservationTxService(
            InventoryRepository inventory,
            ReservationRepository reservationRepository) {
        this.inventory = inventory;
        this.reservationRepository = reservationRepository;
    }

    @Transactional(timeout = 5)
    public void reserveAndRecord(long orderId, long productId, int quantity) {
        if (inventory.decrementIfAvailable(productId, quantity) != 1) {
            throw new IllegalStateException("Insufficient stock");
        }
        reservationRepository.insert(orderId, productId, quantity);
    }
}
```

This illustrative snippet assumes repositories share the same transaction manager, stock decrement is a conditional update, and `orderId` is guarded against duplicates. After calling `catalog.validateProductForSale`, data can still change; the critical stock condition is re-validated inside the transaction during the update.

Notes on `@Transactional`:

- **Proxy effectiveness:** under common Spring proxy setups, calling a `@Transactional` method from another method on the same object may bypass the interceptor. Splitting services as shown ensures the call goes through the transaction proxy.
- **Default rollback:** typically applies to `RuntimeException` and `Error`; checked exceptions may need `rollbackFor` or custom configuration.
- **Timeout:** `timeout = 5` states a time-limit intent to the transaction manager, though exact enforcement depends on the mechanism and driver. Never assume every lock wait or network operation is canceled precisely at 5 seconds.
- **Premature boundaries:** putting `@Transactional` on a controller or a service containing HTTP calls and long computations can keep transactions open wider than needed.
- **Sub-transactions:** propagation, nested transactions, and coordinating across multiple datasources are separate concerns. The annotation does not automatically turn independent systems into one atomic transaction.

## 8. Timeouts and Limits: Use the Right Type

Different timeout settings solve different problems:

| Setting | What Does It Limit? | What Not to Misunderstand |
| --- | --- | --- |
| **Pool connection acquisition timeout** | Max time a request waits to borrow a connection from the pool | Does not limit the age of an already open transaction |
| **Query/statement timeout** | Time a single SQL statement may run/wait, per DB or driver | Does not necessarily limit total duration across multiple statements and gaps between them |
| **Lock wait timeout** | Time spent waiting to acquire a lock | Does not release locks held by another transaction holding locks too long |
| **Transaction timeout** | Time budget at the transaction manager/DB layer, per platform | Semantics and precision are not identical across systems |
| **Idle-in-transaction timeout** | Time a session sits idle while keeping a transaction open, if supported by DB | Does not replace timeouts on active running queries |
| **HTTP/client timeout** | Time waiting on a network service | Does not roll back side effects already executed on the external system |

For example, PostgreSQL supports `statement_timeout`, `lock_timeout`, and `idle_in_transaction_session_timeout`. When configuring them, verify session/transaction scope, privileges, and PostgreSQL version. A timed-out SQL statement can put the transaction into an error state requiring rollback; the application must handle it cleanly before returning the connection to the pool.

Timeouts are guardrails, not an excuse to keep transactions open long. The better order is designing short transactions first, then applying timeouts and limits matching operational needs.

## 9. Measuring and Detecting Long Transactions in Production

Collect at least the following metrics, broken down by business operation type:

| Metric | Signal to Watch |
| --- | --- |
| Transaction duration p50/p95/p99 and count exceeding threshold | High tail latency; some transactions running abnormally long |
| Borrowed, idle, and waiting connections in pool | Pool waits rising even when active SQL count is low |
| Lock wait duration and sessions waiting on locks | Contention on hot rows or hot tables |
| Count of `idle in transaction` sessions and max transaction age | Application opens transactions and stalls |
| Table/undo growth rate, vacuum/purge effectiveness per DB | Potentially linked to long-lived transactions/snapshots |
| Deadlock, timeout, and retry counts | Resource contention or retries worsening load |

Use histograms for duration rather than recording only averages: a few extremely long transactions can be hidden behind thousands of fast ones. Alert thresholds should match SLOs, OLTP/batch characteristics, and real baselines; there is no rule that "every transaction over 1 second is wrong."

### Monitoring Example with PostgreSQL

The following read-only query finds sessions with active transactions, sorted by transaction start time:

```sql
SELECT
    pid,
    state,
    now() - xact_start AS transaction_age,
    now() - query_start AS current_query_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start ASC;
```

Meaning of key states:

- `active`: the session is executing a statement; it may still be waiting on a lock or I/O.
- `idle in transaction`: a transaction is still open while no statement is currently running; investigate because resources may be held.
- `wait_event_type = 'Lock'`: usually indicates the session is waiting on a lock; investigate both the lock-holding session and the access pattern involved.

`transaction_age` is derived from `xact_start` while `current_query_age` comes from `query_start`, so do not use these two columns interchangeably. Visibility into other sessions' details may be restricted by PostgreSQL configuration and privileges. On MySQL/InnoDB, inspect `information_schema.innodb_trx` alongside relevant `performance_schema` tables; tools and semantics vary across engines.

When spotting a very long transaction, correlate application request/trace IDs with DB sessions, SQL patterns, and wait intervals. Avoid logging sensitive data or dumping verbatim SQL containing sensitive parameters. Determine whether time is spent in **SQL**, **lock waits**, **connection pool waits**, or **Java/HTTP code between SQL calls** before picking a fix.

## 10. Common Mistakes

| Practice | Why It Is Problematic | Fix |
| --- | --- | --- |
| Opening a transaction as soon as an HTTP request arrives | Auth, computation, or API calls stretch the transaction | Open the transaction close to the first DB write needing atomicity |
| Optimizing individual `SELECT`s while ignoring idle time | Fast queries do not mean fast transactions | Measure transaction age, lock waits, and connection hold time |
| Increasing pool size whenever timeouts happen | Can shift bottlenecks onto the database without fixing long-held resources | Find long transactions and work holding connections needlessly |
| Splitting two dependent updates into two commits to "be faster" | Partial business states can be committed in between | Keep one short transaction for the atomic update group |
| Scanning millions of rows inside an online transaction | Holds snapshots, logs, locks, and connections for a long time | Chunk into batches with checkpoints, idempotency rules, and recoverability |
| Treating `@Transactional(timeout=...)` as the sole fix | Timeouts do not replace boundary design and error control | Tighten transaction scope; configure timeouts at appropriate layers |
| Assuming a `COMMIT` error means nothing was written | Commit outcome can be unknown on connection loss | Use idempotency keys, lookups, and reconciliation before retrying |
| Releasing connections only when GC runs | Connection pool can exhaust | Use `try-with-resources` or framework transaction management |

## 11. How to Test the Impact of Long Transactions

A useful integration test opens two or more real connections to a test database:

1. Transaction A updates a record and **does not commit yet**.
2. Transaction B attempts to update the same record and records wait time or timeout outcome.
3. Commit/roll back A and verify whether B proceeds or fails per DB rules.
4. Repeat with a version of A that commits immediately after SQL, moving non-DB work outside the transaction.
5. Compare lock wait, connection hold duration, and B's latency.

Also inject controlled failures in the second write step to verify rollback protects business invariants. Testing with mock repositories cannot prove real locking, MVCC, timeout, or rollback behavior. Timing waits can be flaky in CI; assert observable conditions and explicit test timeouts rather than brittle hardcoded millisecond thresholds.

### Self-Assessment Scenario

A Java service runs this flow:

```text
Acquire Connection from pool
Begin transaction
UPDATE products SET stock = stock - 1 WHERE id = 42
Call shipping HTTP service (takes 3 seconds)
INSERT INTO orders(...)
COMMIT
Return Connection to pool
```

Answer for yourself:

1. Which part is most likely to keep the `products` row locked the longest?
2. If the pool has few connections and many buyers purchase simultaneously, what symptom may appear?
3. Which step can be moved outside the transaction? Once moved, which business invariants must still be protected?
4. If the shipping API call succeeds yet the `INSERT` fails, does `ROLLBACK` undo the action in the shipping service?

**Hint:** the 3-second HTTP wait sitting between two SQL statements stretches the application's transaction and can keep the `UPDATE` lock held until commit. Many concurrent transactions doing this occupy connections and block other updates. Normally you record the order together with the inventory change in a short transaction, then coordinate shipping post-commit via an outbox or a retryable business status. A shipping action that already succeeded requires a separate cancellation/compensation or reconciliation mechanism, since database rollback does not affect external systems.

## 12. Takeaways for Java Persistence Design

- **Group changes that must commit together** per business invariants, and open the transaction close to when data writes start.
- **Measure separately** SQL execution time, transaction age, lock wait time, and connection hold time.
- **Keep transactions short** and release resources early; avoid waiting on HTTP, users, or long tasks between `BEGIN` and `COMMIT`.
- **Protect correctness** with conditional updates, DB constraints, suitable isolation/concurrency control, and rollback on errors.
- **Decouple multi-system work** using intermediate states, outbox, saga/compensating actions, and idempotency when needed.
- **Observe in production** using transaction age, `idle in transaction`, lock waits, and busy connection counts; configure timeouts appropriately at each layer.

Longer transactions do not automatically become safer: they hold more resources and increase contention while adding no guarantees for operations outside the database. An effective boundary is **wide enough so data is always valid at commit, and short enough so resources are returned promptly**.
