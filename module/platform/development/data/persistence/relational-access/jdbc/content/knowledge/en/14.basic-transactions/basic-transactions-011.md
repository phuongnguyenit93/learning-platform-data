# Distinguishing Committed, Failed, and Indeterminate Outcomes

## Learning objectives

In the **Basic Transactions** chapter of JDBC, calling `Connection.commit()` asks the database to conclude a transaction and confirm its changes. However, **a `commit()` call throwing an exception does not mean the transaction definitely failed**. The application may lose connectivity at the exact moment the database has recorded the transaction but has not yet sent the acknowledgment back.

After this lesson, you will be able to:

- Distinguish the three states—**confirmed committed**, **confirmed not committed**, and **indeterminate outcome**—from a Java application's perspective.
- Explain why a `SQLException`, timeout, or `rollback()` does not by itself prove the transaction failed.
- Design safe recording, reconciliation, and retry approaches using `DataSource`, `Connection`, `PreparedStatement`, unique business keys, and `ResultSet` queries.
- Handle connection drops, failovers, and failures at `COMMIT` time without accidentally executing a business operation twice.

## 1. Context: what does `commit()` confirm?

With manually controlled JDBC transactions, the application obtains a `Connection`, calls `setAutoCommit(false)`, executes one or more SQL statements, and finishes with `commit()` or `rollback()`.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    // INSERT, UPDATE, or DELETE statements sharing the same connection.
    // Example: record transfer request and update two accounts.

    connection.commit();
}
```

When `commit()` **returns normally**, the application has received a success confirmation from the driver/database according to the transactional guarantees of the system in use. Changes belonging to the transaction are accepted as one unit. Guarantees regarding durability, replica synchronization, and recoverability still depend on the DBMS configuration.

When `commit()` **throws `SQLException`**, the application only knows that the commit invocation **did not complete normally on the application side**. To determine whether the transaction was actually persisted, examine the error type, driver/database documentation, and reconciliation evidence.

> Lesson scope: transaction-supporting tables, DML statements running on the same `Connection` with `autoCommit=false`. Some DBMSs auto-commit when running DDL or on non-transactional tables; do not mechanically apply the conclusions below to those cases.

## 2. Three outcomes that must be distinguished

| Outcome | Required evidence | Business meaning | Handling approach |
| --- | --- | --- | --- |
| **Commit succeeded (confirmed)** | `commit()` returns normally; or reconciliation finds durable evidence of that exact transaction on an authoritative data source | Transaction was accepted; do not re-execute the business operation | Return success; complete recording |
| **Commit failed (confirmed not committed)** | Database/driver confirms the transaction was aborted or rolled back per specific rules; or reconciliation satisfies conditions confirming the transaction was not applied | Changes in that transaction were not committed | Fix the error or retry with a safe retry policy |
| **Indeterminate outcome (unknown / in doubt)** | No final acknowledgment received, e.g., timeout, dropped connection, or failover while sending/awaiting `COMMIT` response | Transaction **may or may not have committed** | Persist request ID, reconcile state; do not claim success or failure yet |

**Note on terminology:** in practice, the phrase "commit failed" sometimes simply means "the `commit()` call threw an error". That phrasing is easily misleading. In this lesson, **confirmed failure** means there is basis to know **the transaction was not committed**. If you only observe an exception on the `commit()` call, treat it conservatively as **indeterminate** by default, unless driver/database documentation provides an explicit guarantee otherwise.

### 2.1. Commit succeeded: application receives confirmation

1. Java sends the `COMMIT` request.
2. The database accepts the transaction.
3. The driver receives the acknowledgment and `Connection.commit()` returns normally.

The application can report success. If an error occurs **afterward** while closing the connection, writing logs, or sending an HTTP response, do not retroactively interpret that as the transaction not having committed.

### 2.2. Commit failed: evidence that the transaction was not applied

For example, a DBMS rejects commit due to a deferred constraint checked at transaction end while confirming the transaction was rolled back; or the system's reconciliation mechanism safely determines the transaction ended with no commit trace present. For each situation, check the **specific semantics** of the DBMS and driver.

If an error occurs **before calling** `commit()`, the application usually executes `rollback()`. When `rollback()` is confirmed by the database, you can conclude the in-progress transaction was canceled; do not equate that case with an exception thrown **during** `commit()`.

### 2.3. Indeterminate outcome: it may have succeeded

Suppose the application transfers 500,000 VND between two accounts in one transaction:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant DB as Database
    App->>DB: UPDATE two accounts
    App->>DB: COMMIT
    DB->>DB: Persist transaction
    DB--xApp: Response lost due to connection drop
    Note over App: commit() throws SQLException
    Note over App,DB: DB committed, but App does not know yet
```

The application cannot deduce the outcome from the connection error alone. If it reruns the money transfer with a new request, the recipient could be credited **twice**.

Another path producing the same symptom is: the `COMMIT` message never reached the database, the connection closed, and the transaction was aborted. Since both paths can produce timeouts or connection exceptions, keep the state **indeterminate** until evidence is obtained.

## 3. Signals that easily mislead an application

| Observation | What can be concluded? | What cannot be concluded? |
| --- | --- | --- |
| `commit()` returns normally | Commit is confirmed | That HTTP response, email, or external API also succeeded |
| `commit()` throws `SQLException` | The commit call failed on the Java side | That the transaction definitely rolled back |
| `SQLTimeoutException` during commit | Wait timeout was exceeded | That the database definitely did not commit |
| `SQLState` class `08` (connection error) | Problem on the connection channel | Final commit state |
| `SQLState` class `40` / `SQLTransactionRollbackException` | Rollback indication per JDBC/SQL classification; check driver semantics and error timing | That every database/driver behaves identically in all scenarios |
| `rollback()` called after `commit()` threw an error | Application attempted to cancel any remaining transaction work | That an already completed commit can be "undone" retroactively |
| `executeUpdate()` returns `1` | One SQL statement affected one row inside the transaction | That the entire transaction committed |
| Connection `isValid()` or a new connection works | A usable connection exists at check time | The commit outcome of the previous connection |

Types like `SQLTransientException` or `SQLRecoverableException` can suggest a recovery strategy, **not** proof that the business operation did not occur. When stronger inferences from `SQLState` or vendor error codes are needed, rely on documentation and testing for the **exact** DBMS/driver in production.

## 4. JDBC example: preserving the distinction between errors and outcomes

The snippet below focuses on **the moment `commit` is called**. Assume the application has already used `PreparedStatement` to execute the required SQL on `connection` with `autoCommit=false`, and each request has its own `requestId`.

```java
enum CommitOutcome {
    COMMITTED,
    UNKNOWN
}

static CommitOutcome attemptCommit(Connection connection,
                                   String requestId) {
    try {
        connection.commit();
        return CommitOutcome.COMMITTED;
    } catch (SQLException error) {
        // Save requestId, SQLState, error code, and cause for reconciliation.
        System.err.printf(
            "Commit outcome unclear: requestId=%s, SQLState=%s, code=%d%n",
            requestId, error.getSQLState(), error.getErrorCode()
        );

        // General case: cannot infer NOT_COMMITTED from an error alone.
        return CommitOutcome.UNKNOWN;
    }
}
```

This is an **observed-outcome classification example**, not a complete production transaction class. Production applications must persist error details in logging/monitoring systems, manage `Connection` lifecycles, close `PreparedStatement`/`ResultSet`, and pass the `UNKNOWN` state to a reconciliation flow. If you want to throw an exception up to the service layer, you can use a dedicated exception type like `CommitOutcomeUnknownException` and keep the original `SQLException` as its cause.

Before commit, handle pre-commit SQL errors separately:

```java
connection.setAutoCommit(false);

try {
    // 1. INSERT unique requestId trace.
    // 2. UPDATE business data via PreparedStatement.
    // If operation is invalid, roll back before sending COMMIT.
    connection.rollback(); // Example of an explicitly confirmed cancel branch.
} catch (SQLException error) {
    // If rollback also fails, both errors must be preserved.
    // Do not record NOT_COMMITTED without sufficient evidence.
    throw error;
}
```

The `rollback()` example above illustrates a **transaction cancellation branch**, not code running alongside the commit path. In real code, invoke this branch only when a business/SQL error occurs **before commit**. A `catch` block wrapping the entire process needs to know **whether `commit()` has already started** so it does not mislabel a commit exception as "rolled back".

One more note: `Connection.close()` can throw an error **after commit has already been confirmed**. The resource-management layer must record connection-closing errors separately to avoid masking the already achieved commit result. When `autoCommit=true`, each statement may have auto-committed; calling `commit()` in that mode does not represent the intended manual transaction.

## 5. Designing reconciliation with a unique request ID

A practical way to handle `UNKNOWN` is to store a **business trace** with a unique key in the same transaction as the data changes. For example, given table `transfer_requests`:

```sql
CREATE TABLE transfer_requests (
    request_id VARCHAR(64) PRIMARY KEY,
    from_account_id BIGINT NOT NULL,
    to_account_id BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

In the **same transaction** on the **same connection**, the application performs:

1. `INSERT` a record with an unused `request_id`, along with the transfer details and `status = 'COMPLETED'`.
2. `UPDATE` the source account with a sufficient-balance condition; check affected row count via `executeUpdate()`.
3. `UPDATE` the destination account; check affected row count.
4. Call `commit()`.

If commit occurs, both the request trace and balance changes are accepted together by transaction atomicity. If the transaction rolls back, they disappear together. Use exact numeric types like `BigDecimal` for money, validate business conditions, and handle transaction concurrency at an appropriate isolation level.

When the outcome is unclear, the application opens a **new connection** to the authoritative data source (prefer the primary if replica reads lag) and reconciles via parameterized SQL:

```java
String sql = """
    SELECT from_account_id, to_account_id, amount, status
    FROM transfer_requests
    WHERE request_id = ?
    """;

try (Connection check = dataSource.getConnection();
     PreparedStatement ps = check.prepareStatement(sql)) {

    ps.setString(1, requestId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            // Reconcile from/to/amount against the original request.
            // Accept outcome only if data matches and status is appropriate.
        } else {
            // Record not seen yet: an in-flight transaction may still exist.
            // Do not immediately conclude failure from a single read alone.
        }
    }
}
```

The Java snippet above uses a **text block**, requiring Java 15 or later. For older Java versions, replace with regular concatenated SQL strings.

**Why not just check balances?** Two different transactions could change the same balance; aggregate state does not prove which specific request committed. `request_id` together with business payload data is a much more reliable trace.

**Why is "record not found" not enough?** The earlier transaction might still be running, the query might have executed before the commit became visible, or it might be reading a lagging replica. Only confirm **not committed** if the system has definite verification of transaction termination and data visibility scope. Otherwise, keep `UNKNOWN` and continue controlled reconciliation.

### How to retry without creating duplicate transactions?

- **Keep the same `request_id`** when retrying the same request; do not generate a new ID on every HTTP timeout.
- Define a **`UNIQUE` or `PRIMARY KEY`** constraint in the database; inspect duplicate-key outcomes and compare against the original payload, rather than treating every duplicate-key error as "already succeeded".
- If the previous transaction is still running, the retry may have to wait on lock contention. Bound attempts, use backoff, and implement long-running handling.
- Return success only when you have commit confirmation or an existing committed trace with the **matching** business details. In unclear cases, report a processing/reconciling status to the caller.
- Actions **outside** the database, such as sending emails, calling payment APIs, or emitting events, do not automatically belong to the same JDBC transaction. Consider *transactional outbox* or idempotency mechanisms on the receiving system.

## 6. Decision flow when commit encounters an error

```mermaid
flowchart TD
    A["Start transaction (autoCommit=false)"] --> B["Execute parameterized SQL"]
    B --> C{"Error before calling commit?"}
    C -->|Yes| D["Request rollback; check confirmation"]
    D --> E{"Rollback confirmed?"}
    E -->|Yes| F["Confirmed not committed"]
    E -->|No| G["Insufficient evidence; investigate"]
    C -->|No| H["Call commit()"]
    H --> I{"commit() returned normally?"}
    I -->|Yes| J["Commit succeeded"]
    I -->|No| K{"DB/driver confirmed rollback per verified semantics?"}
    K -->|Yes| F
    K -->|No| L["UNKNOWN: persist requestId and error"]
    L --> M["Reconcile on authoritative data"]
    M --> N{"Final state confirmed?"}
    N -->|Committed| J
    N -->|Not committed, with proof| F
    N -->|Insufficient proof| O["Keep UNKNOWN; idempotent retry or await processing"]
```

A suitable outcome model at the service layer can be `COMMITTED`, `NOT_COMMITTED`, and `UNKNOWN`, keeping the reason/exception and `request_id` separately. **Do not force every `SQLException` into `NOT_COMMITTED`**, because doing so risks duplicate business execution.

## 7. Three realistic scenarios

**Scenario A — confirmed committed:** Java updates the order and inventory in one transaction. `commit()` returns normally. Then the HTTP server loses the connection before returning the response. The transaction still committed; when the client resends the request, it must use the same idempotency key to look up the outcome rather than creating a new order.

**Scenario B — confirmed not committed:** The database reports an error causing the transaction to roll back per semantics confirmed by the driver and DBMS, or a pre-commit `rollback()` was confirmed. None of the transaction's changes were accepted. Data can be corrected and re-executed in a **new transaction** when business conditions allow.

**Scenario C — indeterminate outcome:** Java calls `commit()` and immediately receives a connection-lost error. The database may have committed, or it may not have. The application records `UNKNOWN` with the `request_id`, reconciles against the request-trace table, and decides on retry only after verifying duplicate-prevention safeguards.

## 8. Common mistakes and takeaways

- **Wrong:** "`commit()` threw an exception so just transfer the money again." **Right:** an exception during commit can be `UNKNOWN`; reconciliation or idempotent retry is required.
- **Wrong:** "`rollback()` after a commit error definitely discarded all changes." **Right:** rollback cannot undo a transaction that already committed earlier; the outcome of `rollback()` itself must also be evaluated.
- **Wrong:** "`executeUpdate() == 1` means it is permanently saved." **Right:** updated row count only reflects the SQL statement inside the transaction, not commit confirmation.
- **Wrong:** "Record not seen on a replica means commit failed." **Right:** replica lag and unfinished transactions can temporarily hide results.
- **Wrong:** "The error is transient so it can always be retried." **Right:** separate **technical retryability** from **business safety under repeated execution**.

In JDBC, **success** and **confirmed failure** are conclusions backed by evidence; **indeterminate** is a real state that must be modeled. For critical operations, attach a unique request key, store a trace in the same transaction, preserve the original error, and establish a reconciliation workflow when `commit()` confirmation is lost.
