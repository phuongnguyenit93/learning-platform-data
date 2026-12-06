# Limiting Transaction and Connection Hold Times in JDBC

When optimizing database access performance in **JDBC**, more than the execution time of a single `SELECT` or `UPDATE` matters. You must also monitor **how long the application borrows a `Connection` from the pool** and **how long a transaction remains open**. If a request holds a connection too long while processing data, calling HTTP services, or waiting for user input, other requests may queue up. If a transaction drags on, the DBMS may have to hold locks, snapshots, log space, and session resources, reducing overall system throughput.

This lesson belongs to the **Performance** chapter of the **JDBC** module, tying together `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, and standard timeouts. The goals are to **measure both intervals accurately**, structure work so connections are acquired late and released early, apply sensible time budgets, handle errors/rollbacks cleanly, and avoid the misconception that a single query timeout bounds an entire transaction.

> **Principle:** Borrow a connection **only right before talking to the DB**, keep transactions **scoped strictly to operations that must be atomic**, always `commit()` or `rollback()` before returning the handle, and close via `try-with-resources`. Never rely on pool leak-reclamation to replace proper application lifecycle management.

## 1. Distinguishing Borrow Time, Connection Hold Time, and Transaction Duration

Three intervals are often discussed together yet mean different things.

| Concept | Start Milestone | End Milestone | What Is Being Occupied |
|---|---|---|---|
| **Connection acquisition time** | Start of `dataSource.getConnection()` | Handle returned or exception thrown | Thread/request may wait in pool queue; does not hold a connection yet. |
| **Connection hold time** | Pool hands `Connection` handle to application | Application calls `Connection.close()` or exits try-with-resources | A pooled connection slot is checked out and unavailable to other tasks through normal pooling. |
| **Transaction duration** | Transaction actually starts per DBMS/driver semantics | `commit()` or `rollback()` completes | Transaction context, potentially locks, snapshots, uncommitted write state, and DB resources. |
| **Statement execution time** | Start of `executeQuery()/executeUpdate()/execute()` | Call returns or throws | Part of the SQL operation's duration; `ResultSet` fetching may continue afterward. |
| **End-to-end request time** | Request received | Response completed | Also includes HTTP, authentication, computation, serialization, and other work. |

### Subtlety: `setAutoCommit(false)` Is Not Always the DBMS "Transaction Start"

`connection.setAutoCommit(false)` switches JDBC into manual transaction-completion mode. **When the DBMS actually begins a transaction and acquires snapshots/locks** may depend on the first SQL statement or engine-specific rules. To measure "transaction duration", distinguish:

- **Application-side transaction scope:** from configuring/starting a unit of work until `commit()/rollback()`.
- **Active DBMS transaction duration:** observed via transaction/lock/snapshot state exposed by the DBMS.

Never measure connection hold time and assume all of it represents DB lock-holding time.

### Two Illustrative Timelines

```text
Request A — poor design
|---- prepare data -----|------- HTTP call -------|-- SQL --|--- send email ---|
^ getConnection()                                                    ^ close()
  <-------------------- connection hold time ------------------------------>
                              ^ setAutoCommit(false)
                                <---------------- transaction ------------>

Request B — better design
|---- prepare data -----|-- required HTTP --|-- SQL/transaction --|-- send email --|
                                            ^ getConnection()    ^ close()
                                            <--- short hold ---->

Note: send email only after commit; if guaranteed delivery is required,
use a transactional outbox rather than treating email as part of the DB transaction.
```

Both requests may finish in similar total wall-clock time, yet design B consumes **far less connection time**, letting the pool serve higher concurrency. When an HTTP call must stay consistent with a DB state change, use distributed coordination patterns like outbox/saga instead of inserting an HTTP call between two SQL statements inside an open transaction.

## 2. Why Do Long Transactions Hurt Performance?

A transaction can drag out because of slow Java waits or slow SQL itself. In many DBMSs, this can cause:

- **Prolonged lock holding:** a transaction that updated rows without committing can force other transactions to wait, time out, or deadlock. Exact lock types and timing depend on DBMS and isolation level.
- **Retained snapshots/versions:** in MVCC engines, long-running read transactions can delay reclaiming old row versions or background maintenance depending on the engine.
- **Held pool connections:** even when app CPU sits idle, a checked-out connection slot cannot serve other requests normally.
- **Log and resource pressure:** large uncommitted writes consume transaction logs, transaction slots, or server memory.
- **Longer recovery time:** rolling back a transaction that modified massive data volumes can take considerable time.
- **Cascading latency:** a few slow transactions lengthen queue waits for many unrelated requests, especially in small pools.

A **read-only** transaction may not hold write locks, yet can still pin snapshots, cursors, sessions, or pool connections. Conversely, a fast `UPDATE` statement can still block other writers for seconds if the code delays calling `commit()`.

## 3. Counting Pool Slots: Impact of Connection Hold Time

Suppose a pool has **20 connections**, and every request needs one connection for DB access. If requests hold connections for **0.1 seconds** on average, the same 20 slots turn over far faster than when requests hold connections for **2 seconds** while doing external network I/O.

An intuitive upper-bound estimate of pool slot capacity, **assuming every request needs a slot for its full hold time and ignoring overhead**, is:

\[
\text{Approx. max borrows/sec}
\approx \frac{\text{available connections}}{\text{average hold time (seconds)}}
\]

With 20 slots:

| Average Hold Time | Slot Capacity in Simplified Model |
|---:|---:|
| 0.1 seconds | Roughly 200 borrows/sec |
| 0.5 seconds | Roughly 40 borrows/sec |
| 2 seconds | Roughly 10 borrows/sec |

This is **not guaranteed SQL throughput**. Real throughput is also constrained by DBMS resources, arrival patterns, latency variance, locks, CPU, network, pool acquisition overhead, and workload mix. The model merely shows why **cutting connection hold time** often outperforms expanding pool size.

When arrival rate exceeds capacity, requests queuing in `getConnection()` grow. Oversizing the pool can push the DBMS into overload, making every SQL call slower and creating a vicious feedback loop.

## 4. Standard Lifecycle: Borrow Late, Return Early

For an order-submission API, a healthy sequence is:

1. Validate input data that **does not need the DB** first.
2. Prepare values, run calculations, or call independent services without holding a connection when feasible.
3. Call `dataSource.getConnection()` immediately before the required JDBC work.
4. Open a transaction **when multiple operations must be atomic**.
5. Run the parameterized `PreparedStatement`s and check affected row counts.
6. Call `commit()` once all DB steps succeed; on failure, attempt `rollback()`.
7. Close `ResultSet`, `PreparedStatement`, and `Connection` via `try-with-resources`.
8. Only afterward execute slow non-transactional work such as rendering responses or publishing notifications via an appropriate mechanism.

```mermaid
flowchart TD
    A["Receive request"] --> B["Validate/prepare outside DB"]
    B --> C["DataSource.getConnection()"]
    C --> D["Transaction if needed"]
    D --> E["PreparedStatement: parameterized SQL"]
    E --> F{"SQL and business checks succeed?"}
    F -->|Yes| G["Connection.commit()"]
    F -->|No| H["Connection.rollback()"]
    G --> I["Close statements / Connection.close()"]
    H --> I
    I --> J["Response / post-processing"]
```

When business operations must observe the same snapshot or lock invariants, **do not split a transaction across multiple connections merely to lower hold time**. The right optimization is shrinking non-DB work inside the transaction while preserving consistency; never sacrifice atomicity for a prettier hold-time metric.

## 5. Read Example: Never Hold a Connection During External Processing

Suppose we have:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    available INTEGER NOT NULL
);
```

A repository simply reading a product name:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long productId) throws SQLException {
        String sql = "SELECT name FROM product WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, productId);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString("name") : null;
            }
        }
    }
}
```

When `findName(...)` returns, `ResultSet`, statement, and the connection handle have all closed in proper order. The service layer can proceed with JSON formatting, logging, or non-DB work **after the connection is back in the pool**.

### Structure That Holds Connections Too Long

```java
// Anti-pattern illustrating flow only, not an implementation template.
try (Connection connection = dataSource.getConnection()) {
    String payload = callRemoteApi();  // May block on network for seconds.
    prepareLargeReport(payload);       // CPU and memory, no DB needed yet.
    // Finally runs a single SELECT at the end.
}
```

This borrows the connection upfront and leaves it idle while performing non-DB work. If the HTTP call stalls for seconds, pool impact far outweighs the `SELECT` itself.

A cleaner ordering:

```java
String payload = callRemoteApi();
ReportRequest input = prepareLargeReport(payload);

// Borrow connection right at the actual JDBC operation:
// repository.findName(input.productId()) illustrates the DAO boundary.
String productName = repository.findName(input.productId());
```

This snippet **illustrates service-layer organization**; the methods and `ReportRequest` type belong to the application, not JDBC. What matters is **when the connection is borrowed**, not the method names.

## 6. Multi-Step Transactions: Keep Them Tight Without Losing Atomicity

Suppose we must create a stock reservation and decrement available inventory in the same transaction:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

Constraint syntax and rollback behavior must be verified on your DBMS/engine. This schema is illustrative, created before the practice exercises.

A JDBC implementation focused on **transaction and connection duration**:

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

    public boolean reserve(
            long reservationId,
            long productId,
            int quantity
    ) throws SQLException {
        if (reservationId <= 0 || productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation details");
        }

        String decrease = "UPDATE inventory "
                + "SET available = available - ? "
                + "WHERE product_id = ? AND available >= ?";
        String insertReservation =
                "INSERT INTO stock_reservation "
                + "(reservation_id, product_id, quantity) VALUES (?, ?, ?)";

        // Do not borrow a connection until input is validated.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement stock =
                             connection.prepareStatement(decrease);
                     PreparedStatement reservation =
                             connection.prepareStatement(insertReservation)) {

                    stock.setInt(1, quantity);
                    stock.setLong(2, productId);
                    stock.setInt(3, quantity);

                    if (stock.executeUpdate() != 1) {
                        connection.rollback();
                        return false; // Insufficient stock or missing product.
                    }

                    reservation.setLong(1, reservationId);
                    reservation.setLong(2, productId);
                    reservation.setInt(3, quantity);

                    if (reservation.executeUpdate() != 1) {
                        throw new SQLException("Failed to create reservation");
                    }
                }

                connection.commit();
                return true;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

All database operations share **one `Connection`** inside one transaction. If `INSERT` fails, `catch` rolls back the uncommitted stock decrement. If stock is insufficient, the method rolls back before returning `false`.

**Business limitation:** `reservationId` serves as primary key, yet this sample does not implement **idempotency** for retried requests. If `commit()` encounters a dropped connection, the application may not know whether the commit succeeded. Never blindly retry on connection errors; look up the request by business key, handle duplicates, and reconcile.

### A Note on Timing

Even with valid SQL, placing an HTTP call or queue wait between `stock.executeUpdate()` and `connection.commit()` stretches the transaction. While open, it can hold locks on `inventory`, blocking other reservation requests. Move external work before or after the transaction; when state must stay synchronized with external systems, use reliable patterns like a **transactional outbox** rather than holding a DB transaction open across network calls.

## 7. The "Long Read Then Write" Pattern: Separate Computation While Rechecking Data

A common workflow reads state, runs expensive calculations, and then writes an update. Keeping a transaction open during the calculation is often unnecessary, yet splitting the steps risks **stale reads**.

Unsafe example without rechecking:

```text
Transaction A reads price = 100, closes connection.
Application computes for 30 seconds.
Transaction B changes price = 120 and commits.
Application A writes based on price 100 without checking version.
```

Safer alternatives depending on business rules:

- **Optimistic locking:** read a `version` column; on write, use `UPDATE ... WHERE id = ? AND version = ?` to reject stale updates.
- **Atomic update:** fold the check and change into **one conditional `UPDATE`**, like the `available >= ?` example.
- **Pessimistic locking:** use a short transaction with `SELECT ... FOR UPDATE` when you must lock rows across read–decide–write, as supported by the DBMS.
- **Business snapshot/consistency:** if the whole computation truly requires a snapshot, keep a transaction or use an isolated read snapshot while weighing the cost.

### Version-Checked Updates Avoid Holding Locks During Computation

```sql
UPDATE product
SET name = ?, version = version + 1
WHERE id = ? AND version = ?;
```

Example assuming `product` has a `version` column maintained **consistently across all write paths**:

```java
String sql = "UPDATE product "
        + "SET name = ?, version = version + 1 "
        + "WHERE id = ? AND version = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, computedName);
    ps.setLong(2, productId);
    ps.setLong(3, versionReadEarlier);
    int changed = ps.executeUpdate();
    if (changed == 0) {
        // Row missing or modified concurrently.
        // Business layer reloads and resolves the conflict.
    }
}
```

This runs a single `UPDATE` assuming the connection's auto-commit configuration; if a caller manages transactions, `commit()/rollback()` must occur at the caller's boundary. This illustrates optimistic conflict detection, not advice to split every read–write transaction into two borrows.

## 8. Distinguishing Timeouts Across Layers

A JDBC-backed system involves multiple timeout mechanisms, each bounding **a different segment**.

| Mechanism | Scope | What It Does Not Replace |
|---|---|---|
| **Pool acquisition timeout** | Time waiting on `getConnection()` when no handle is ready. | Does not limit how long the handle is held after borrowing. |
| **`DataSource.setLoginTimeout(seconds)`** | Connection setup/login time, driver-dependent. | Does not limit SQL execution or transaction length. |
| **`Statement.setQueryTimeout(seconds)`** | Statement execution timeout per driver implementation. | Does not guarantee total transaction time, `ResultSet` processing, or commit time. |
| **`Connection.setNetworkTimeout(executor, ms)`** | Network wait cap per driver capabilities. | Not a business budget; triggering it may leave the connection broken. |
| **DBMS lock timeout** | Time a DB operation waits for a lock. | Does not cap total Java work holding the connection. |
| **DBMS statement timeout** | Server-side statement time limit per DBMS and session. | Does not bound all steps of a transaction or HTTP response. |
| **DBMS idle-in-transaction timeout** | Terminates sessions sitting idle inside an open transaction where supported. | Does not stop an active transaction running SQL continuously for a long time. |
| **Framework/manager transaction timeout** | Transaction budget enforced by a coordinator. | Does not automatically apply to plain raw JDBC code. |
| **Request/job deadline** | Maximum budget for the overall operation. | Does not automatically cancel active JDBC calls without explicit cancel/timeout integration. |
| **Pool leak detection** | Warns when a handle is held past a threshold. | Usually not a safe mechanism to kill running transactions automatically. |

### There Is No Standard `Connection.setTransactionTimeout(...)`

`java.sql.Connection` has **no** standard `setTransactionTimeout(int)` method. Never invent such a JDBC call. To bound an entire transaction, combine:

1. **Clean business boundaries:** keep unrelated I/O outside transactions.
2. **Application-level deadline/budget:** track remaining time and refuse starting further operations once exhausted.
3. **Per-statement query timeout:** set `setQueryTimeout(...)` from remaining budget when supported by the driver.
4. **DBMS-side transaction/statement/idle-in-transaction timeouts:** syntax and permissions vary by product; check DBMS docs.
5. **Transaction manager** if a framework owns transactions, using its timeout policy and JDBC integration.

**No combination forms an absolute hard real-time deadline.** Query timeout takes integer seconds, drivers may cancel lazily, `commit()` can block on the network, and apps cannot force instantaneous DBMS responses in every failure mode.

## 9. Using a Time Budget to Bound a Unit of Work

In Java, `System.nanoTime()` is suited for tracking **elapsed duration**, not external wall-clock timestamps. Use it to check remaining budget before starting each SQL statement and before committing.

A basic helper pattern:

```java
import java.sql.SQLTimeoutException;
import java.util.concurrent.TimeUnit;

public final class TransactionBudget {
    private final long startedNanos;
    private final long budgetNanos;

    public TransactionBudget(long maxDurationMillis) {
        if (maxDurationMillis <= 0) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.budgetNanos = TimeUnit.MILLISECONDS.toNanos(maxDurationMillis);
        this.startedNanos = System.nanoTime();
    }

    public int secondsForNextStatement() throws SQLTimeoutException {
        long elapsed = System.nanoTime() - startedNanos;
        long remaining = budgetNanos - elapsed;

        if (remaining <= 0) {
            throw new SQLTimeoutException("Transaction budget exhausted");
        }

        // Round UP to avoid 0, which disables query timeout in JDBC.
        long billion = TimeUnit.SECONDS.toNanos(1);
        long seconds = remaining / billion;
        if (remaining % billion != 0) {
            seconds++;
        }
        return (int) Math.min(seconds, Integer.MAX_VALUE);
    }

    public void requireRemaining() throws SQLTimeoutException {
        if (System.nanoTime() - startedNanos >= budgetNanos) {
            throw new SQLTimeoutException("Transaction budget exhausted");
        }
    }
}
```

Usage when **the application itself owns the JDBC transaction**:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    TransactionBudget budget = new TransactionBudget(3_000);

    try {
        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE inventory SET available = available - ? "
                + "WHERE product_id = ? AND available >= ?")) {

            ps.setQueryTimeout(budget.secondsForNextStatement());
            ps.setInt(1, quantity);
            ps.setLong(2, productId);
            ps.setInt(3, quantity);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Insufficient stock or missing product");
            }
        }

        // If budget expired in Java before commit, do not proceed to commit.
        budget.requireRemaining();
        connection.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

The snippet assumes `dataSource`, `quantity`, and `productId` are supplied and validated by the caller; it illustrates **time budgeting**, not a complete business service.

### Limits of the Deadline Pattern

The pattern above **does not strictly enforce finishing in 3 seconds**:

- `setQueryTimeout()` accepts **whole integer seconds**. With 100 ms remaining, rounding up to 1 second allows the statement to overshoot the budget. Rounding down to `0` would be worse because `0` means "no timeout".
- `requireRemaining()` checks before commit; `commit()` itself can still block past the budget, and there is no portable `Connection.setCommitTimeout(...)`.
- Cancellation latency, timeout detection, and transaction state after a timeout depend on the driver and DBMS.
- Checking `System.nanoTime()` **does not interrupt a running SQL statement or thread**. Active cancellation requires integrating `Statement.cancel()` or server/manager limits.
- Never treat a `SQLTimeoutException` as proof that no changes occurred. Roll back, handle rollback failures, and reconcile when commit outcomes are uncertain.

Therefore, combine request-level deadlines with **DBMS- or framework-enforced** statement/transaction limits rather than claiming this helper guarantees hard SLAs.

## 10. Reading Large `ResultSet`s Also Holds Connections Open

A `SELECT` can execute quickly yet return **500,000 rows**. Iterating through `ResultSet.next()` for minutes keeps `Connection` checked out the whole time. `setQueryTimeout(5)` does not guarantee the entire `rs.next()` loop and Java processing finish in 5 seconds across all drivers.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT id, payload FROM event_log ORDER BY id")) {

    ps.setFetchSize(500); // Hint; streaming depends on driver.
    ps.setQueryTimeout(30);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Extract only needed values.
            long id = rs.getLong("id");
            String payload = rs.getString("payload");

            // Avoid slow HTTP calls inside a connection-holding loop.
            consumeLocally(id, payload);
        }
    }
}
```

This is illustrative; `consumeLocally` is application-defined, not a JDBC API. It should process quickly or write to bounded memory rather than buffering all rows into a `List`.

Ways to shorten connection hold time:

- `SELECT` only needed columns, with selective predicates and appropriate indexes.
- Limit rows in SQL (pagination/`FETCH FIRST`/`LIMIT` per DBMS) when the full dataset is unnecessary.
- For long-running batch scans, use **keyset pagination** and checkpoints so connections are borrowed and released per page.
- When streaming a large `ResultSet` is required, tune `fetchSize` for row width, network, and driver; close cursors/transactions promptly.
- For large LOB payloads, stream per column when supported by the driver instead of assuming `getString()/getBytes()` fits safely in memory.
- Avoid long read transactions or pinned snapshots on MVCC databases when unnecessary.

**Trade-off:** paging across multiple transactions can see concurrent modifications between pages; one long snapshot transaction gives consistency at the expense of server resources. Decide based on consistency requirements, not hold time alone.

## 11. Why Calling External Services Inside a Transaction Is Risky

Suppose a payment flow does:

```text
BEGIN DB transaction
  1. UPDATE order status
  2. Call payment gateway over HTTP (can time out)
  3. INSERT payment history
COMMIT DB transaction
```

If step 2 stalls for 10 seconds, the open connection and transaction are held the entire time. Worse, a JDBC database transaction **cannot roll back a payment already processed by an external gateway** via `Connection.rollback()`.

Usually a better structure separates DB transactions from external calls using explicit coordination:

- **Transactional outbox:** a short DB transaction writes state and an outbox event row, then commits; a worker delivers externally later with idempotency.
- **Saga/compensation:** each step runs a local transaction, handling failures via compensating actions.
- **Idempotency keys:** retried requests avoid duplicate charges or orders.
- **Status inquiry/reconciliation:** when an HTTP or commit response is lost, query actual status before retrying.

Do not blindly claim every HTTP call between two SQL statements must disappear: occasional special workflows have strict requirements. Still, understand that **holding a DB transaction open never provides atomicity across a DB and an HTTP service**.

## 12. DBMS and Pool Limits: Additional Safeguards

### Server-Side Statement and Transaction Timeouts

Many DBMSs offer settings such as:

- **Statement timeout:** cancels SQL statements exceeding a threshold.
- **Lock wait timeout:** aborts statements waiting too long for locks.
- **Idle-in-transaction timeout:** terminates sessions sitting idle inside open transactions.
- **Session/transaction resource limits:** product-specific quotas.

Setting names, units, session vs. database scope, required privileges, and rollback behavior **differ across PostgreSQL, MySQL, SQL Server, Oracle, and others**. Having an "idle in transaction" timeout does not mean a DBMS provides a universal **maximum active transaction duration** across busy transactions.

**Never treat DBMS-specific session configuration SQL as portable JDBC.** If you set session variables on pooled connections, check whether they persist to the next borrower and whether the pool resets them. Never let Request A silently change Request B's timeout.

### Pool Acquisition Timeout and Connection Leak Detection

A pooled `DataSource` typically provides:

- **Acquisition timeout:** wait limit when calling `getConnection()`. This bounds time **before** borrowing a handle.
- **Leak detection threshold:** logs a warning when a handle stays checked out too long. Warnings do not mean the pool can safely abort an active transaction.
- **Max lifetime/idle timeout:** age and idle eviction policies for physical connections. They do not replace closing handles promptly in application code.
- **Active/idle/pending metrics:** track connection saturation.

Never expand pool size indefinitely to hide slow transactions. Oversized pools drive DB concurrency past saturation, making transactions even slower and driving hold times higher.

## 13. Measuring Hold Time and Transaction Time in the Application

To verify whether an optimization actually helped, separate **waiting to borrow a connection** from **holding the connection after acquiring it**.

Measurement pattern:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void measuredRead(DataSource dataSource)
        throws SQLException {
    long borrowStarted = System.nanoTime();

    try (Connection connection = dataSource.getConnection()) {
        long acquiredAt = System.nanoTime();

        try {
            // Execute prepared JDBC work and close statements/result sets.
            // Timing skeleton only; replace with actual SQL work.
        } finally {
            long beforeClose = System.nanoTime();
            double borrowMs = (acquiredAt - borrowStarted) / 1_000_000.0;
            double activeMs = (beforeClose - acquiredAt) / 1_000_000.0;
            System.out.printf("acquisitionMs=%.2f holdApproxMs=%.2f%n",
                    borrowMs, activeMs);
        }
    }
}
```

**Measurement limitation:** `holdApproxMs` measures from handle acquisition to **right before automatic `close()`**; it omits the time spent inside `close()`. To time exact pool return, instrument the pool or wrap the `close()` boundary; do not label this approximation as "exact total connection hold time".

Similarly, to measure application-level transaction scope:

```java
long transactionStarted = System.nanoTime();

connection.setAutoCommit(false);
try {
    // JDBC operations inside the transaction.
    connection.commit();
} catch (SQLException | RuntimeException error) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
} finally {
    long elapsedNanos = System.nanoTime() - transactionStarted;
    System.out.println("transactionScopeMs="
            + elapsedNanos / 1_000_000.0);
}
```

This snippet assumes the connection is managed externally and solely illustrates transaction timing. **Never run this manual commit/rollback block inside a framework-managed transaction** where a transaction manager owns the boundary.

### Pool and DBMS Metrics

Alongside Java timings, track:

| Metric | What It Diagnoses |
|---|---|
| `getConnection()` acquisition latency p95/p99 | Are requests queuing behind long-held connections? |
| Active/idle/pending connections | Is the pool saturating regularly? |
| Connection hold time p50/p95/p99 | Do requests hold connections disproportionately longer than SQL execution? |
| DBMS transaction age/duration | Are long-lived transactions lingering on the server? |
| Idle-in-transaction sessions | Is application code opening transactions and stalling outside the DB? |
| Lock waits / blocked sessions | Which transactions are blocking others? |
| Statement execution/fetch duration | Are queries slow in SQL, network, or `ResultSet` iteration? |
| DB CPU, I/O, logs, MVCC/vacuum pressure | Which server resource limits throughput? |
| Commit/rollback errors | Are transactions failing or leaving uncertain commit states? |

**Never log raw SQL containing sensitive data or user parameters.** Log query names, trace IDs, durations, SQLState, error codes, and transaction status; keep credentials and secret payloads out of logs.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Borrowing a connection upfront, then calling HTTP or heavy CPU before DB work | Ties up pool slots while no SQL runs. | Prepare inputs first; borrow right before SQL. |
| Wrapping email/notification delivery inside a DB transaction | Holds locks/snapshots long; DB rollback cannot unsend emails. | Decouple work via outbox or proper coordination. |
| Thinking `setAutoCommit(false)` sets a transaction timeout | JDBC never caps total transaction time automatically. | Combine deadlines, query timeouts, and DBMS/framework limits. |
| Treating `setQueryTimeout(5)` as a 5-second connection-return guarantee | Query timeout does not cover fetch loops, commits, or Java work. | Measure hold time, manage full lifecycles and budgets. |
| Closing a connection with an unresolved transaction state | Pool must clean up messy state; risks leaks or errors. | Explicitly commit or roll back before `close()`. |
| Resetting `setAutoCommit(true)` before rolling back | Can implicitly commit pending changes. | Roll back or commit per business logic before resetting state. |
| Leaving large `ResultSet`s open | Pins cursors, statements, and connections longer than needed. | Use `try-with-resources` and consume promptly. |
| Buffering all rows into a `List` despite small `fetchSize` | Heap still grows with entire result set. | Stream or use keyset pagination/checkpoints. |
| Splitting every SQL onto its own connection just to cut hold time | Breaks atomicity and exposes inconsistent reads. | Keep atomic steps together in one short transaction. |
| Retrying one failed statement inside an errored transaction | Transaction state may be unusable or partially applied. | Roll back and retry the whole transaction safely when idempotent. |
| Canceling JDBC via `Thread.interrupt()` assuming SQL stops immediately | Driver/DBMS may keep running the statement. | Use `Statement.cancel()` when supported and manage JDBC state. |
| Setting per-request session timeouts without resetting | Different timeouts leak across pool borrowers. | Configure consistently and reset per pool contract. |
| Raising max pool size to fix all timeouts | Can overload DBMS and slow transactions further. | Investigate hold time, SQL, locks, and workload first. |
| Retrying immediately after network drop during `commit()` | Can duplicate already-committed business actions. | Use idempotency, reconciliation, and uncertain-state handling. |

## 15. Practice: Measuring and Shortening Resource Hold Times

Run these against a test database with a monitored pool and sensible limits. Never hold artificial locks or induce timeouts on shared data.

### Exercise 1 — Early Borrow vs. Late Borrow

1. Build a simulated endpoint running a fast `SELECT` plus a few hundred milliseconds of non-DB `sleep`/computation.
2. In Run A, call `getConnection()` before the wait; in Run B, call it after the wait.
3. Compare request latency, connection hold time, and pool pending queue under increasing concurrency.
4. Explain why request latency barely changes even as pool throughput rises.

### Exercise 2 — Short vs. Lock-Holding Transactions

1. Connection A starts a transaction, `UPDATE`s a row, and pauses before committing.
2. Connection B tries updating the same row; measure lock wait or timeout error.
3. Finish A with `commit()`/`rollback()`, observing whether B proceeds per DBMS behavior.
4. Repeat with A committing immediately after `UPDATE` and compare wait times.

### Exercise 3 — Fast SQL, Slow `ResultSet` Loop

Query tens of thousands of rows, measuring `executeQuery()` separately from first `rs.next()` through completion. Intentionally add small per-row CPU work and watch hold time. Try trimming columns, tuning fetch size, and paginating if consistency requirements allow.

### Exercise 4 — Per-Statement Transaction Budget

Use `TransactionBudget` with a short test timeout. Before each SQL call, invoke `secondsForNextStatement()`; before commit, invoke `requireRemaining()`. Exhaust the budget between two SQL calls and confirm the rollback path triggers. Note how integer-second rounding **cannot guarantee a hard deadline**.

### Exercise 5 — Pool Exhaustion

Configure a tiny pool in a test environment and send concurrent requests holding connections too long. Watch active/idle/pending counts and acquisition timeouts. Then move non-DB work outside the borrow scope and re-run the identical workload. Never treat pool-size increases as the default fix.

### Exercise 6 — Checking Idle-in-Transaction

If your DBMS exposes idle-in-transaction metrics, start a transaction and pause application code briefly without issuing SQL in a controlled test. Inspect session metrics, then roll back and close. Read your DBMS documentation on idle-transaction limits; never run experimental session-config SQL against production pools.

### Exercise 7 — Uncertain Commit Outcomes

Simulate a dropped response during commit in a test harness, then reconcile using `reservation_id`/business key. Distinguish "committed, response lost" from "not committed", and build idempotent handling before enabling automatic retries.

## 16. Self-Check Questions

**1. Is connection hold time always equal to transaction duration?**

No. An app can hold a connection outside a transaction, or start a transaction after borrowing the handle. When a transaction becomes active on the DBMS also depends on the driver and engine.

**2. Why can a large read-only transaction cause performance problems without updating rows?**

Because it can pin connections, cursors, snapshots, or session resources; under MVCC it can also interfere with cleaning up old row versions.

**3. Does `Statement.setQueryTimeout(5)` guarantee every transaction finishes within 5 seconds?**

No. It targets driver-level statement execution time, not Java iteration loops, fetching, subsequent statements, or commit latency.

**4. Can you close a connection without committing/rolling back and trust the pool to fix it?**

No. The transaction owner must end transactions explicitly; pool behavior on dirty transactions varies and never replaces business error handling.

**5. When should computation be moved outside a transaction?**

Whenever the computation does not require holding a DB snapshot or locks throughout execution; re-verify data via atomic updates, version checks, or suitable consistency mechanisms if state might change concurrently.

**6. Why should you avoid HTTP calls between two SQL statements in an open transaction?**

It stretches connection and lock hold times without making the HTTP call atomic with the DB transaction. Use coordination patterns like outbox/saga when external systems participate.

**7. Since `TransactionBudget` can time out before commit, does it guarantee the whole transaction finishes on time?**

No. The pattern only checks budget between steps, while query timeouts have integer-second granularity and commit/rollback can still block past the budget.

**8. If a pool has 20 connections, does growing it to 100 always lower latency?**

No. If the DBMS or lock contention is the bottleneck, higher concurrency can make everything slower. Inspect hold time, lock waits, and DB capacity first.

## 17. Checklist for JDBC Services and Repositories

- **Borrow boundary:** did you avoid calling `getConnection()` too early and guarantee `close()` on every path?
- **Transaction boundary:** do SQL statements needing atomicity run on the same `Connection` with explicit `commit()/rollback()`?
- **Non-DB work:** are HTTP calls, emails, heavy CPU work, and user waits moved outside transactions where appropriate?
- **Time budgets:** did you distinguish pool acquisition timeout, query timeout, lock/network timeout, and overall deadline without treating any one setting as sufficient alone?
- **Error handling:** do you preserve `SQLState`, handle rollback failures, and avoid blind retries on uncertain commits?
- **Large reads:** do you use tight projections, driver-appropriate fetch sizes, pagination/checkpoints where suitable, and prompt `ResultSet` closing?
- **Concurrency:** do you have optimistic/pessimistic locking or atomic SQL to protect invariants when shortening transactions?
- **Pool observability:** are you tracking acquisition latency, active/idle/pending counts, p95/p99 hold times, and leak warnings?
- **DBMS observability:** are you tracking transaction age, idle-in-transaction sessions, lock waits, and server resources?
- **Verification:** have you tested errors/timeouts and measured gains on a DBMS, JDBC driver, network, and workload close to production?

**Key takeaway:** Optimizing JDBC is not only about making `executeQuery()` fast, but also **minimizing `Connection` hold times and transaction durations while preserving business invariants**. Complete non-DB work beforehand, borrow connections just in time, keep atomic SQL operations in tight transactions, enforce layered deadlines and timeouts, close resources reliably, and measure from the application, pool, and DBMS sides. Never compromise atomicity or guess commit outcomes merely to report shorter hold times.
