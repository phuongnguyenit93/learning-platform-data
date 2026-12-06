# Simulating Timeouts and Indeterminate Commit Outcomes

**Context:** A Java service using **JDBC** records an inventory reservation request. The application sends `INSERT`/`UPDATE` statements through `PreparedStatement`, then calls `Connection.commit()`. At that exact moment, the connection drops or the confirmation reply never arrives. Java catches `SQLException`, yet on the DBMS side the transaction may have **committed** or **rolled back**. If the service blindly reruns `UPDATE inventory SET available = available - ?`, stock can be deducted twice.

This lesson belongs to the **Integrated Practice** chapter of the **JDBC** module. You will run a lab combining `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, unique constraints, two-connection verification, and controlled fault injection. The key takeaway is that **two attempts can throw the exact same error at `commit()` while leaving two opposite states in the database**:

- **Commit actually completed, reply lost:** DB deducted stock; Java received no confirmation.
- **Rollback actually completed, reply lost:** DB did not deduct stock; Java also received no confirmation.

We construct both **reproducible** scenarios using a test `Connection` wrapper. Next, a fresh read against the primary DB reconciles the outcome. If the request record is not visible yet, we must still record the outcome as **unconfirmed**, rather than guessing from the exception alone.

> **Safety goal:** Every business intent carries a fixed `request_id`. That `request_id` is written together with the stock deduction in **one transaction**, protected by a `PRIMARY KEY`. Retries reuse the same key and payload, stay bounded, and verify state before confirming. This lab does not claim to replicate every real-world network failure nuance of every driver/DBMS.

## 1. Objectives and completion criteria

After this lab, you should be able to:

1. Distinguish a **SQL execution/lock timeout** from an **indeterminate commit outcome**, never equating `SQLException` with a guaranteed rollback.
2. Use `autoCommit=false`, `commit()`, `rollback()`, and `try-with-resources` to manage a multi-statement write unit.
3. Inject controlled faults at the `Connection.commit()` boundary, producing **two distinct DB truths** behind **one identical client error**.
4. Design `request_id` and `PRIMARY KEY` so retries cannot repeat cumulative effects.
5. Use `DataSource` to acquire a **fresh connection to a consistent read source** to distinguish `APPLIED`, `PAYLOAD_CONFLICT`, and `NOT_YET_CONFIRMED`.
6. Write integration tests asserting row counts and inventory after commit/rollback, including retrying with the same key.
7. Understand the limits of in-process simulation versus real packet drops, killed Java processes, or DBMS failovers.

### What you must *not* conclude from the experiment

| Observation | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| `commit()` returns normally. | Driver acknowledged transaction completion. | External APIs/emails also succeeded. |
| `commit()` throws `SQLException`. | App lacks a trustworthy commit confirmation. | DB definitely rolled back. |
| `rollback()` succeeds **before ever calling commit**. | Uncommitted transactional changes were undone. | External side effects outside DB were undone. |
| Fresh read sees `request_id` with matching payload. | Given the atomic transaction design, the operation applied. | It is safe to re-execute the write. |
| Fresh read **does not see** `request_id`. | No evidence yet that the record committed at read time. | The first transaction definitely rolled back. |
| Retry hits `PRIMARY KEY`. | Another row with that key cannot be accepted by the DB. | You can skip checking payload or business outcome. |

## 2. Environment, database, and sample data setup

**Prerequisites:** JDK 11 or later, JDBC driver for your DBMS, a `DataSource` pointing to a **dedicated test DB**, an account with table-creation and CRUD privileges, and a project mechanism to configure `DataSource` from environment settings. You may use PostgreSQL or another relational DBMS supporting transactions and primary keys. Lab code calls only **standard JDBC APIs**, though DDL may need minor dialect tweaks.

> **Never use a production database.** This lab wipes fixtures and simulates transaction failures. With pools, inspect rollback/eviction policies on broken connections; for clearest observation in the first run, you can use an unpooled `DataSource`. When using containers, do not treat an in-memory DB's behavior as proof of production engine behavior.

Schema:

```sql
CREATE TABLE lab_inventory (
    sku BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE lab_reservations (
    request_id VARCHAR(100) PRIMARY KEY,
    sku BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (sku) REFERENCES lab_inventory(sku)
);

INSERT INTO lab_inventory (sku, available)
VALUES (101, 10);
```

`lab_inventory` tracks current stock. `lab_reservations` both records fulfilled requests and serves as the **idempotency marker**. Contract:

- One unique request has a specific `request_id`, `sku`, and `quantity`.
- In the **same transaction**, insert `request_id` and subtract `quantity` from `available` if sufficient stock remains.
- If deducting stock fails, the **entire transaction** rolls back, including `request_id`.
- Once committed, the `request_id` record and stock change **coexist together**.
- When two requests share `request_id`, at most one transaction may commit creating that key. Any subsequent attempt must **reconcile**, never deduct stock again.

**Per-test fixture reset**, run against a test-owned DB/schema with no parallel tests:

```sql
DELETE FROM lab_reservations;
UPDATE lab_inventory SET available = 10 WHERE sku = 101;
```

Run both resets inside **one setup transaction** and commit before the test starts. `lab_inventory` is pre-seeded with `sku=101`; if recreating the schema per run, insert that seed row first. When fixtures span multiple SKUs, never delete other tests' data.

## 3. Event timelines for the two indeterminate commit outcomes

Simulated via a wrapper over `Connection.commit()`: it delegates to the physical DB connection, then deliberately throws `SQLException` back to business code. Because the exception originates at the **same call site**, the service cannot determine success from catching the error alone.

```mermaid
sequenceDiagram
    participant S as JDBC Service
    participant W as Test Wrapper
    participant D as DBMS
    S->>D: INSERT request_id and UPDATE inventory
    S->>W: commit()
    alt Committed, reply lost
        W->>D: COMMIT
        D-->>W: Committed
        W--xS: Simulated SQLException
    else Rolled back, reply lost
        W->>D: ROLLBACK
        D-->>W: Rolled back
        W--xS: Simulated SQLException
    end
    Note over S,D: Java only sees SQLException at commit()
    S->>D: SELECT request_id on fresh connection
    D-->>S: Applied / not yet confirmed
```

In real network failures, the driver might not have sent commit yet, be mid-send, have committed on the DB, have rolled back on the DB, or dropped **before learning the result**. This wrapper deterministically creates **two known DB states from the test harness's perspective**; application logic **must never peek at the wrapper's internal mode** to decide retries.

| Test mode | What does the wrapper do when service calls `commit()`? | DB after first attempt | Outcome seen by Java |
| --- | --- | --- | --- |
| `NONE` | Executes normal `commit()`. | Deducts `10 → 7`; saves request. | Confirmed success. |
| `COMMIT_THEN_THROW` | Real commit, then throws simulating lost reply. | Deducts `10 → 7`; saves request. | **UNKNOWN**. |
| `ROLLBACK_THEN_THROW` | Real rollback, then throws simulating lost reply. | Stays `10`; no request row. | **UNKNOWN**. |

**Why explicitly roll back in the third mode?** To avoid depending on how a particular DBMS handles closing a connection with an open transaction, while proving the same `commit()` exception can correspond to **two completely opposite final states**. This simulates an application-layer contract test, **not** exact TCP packet behavior.

## 4. Code design: separating application logic from fault injection

We build three components:

1. **`CommitFaultProxy`:** a JDK dynamic proxy intercepting only `commit()` and forwarding all other JDBC calls untouched, either succeeding or throwing `SQLException` after a real commit or rollback depending on mode.
2. **`ReservationLab`:** uses a `Connection` to insert the request row and deduct inventory in one transaction; returns **`ACKNOWLEDGED`**, **`ROLLED_BACK_BEFORE_COMMIT`**, or **`UNKNOWN`**.
3. **`verify(...)`:** opens a **different connection** to inspect committed state by `request_id` and compare `sku`/`quantity`, returning **`APPLIED`**, **`PAYLOAD_CONFLICT`**, or **`NOT_YET_CONFIRMED`**.

Decision flowchart:

```mermaid
flowchart TD
    A[Run transaction with fixed request_id] --> B{commit acknowledged?}
    B -->|Yes| C[ACKNOWLEDGED]
    B -->|No or SQLException| D[Reconcile with fresh Connection]
    D --> E{request_id record exists?}
    E -->|Yes and payload matches| F[APPLIED: do not write again]
    E -->|Yes but payload differs| G[PAYLOAD_CONFLICT: reject]
    E -->|Not found or check failed| H[NOT_YET_CONFIRMED]
    H --> I{Retryable error and budget left?}
    I -->|Yes| J[Backoff outside Connection, retry same key]
    I -->|No| K[Persist unconfirmed state, reconcile later]
    J --> A
```

**Never treat `NOT_YET_CONFIRMED` as “guaranteed failed.”** In real systems, the old transaction may still be executing, or a lagging replica / stale snapshot may hide it. Keeping the **`PRIMARY KEY` and reusing the exact `request_id`** protects concurrent retries; bounding attempts and backing off avoids overloading the DB.

## 5. Java code: `CommitFaultProxy` simulating lost acknowledgment

The proxy uses `java.lang.reflect.Proxy` and unwraps `InvocationTargetException` when delegating to the real `Connection`. It alters only `commit()`; all other methods including `close()` execute on the real connection.

```java
// CommitFaultProxy.java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;

public final class CommitFaultProxy {
    public enum Mode {
        NONE,
        COMMIT_THEN_THROW,
        ROLLBACK_THEN_THROW
    }

    private CommitFaultProxy() {
    }

    public static Connection wrap(Connection physical, Mode mode) {
        Objects.requireNonNull(physical);
        Objects.requireNonNull(mode);

        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[] {Connection.class},
                (proxy, method, args) -> {
                    if ("commit".equals(method.getName())
                            && method.getParameterCount() == 0) {
                        switch (mode) {
                            case COMMIT_THEN_THROW:
                                physical.commit();
                                throw lostReply();
                            case ROLLBACK_THEN_THROW:
                                physical.rollback();
                                throw lostReply();
                            case NONE:
                                physical.commit();
                                return null;
                            default:
                                throw new AssertionError("Unknown fault mode");
                        }
                    }

                    try {
                        return method.invoke(physical, args);
                    } catch (InvocationTargetException failure) {
                        // Do not wrap SQLException in reflection error.
                        throw failure.getCause();
                    }
                });
    }

    private static SQLException lostReply() {
        // 08S01 here ONLY simulates a communication failure.
        // Do not assume every real driver returns this SQLState.
        return new SQLException(
                "SIMULATED: reply lost during commit()",
                "08S01");
    }
}
```

**Never deploy this fault-injection proxy to production.** It is strictly for lab use—not a substitute for network proxies, DBMS fault tools, failover tests, or process kills. `ROLLBACK_THEN_THROW` intentionally rolls back **inside the wrapper**, yet the service above **has no knowledge** of that. Likewise, `COMMIT_THEN_THROW` commits for real while the service sees only `SQLException`.

**Important JDBC detail:** the return of `Connection.commit()` **is not a business record**. If its reply drops, you cannot inspect a flag on that old `Connection` to prove whether commit succeeded; rely on data contracts (idempotency keys) and reconciliation queries.

## 6. Java code: write transaction with idempotency key

The class below uses:

- A `DataSource` to acquire attempt connections, pointing to the **same primary DB** queried during reconciliation.
- Two `PreparedStatement`s inside **one transaction**: insert `request_id`, then update inventory.
- A `commitStarted` flag separating **pre-commit** failures from **commit-time** failures.
- Rollback attempted on pre-commit errors; if rollback itself fails, status becomes `UNKNOWN`.
- Never forcing `setAutoCommit(true)` when transaction state is indeterminate.

```java
// ReservationLab.java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class ReservationLab {
    private final DataSource primary;

    public ReservationLab(DataSource primary) {
        this.primary = Objects.requireNonNull(primary);
    }

    public enum AttemptState {
        ACKNOWLEDGED,
        ROLLED_BACK_BEFORE_COMMIT,
        UNKNOWN
    }

    public enum Verification {
        APPLIED,
        PAYLOAD_CONFLICT,
        NOT_YET_CONFIRMED
    }

    public static final class Request {
        public final String requestId;
        public final long sku;
        public final int quantity;

        public Request(String requestId, long sku, int quantity) {
            if (requestId == null || requestId.isEmpty()
                    || requestId.length() > 100
                    || sku <= 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid request_id, sku, or quantity");
            }
            this.requestId = requestId;
            this.sku = sku;
            this.quantity = quantity;
        }
    }

    public static final class Attempt {
        public final AttemptState state;
        public final SQLException failure;

        Attempt(AttemptState state, SQLException failure) {
            this.state = state;
            this.failure = failure;
        }
    }

    public Attempt reserve(
            Request request, CommitFaultProxy.Mode fault)
            throws SQLException {
        Objects.requireNonNull(request);
        Objects.requireNonNull(fault);

        // Use this wrapper only in tests; never in production.
        try (Connection c =
                     CommitFaultProxy.wrap(primary.getConnection(), fault)) {
            if (!c.getAutoCommit()) {
                throw new SQLException(
                        "Lab requires initial autoCommit=true");
            }
            c.setAutoCommit(false);

            boolean commitStarted = false;
            boolean safelyEnded = false;
            SQLException originalError = null;
            try {
                insertRequest(c, request);
                debitInventory(c, request);

                commitStarted = true;
                c.commit(); // Fault proxy may throw after COMMIT/ROLLBACK.
                safelyEnded = true;
                return new Attempt(AttemptState.ACKNOWLEDGED, null);
            } catch (SQLException failure) {
                originalError = failure;
                if (!commitStarted) {
                    try {
                        c.rollback();
                        safelyEnded = true;
                        return new Attempt(
                                AttemptState.ROLLED_BACK_BEFORE_COMMIT,
                                failure);
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                }
                // Commit was already called or rollback failed:
                // do not assume whether DB committed.
                return new Attempt(AttemptState.UNKNOWN, failure);
            } finally {
                if (safelyEnded) {
                    try {
                        c.setAutoCommit(true);
                    } catch (SQLException resetError) {
                        if (originalError != null) {
                            originalError.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
                // For UNKNOWN, do not force autoCommit=true; connection must
                // be safely reset or evicted by pool/driver on close().
            }
        }
    }

    private static void insertRequest(Connection c, Request request)
            throws SQLException {
        String sql = "INSERT INTO lab_reservations "
                   + "(request_id, sku, quantity) VALUES (?, ?, ?)";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, request.requestId);
            ps.setLong(2, request.sku);
            ps.setInt(3, request.quantity);
            ps.setQueryTimeout(5);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to record request_id");
            }
        }
    }

    private static void debitInventory(Connection c, Request request)
            throws SQLException {
        String sql = "UPDATE lab_inventory "
                   + "SET available = available - ? "
                   + "WHERE sku = ? AND available >= ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setInt(1, request.quantity);
            ps.setLong(2, request.sku);
            ps.setInt(3, request.quantity);
            ps.setQueryTimeout(5);
            if (ps.executeUpdate() != 1) {
                // Lab uses SQLException for brevity; production should
                // distinguish business insufficient-stock from timeouts.
                throw new SQLException("SKU not found or insufficient stock");
            }
        }
    }

    public Verification verify(Request request) throws SQLException {
        Objects.requireNonNull(request);
        String sql = "SELECT sku, quantity "
                   + "FROM lab_reservations WHERE request_id = ?";

        // Fresh read on primary, never reusing old transaction/snapshot.
        try (Connection c = primary.getConnection()) {
            if (!c.getAutoCommit()) {
                throw new SQLException(
                        "Verification must use a fresh standalone read");
            }
            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setString(1, request.requestId);
                ps.setQueryTimeout(5);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        return Verification.NOT_YET_CONFIRMED;
                    }
                    if (rs.getLong("sku") != request.sku
                            || rs.getInt("quantity") != request.quantity) {
                        return Verification.PAYLOAD_CONFLICT;
                    }
                    return Verification.APPLIED;
                }
            }
        }
    }

    public int available(long sku) throws SQLException {
        String sql = "SELECT available FROM lab_inventory WHERE sku = ?";
        try (Connection c = primary.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, sku);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("SKU not found");
                }
                return rs.getInt(1);
            }
        }
    }
}
```

**Correctness notes:**

1. `request_id` is inserted **before** `UPDATE` and committed **with** `UPDATE`. Thus, whenever a fresh connection observes the committed request row, the stock deduction occurred inside that same transaction.
2. `PRIMARY KEY (request_id)` is the DBMS's defense against duplicates even when two retries run concurrently. A `SELECT` before `INSERT` **never** replaces a unique constraint.
3. After attempt 1 commits, retrying the same key hits a unique violation at `INSERT`. `reserve()` returns `ROLLED_BACK_BEFORE_COMMIT` for the **retry attempt**, which **never implies the first attempt failed**. Reconcile after errors.
4. `executeUpdate() == 1` confirms only that the statement affected one row; under `autoCommit=false`, it **does not** prove the transaction committed.
5. `setQueryTimeout(5)` applies to statements per driver support; it does not cap `commit()`, network delays, or the whole request to 5 seconds.
6. Pooled `Connection.close()` is not proof of rollback. After a **real** commit error, production pools/drivers must **avoid reusing a session with unknown state**, potentially evicting the physical connection. In the lab, both simulated modes explicitly commit or roll back before throwing, so the real state is inspectable.
7. The example assumes `DataSource` yields connections with `autoCommit=true`. When a framework transaction manager owns the connection, never toggle auto-commit like this lab code; let the manager own boundaries and inject faults at that layer.

### Errors that can occur *outside* the `SQLException` catch block

If `getConnection()`, `setAutoCommit(false)`, or `Connection.close()` throws after returning, `reserve()` can throw `SQLException` directly. **The orchestration layer must reconcile even errors lacking an `Attempt` return**; never assume all of them rolled back. An error occurring **before any statement** creates no side effects for that attempt, yet general handling must consider all preceding attempts.

## 7. Running the three scenarios and reading state back

Assume the fixture was reset to `available=10` and `lab_reservations` does not contain `R-1001`. `dataSource` points to the initialized test DB:

```java
ReservationLab lab = new ReservationLab(dataSource);
ReservationLab.Request request =
        new ReservationLab.Request("R-1001", 101L, 3);

ReservationLab.Attempt attempt = lab.reserve(
        request, CommitFaultProxy.Mode.COMMIT_THEN_THROW);

System.out.println(attempt.state);       // UNKNOWN
System.out.println(lab.verify(request)); // APPLIED
System.out.println(lab.available(101L)); // 7
```

**Scenario A – commit succeeded, error reported:**

- `INSERT request_id='R-1001'` executes.
- `UPDATE` subtracts `3` units from `10` leaving `7`.
- The wrapper performs a real `COMMIT`, then throws the simulated `SQLException`.
- The service returns `UNKNOWN` due to **no ACK**, yet `verify()` on a fresh connection sees `APPLIED`.
- **Do not re-send the stock deduction**: the DB state is confirmed.

**Scenario B – rollback succeeded, same error reported** (reset fixture first):

```java
ReservationLab.Attempt attempt = lab.reserve(
        request, CommitFaultProxy.Mode.ROLLBACK_THEN_THROW);

System.out.println(attempt.state);       // UNKNOWN
System.out.println(lab.verify(request)); // NOT_YET_CONFIRMED
System.out.println(lab.available(101L)); // 10
```

Here `verify()` sees no request row. The **wrapper author** knows it rolled back, yet **the service cannot assume that**. In a real network failure, `NOT_YET_CONFIRMED` could mean an in-flight transaction is still committing or a read lacked full consistency. Therefore, retry with the same `request_id` only for retryable error classes within the retry budget.

**Scenario C – no fault injected** (reset fixture first):

```java
ReservationLab.Attempt attempt = lab.reserve(
        request, CommitFaultProxy.Mode.NONE);

System.out.println(attempt.state);       // ACKNOWLEDGED
System.out.println(lab.verify(request)); // APPLIED
System.out.println(lab.available(101L)); // 7
```

Looking only at final DB state, A and C both succeeded. The difference lies in **the confirmation the service received**. That is why business data must support **post-error reconciliation**.

### Extra practice: inducing a lock-wait timeout on `UPDATE`

The three scenarios above simulate **lost confirmation at `commit()`**. To avoid confusing that with a **statement timeout**, run a separate experiment: connection A starts a transaction, updates `sku=101`, and **does not commit yet**; connection B tries updating the same row with `setQueryTimeout(2)`. On DBMSs using row locks for `UPDATE`, B blocks waiting on A. B may receive `SQLTimeoutException`, another DB lock-timeout `SQLException`/SQLState, or wait longer if the driver does not enforce query timeouts strictly.

Standalone Java probe:

```java
// LockTimeoutProbe.java — run against a dedicated test DB/schema.
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import javax.sql.DataSource;

public final class LockTimeoutProbe {
    public static String run(DataSource source) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try (Connection holder = source.getConnection()) {
            if (!holder.getAutoCommit()) {
                throw new SQLException("Requires autoCommit=true");
            }
            holder.setAutoCommit(false);
            try {
                // A holds an uncommitted update on sku=101.
                try (PreparedStatement a = holder.prepareStatement(
                        "UPDATE lab_inventory "
                        + "SET available = available - 1 WHERE sku = ?")) {
                    a.setLong(1, 101L);
                    if (a.executeUpdate() != 1) {
                        throw new SQLException("Missing fixture SKU");
                    }
                }

                // B has its own connection/transaction on another worker.
                Future<String> contender = executor.submit(() -> {
                    try (Connection b = source.getConnection()) {
                        if (!b.getAutoCommit()) {
                            throw new SQLException(
                                    "B requires initial autoCommit=true");
                        }
                        b.setAutoCommit(false);
                        try {
                            try (PreparedStatement ps = b.prepareStatement(
                                    "UPDATE lab_inventory "
                                    + "SET available = available - 1 "
                                    + "WHERE sku = ?")) {
                                ps.setLong(1, 101L);
                                ps.setQueryTimeout(2); // Seconds.
                                ps.executeUpdate();
                                return "EXECUTED";
                            }
                        } catch (SQLException e) {
                            return "SQL_ERROR:" + e.getSQLState();
                        } finally {
                            b.rollback(); // Discard any changes from B.
                        }
                    }
                });

                try {
                    return contender.get(5, TimeUnit.SECONDS);
                } catch (TimeoutException e) {
                    contender.cancel(true);
                    return "TEST_DEADLINE_EXCEEDED";
                }
            } finally {
                holder.rollback(); // Release A's lock; return stock to 10.
            }
        } finally {
            executor.shutdownNow();
        }
    }
}
```

**Interpreting results:** `SQL_ERROR:<state>` means JDBC/DBMS raised an error while B waited or updated; inspect exception class and SQLState to distinguish `SQLTimeoutException`, lock timeout, or other errors. `EXECUTED` can appear on engines/configs that do not lock as assumed or ignore the timeout. `TEST_DEADLINE_EXCEEDED` is only the **Java test thread's deadline**: `Future.cancel(true)` **does not guarantee cancelling the SQL inside the driver immediately**. Once A rolls back, B may unblock and finish; only reuse the fixture after the worker stops and connections have been safely reclaimed. Never run this test in parallel with tests sharing the same SKU.

The pool must allow **at least two concurrent connections**; otherwise B blocks in `getConnection()` before ever reaching the DB lock. On DBMSs/drivers lacking reliable query timeouts, also configure a **DB-side lock timeout** in the test environment to prevent hangs. Above all: **a statement timeout on B tells you nothing about A's transaction state**. And if B itself started `commit()` and lost confirmation, apply the same idempotency reconciliation workflow above.

## 8. Retrying the same key, payload conflicts, and expected outcomes

### Retrying after a real commit succeeded

Following Scenario A, **without resetting the fixture**, run again with the same `request_id`:

```java
ReservationLab.Attempt second = lab.reserve(
        request, CommitFaultProxy.Mode.NONE);

// PRIMARY KEY blocks inserting the same request_id a second time:
System.out.println(second.state);        // ROLLED_BACK_BEFORE_COMMIT
System.out.println(lab.verify(request)); // APPLIED
System.out.println(lab.available(101L)); // Still 7, not 4.
```

`ROLLED_BACK_BEFORE_COMMIT` describes the **second attempt's** transaction rolling back after the duplicate-key error. It **does not** mean the business operation never took place. Seeing `verify() == APPLIED`, the service can return the **already-existing success outcome** per its idempotency contract without running another `UPDATE`.

### Reusing the same key with a different payload

After `R-1001` with `quantity=3` committed, a client reuses `R-1001` for `quantity=4`:

```java
ReservationLab.Request different =
        new ReservationLab.Request("R-1001", 101L, 4);

System.out.println(lab.verify(different)); // PAYLOAD_CONFLICT
```

In production, **reject** this with a clear API contract error (e.g., HTTP 409 with a business error code). Never silently treat it as success, nor overwrite the quantity on the existing row. In multi-tenant systems, scope idempotency keys to tenant/user and endpoint—e.g., unique key `(tenant_id, request_id)`; the lab uses one namespace for simplicity.

### Result table for your lab report

| Scenario (after appropriate reset) | First call | `verify()` | Stock left | Write again with same key? |
| --- | --- | --- | ---: | --- |
| `NONE` | `ACKNOWLEDGED` | `APPLIED` | `7` | **No**. |
| `COMMIT_THEN_THROW` | `UNKNOWN` | `APPLIED` | `7` | **No**. |
| `ROLLBACK_THEN_THROW` | `UNKNOWN` | `NOT_YET_CONFIRMED` | `10` | May retry **same key** per policy. |
| Retry same key **after COMMIT_THEN_THROW** | `ROLLED_BACK_BEFORE_COMMIT` | `APPLIED` | `7` | **No**. |
| Same key with different `quantity` | Must not write further. | `PAYLOAD_CONFLICT` | `7` | **Reject**. |

## 9. Automated integration tests with JUnit 5

Transaction labs must run against a real transactional DBMS. With JUnit Jupiter, point `testDataSource` at the test DB, create the schema once, and call `resetFixture()` before each test. **Never run tests sharing `sku=101` in parallel.** The test below gives clear SQL fixture setup ready for your target DBMS.

```java
// CommitOutcomeIT.java — JUnit Jupiter example.
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CommitOutcomeIT {
    // Supplied by project test configuration/extension; NOT null at runtime.
    private DataSource testDataSource;

    @BeforeEach
    void resetFixture() throws SQLException {
        try (Connection c = testDataSource.getConnection()) {
            if (!c.getAutoCommit()) {
                throw new SQLException("Fixture requires autoCommit=true");
            }
            c.setAutoCommit(false);
            boolean ended = false;
            boolean commitStarted = false;
            try {
                try (PreparedStatement ps = c.prepareStatement(
                        "DELETE FROM lab_reservations")) {
                    ps.executeUpdate();
                }
                try (PreparedStatement ps = c.prepareStatement(
                        "UPDATE lab_inventory SET available = 10 "
                        + "WHERE sku = 101")) {
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "lab_inventory sku=101 not seeded");
                    }
                }
                commitStarted = true;
                c.commit();
                ended = true;
            } catch (SQLException failure) {
                if (!commitStarted) {
                    try {
                        c.rollback();
                        ended = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                // If commit was invoked and failed: fixture state is untrusted;
                // fail fast without treating rollback as proof of no commit.
                throw failure;
            } finally {
                if (ended) {
                    c.setAutoCommit(true);
                }
            }
        }
    }

    private static ReservationLab.Request request() {
        return new ReservationLab.Request("R-1001", 101L, 3);
    }

    @Test
    void commitSucceededButReplyLost() throws Exception {
        ReservationLab lab = new ReservationLab(testDataSource);
        ReservationLab.Attempt first = lab.reserve(
                request(), CommitFaultProxy.Mode.COMMIT_THEN_THROW);

        assertEquals(ReservationLab.AttemptState.UNKNOWN, first.state);
        assertNotNull(first.failure);
        assertEquals(ReservationLab.Verification.APPLIED,
                lab.verify(request()));
        assertEquals(7, lab.available(101L));
    }

    @Test
    void rollbackSucceededButReplyLost() throws Exception {
        ReservationLab lab = new ReservationLab(testDataSource);
        ReservationLab.Attempt first = lab.reserve(
                request(), CommitFaultProxy.Mode.ROLLBACK_THEN_THROW);

        assertEquals(ReservationLab.AttemptState.UNKNOWN, first.state);
        assertEquals(ReservationLab.Verification.NOT_YET_CONFIRMED,
                lab.verify(request()));
        assertEquals(10, lab.available(101L));

        // Known in lab to have rolled back: retry with same key.
        ReservationLab.Attempt second = lab.reserve(
                request(), CommitFaultProxy.Mode.NONE);
        assertEquals(ReservationLab.AttemptState.ACKNOWLEDGED,
                second.state);
        assertEquals(7, lab.available(101L));
    }

    @Test
    void sameKeyNeverDebitsTwice() throws Exception {
        ReservationLab lab = new ReservationLab(testDataSource);
        lab.reserve(request(), CommitFaultProxy.Mode.COMMIT_THEN_THROW);

        ReservationLab.Attempt retry = lab.reserve(
                request(), CommitFaultProxy.Mode.NONE);
        assertEquals(
                ReservationLab.AttemptState.ROLLED_BACK_BEFORE_COMMIT,
                retry.state);
        assertEquals(ReservationLab.Verification.APPLIED,
                lab.verify(request()));
        assertEquals(7, lab.available(101L));
    }

    @Test
    void sameKeyDifferentPayloadIsConflict() throws Exception {
        ReservationLab lab = new ReservationLab(testDataSource);
        lab.reserve(request(), CommitFaultProxy.Mode.NONE);

        ReservationLab.Request altered =
                new ReservationLab.Request("R-1001", 101L, 4);
        assertEquals(ReservationLab.Verification.PAYLOAD_CONFLICT,
                lab.verify(altered));
        assertEquals(7, lab.available(101L));
    }
}
```

**Prerequisites to run:**

- Place `CommitFaultProxy.java`, `ReservationLab.java`, and `CommitOutcomeIT.java` in an appropriate package; add JUnit 5 and JDBC driver dependencies. Each `public` class goes in its own `.java` file.
- Initialize `testDataSource` **before** `@BeforeEach` via your project's test fixture/extension; the `null` field shown here must be wired.
- Create tables and seed `sku=101` before the suite on an isolated test DB running sequentially; ensure fixture resets commit before tests open connections.
- When running on SQL Server, PostgreSQL, MySQL, or Oracle, verify DDL, transactions, and driver details per environment. Never treat in-memory test runs as proof of production DBMS network failure/commit ambiguity behavior.
- This is a **simulated-fault integration test**, not a real network-drop test. It verifies the service's **`UNKNOWN` handling logic** and data constraints, not whether real drivers return the same SQLState in every failure mode.

## 10. Turning the lab into a bounded retry strategy

In the lab, we know `ROLLBACK_THEN_THROW` rolled back because we wrote the wrapper. **In a real application, you must not use any such out-of-band knowledge.** The algorithm below intentionally **never** retries on `UNKNOWN` without reconciling first:

```text
requestId is created once when the business intent originates.
payload = {sku, quantity}, fixed across every attempt.

attempt = reserve(requestId, payload)
if commit acknowledged:
    return SUCCESS
else:
    verify(requestId, payload) using a fresh Connection to primary
    if APPLIED:
        return SUCCESS_ALREADY_APPLIED; do NOT write again
    if PAYLOAD_CONFLICT:
        reject; do not retry
    if NOT_YET_CONFIRMED or verify itself failed:
        if error is classified retryable and budget remains:
            wait jittered backoff OUTSIDE transaction/Connection
            retry with the EXACT same requestId and payload
        else:
            return/record UNKNOWN, schedule later reconciliation
```

**Mandatory conditions before automatic retries:**

1. Never retry every `SQLException`. Permanent data errors, insufficient stock, permission denials, or syntax errors must fail per business contract; deadlocks/serialization failures require rolling back and retrying the **entire transaction**.
2. Retry with the **same key and same payload**. Generating a new key starts a new business request, potentially deducting stock twice.
3. `PRIMARY KEY`/`UNIQUE` must be enforced in the **DBMS**, not only in Java. If the earlier transaction is still running, a concurrent `INSERT` with the same key may block, time out, or hit a duplicate once the first commits; that **does not** break idempotency.
4. `verify()` must query a **consistent source**, typically the primary DB via a fresh read. A lagging read replica or stale transaction snapshot may report “missing” even after commit.
5. Cap **attempts**, **total deadline**, **concurrent requests**, and backoff; never sleep while holding a `Connection`. Monitor timeouts, verify counts, `UNKNOWN` rates, and requests requiring eventual reconciliation.
6. Expire/purge idempotency keys only after the **defined retry window**; otherwise an old request could reapply once its key disappears.
7. If a request sends emails or calls payment APIs, DB transactions do not wrap those side effects; consider a **transactional outbox** and downstream deduplication/idempotency.

In production, distinguish `SUCCESS`, `BUSINESS_REJECTED`, `DUPLICATE_SAME_REQUEST`, `CONFLICTING_PAYLOAD`, and `UNKNOWN_OUTCOME`. Never collapse all `INSERT` errors (including connection timeouts) into “request already exists,” nor all `UPDATE` errors into “insufficient stock.”

## 11. Raising the difficulty: concurrency tests and other fault points

Once the three basic modes pass, expand the lab:

| Extension | How to inject fault deterministically | Invariant to hold |
| --- | --- | --- |
| **Two requests, same key** | Use two independent `Connection`s and `CountDownLatch` to attempt `INSERT request_id` together. | At most one transaction commits stock deduction for that key. |
| **Lost reply after commit** | `COMMIT_THEN_THROW` mode. | Reconciles to `APPLIED`; stock deducted once. |
| **SQL error before commit** | Inject `SQLException` after `INSERT` before `UPDATE`, or trigger conditional insufficient stock. | Confirmed rollback; no leftover request marker. |
| **Rollback failure** | Stub/proxy causing both statement and `rollback()` to throw. | Must return `UNKNOWN`; never claim data rolled back. |
| **Real network timeout** | Test network proxy or DBMS fault-injection tooling. | App never blindly retries; pool evicts untrusted connections. |
| **Failover around commit** | In a test cluster, trigger DB primary failover via infra tools. | Reconcile against new primary; understand durability/replication bounds. |
| **Verification via lagging replica** | Deliberately read from a delayed replica/source. | Never conclude `NOT_YET_CONFIRMED` proves rollback. |
| **Multi-attempt across process restart** | Persist `request_id`/orchestration state and restart process mid-retry. | Retry keeps using the exact same key rather than volatile memory. |

### Two-connection collision scenario

```mermaid
sequenceDiagram
    participant A as Connection A
    participant B as Connection B
    participant DB as DBMS
    A->>DB: INSERT request_id = R
    B->>DB: INSERT request_id = R
    Note over DB: UNIQUE/PRIMARY KEY arbitrates conflict
    A->>DB: UPDATE inventory, COMMIT
    DB-->>A: COMMIT OK or lost ACK
    DB-->>B: Duplicate key or waits for A
    B->>DB: ROLLBACK if rejected
    Note over A,B: Reconcile R from fresh Connection
```

This is **one illustrative schedule**. On a real DBMS, B may block waiting on A until A commits, and either A or B can win depending on timing; never write tests assuming a specific thread always wins. Use `CountDownLatch` to ensure both start at the desired point, but never deadlock two transactions forever; apply timeouts and cleanup in `finally`.

## 12. Operational observability and incident handling

Each attempt should emit enough structured context for reconciliation without leaking sensitive data:

```text
operation=inventory.reserve
attempt=1
outcome=UNKNOWN
phase=commit
sql_state=08S01          # Lab simulation only, not universal
reconcile=APPLIED
elapsed_ms=...
trace_id=...             # Access-controlled logs/traces only
```

In production, `request_id` helps investigations, yet never attach per-request IDs as **histogram metric labels** due to unbounded cardinality. Keep metric labels low-cardinality (`operation`, `outcome`, `phase`) and put IDs in access-controlled logs/traces. Never log connection secrets, tokens, payment payloads, or SQL with interpolated sensitive data.

**Monitor at minimum:** attempts, pre-commit errors, ambiguous commit errors, verify calls, `APPLIED`-after-error rate, `PAYLOAD_CONFLICT` counts, unresolved `NOT_YET_CONFIRMED` rate, reconciliation latency, and retry counts. If many requests fail at commit simultaneously, investigate DBMS/network/pool/driver health rather than cranking up retries and amplifying load.

## 13. Common design mistakes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Catching `commit()` error and assuming rollback | DB may have committed with a lost reply | Return `UNKNOWN` and reconcile key |
| Calling `rollback()` after commit error as proof nothing wrote | Cannot undo an already-completed commit | Track commit call boundary; verify on fresh connection |
| Retrying with a new `request_id` | Bypasses unique key and double-writes | Preserve original business intent ID |
| Writing request marker and inventory update in separate transactions | Marker can exist without stock debit, or vice versa | Put both inside the same transaction |
| Checking key with `SELECT` before `INSERT` | Two transactions can both see key absent | Enforce unique constraint in DBMS |
| Skipping `sku`/`quantity` comparison in `verify` | An existing key might be reused for different arguments | Reject with `PAYLOAD_CONFLICT` |
| Immediately generating a new request on `NOT_YET_CONFIRMED` | Old transaction may still be in flight | Reuse key, bounded retry, or continue reconciling |
| Querying a lagging read replica and assuming no write | Replica may simply lack the commit yet | Query primary / consistent source |
| Treating mock-wrapper lab as proof of real network resilience | Wrappers don't reproduce TCP timeouts, process kills, or failovers | Add real infra fault tests on target DBMS/driver |
| Returning a suspect connection to the pool unchecked | Session may hold open transaction or broken state | Configure and test pool eviction/reset |
| Retrying every `SQLException`, including business failures | Wastes resources and amplifies load | Classify transient vs. permanent; retry only when idempotent |
| Holding `Connection` while sleeping for backoff | Starves pool and prolongs locks | Close/evict connection cleanly; sleep outside |

## 14. Practice scenarios and critical-thinking questions

**Scenario A:** Stock for SKU `101` starts at `10`. Request `R-2001` reserves `3` units. `commit()` throws `SQLException`. A reconciliation query on primary finds `R-2001` with `sku=101`, `quantity=3`, and stock `7`.

1. Should you rerun `UPDATE available = available - 3`? Why or why not?
2. What outcome should the service return once the marker and payload match?
3. If an accidental retry ran `INSERT R-2001` and hit a duplicate key, does that prove the first attempt failed?

**Scenario B:** Same starting state; request `R-2002` fails at commit; a fresh read does not see `R-2002` yet, and stock is still `10`.

4. Why can't you conclude with 100% certainty that the first transaction never committed under **all** real network failures?
5. If retrying, reuse `R-2002` or mint a new key? What bounds are required?
6. If the old transaction was still running during the retry, what error does the unique constraint prevent?

**Scenario C:** After `R-2003` (`quantity=3`) succeeds, the client resends `R-2003` with `quantity=5`.

7. Return the old success or report a conflict? Which fields beyond `request_id` must be checked?
8. If the DB committed yet a confirmation email was sent twice on retry, did the lab schema solve that problem?
9. Extend tests to simulate rollback failure and two concurrent `Connection`s. Which **data invariants** should you assert rather than asserting a specific thread wins?

**Guided answers:**

1. **No.** The marker committed alongside the UPDATE; resending deducts twice unless blocked.
2. **`APPLIED` / existing success** per idempotency contract; zero new writes.
3. No. Duplicate occurs on the **retry**, precisely because the first may have committed.
4. The transaction may still be running, the read source may lack consistency, or replication/replies may lag. “Not observed” ≠ “guaranteed rolled back.”
5. Reuse the **exact `R-2002`** and payload; enforce retry limits, jittered backoff, concurrency caps, and continued reconciliation.
6. The unique constraint prevents both transactions from committing **two rows for one key**, even if both started before the key existed.
7. Return **`PAYLOAD_CONFLICT`**; check SKU, quantity, tenant/principal, and operation type if present.
8. No. DB transactions do not wrap email. Use transactional outbox and sender/receiver deduplication.
9. Never leave a request marker without its stock change, never deduct stock more than once per key, never allow negative balances, clean up transactions/connections, and allow either worker to win.

## 15. Lab submission checklist

| Item | Evidence to demonstrate |
| --- | --- |
| Schema / fixture | `PRIMARY KEY request_id`, initial stock `10`, isolated test data. |
| Transaction | `INSERT request_id` and `UPDATE inventory` share one transaction. |
| Fault injection | Both `COMMIT_THEN_THROW` and `ROLLBACK_THEN_THROW` surface `UNKNOWN` to the service. |
| Reconciliation | Real commit → `APPLIED`; real rollback → `NOT_YET_CONFIRMED`. |
| Idempotent retry | After real commit, retrying the **same key** does not drop stock from `7` to `4`. |
| Payload mismatch | Same key with different quantity → `PAYLOAD_CONFLICT`. |
| Cleanup | `Connection`, `PreparedStatement`, and `ResultSet` closed; finished transactions or broken connections handled safely. |
| Deterministic tests | JUnit runs on a transactional DBMS, resetting fixture per test without sharing rows across parallel tests. |
| Explicit limitations | Documented that simulation does not replace real network timeout, driver, or DB failover tests. |

**Remember:** In **JDBC**, a `SQLException` at `Connection.commit()` can mask either a **committed success** or a **rolled-back failure**. Handling it properly requires an atomic write unit, an immutable `request_id` with `PRIMARY KEY`, **reconciliation over a fresh connection to a consistent source**, payload comparison, and bounded retries using the **exact same key**. This lab uses a proxy to deterministically reproduce both opposite outcomes; production systems must also test real timeouts, broken connections, pool eviction, crash/failover recovery, and idempotency for external side effects.
