# Inspecting the Impact of Logic and Transactions Inside Procedures

## Learning Objectives

With **JDBC**, Java applications can call stored procedures via `CallableStatement` instead of directly sending multiple `PreparedStatement` queries. This encapsulation is useful when logic sits close to data, needs to run multiple SQL operations, or exposes a shared interface across multiple applications. However, from Java's perspective, a `CALL` looks like **a single operation**, whereas inside the procedure there may be conditional branches, multiple DML statements, exception handlers, DDL commands, and even transaction-control statements.

This topic in the **Stored Procedures** chapter focuses on **inspecting the impact of logic and transactions inside a procedure**: identifying which data may change, who owns `commit/rollback` boundaries, what is guaranteed when a procedure returns or throws an error, and how to verify behavior using an independent JDBC connection. This knowledge helps you combine drivers, `DataSource`, `CallableStatement`, `ResultSet`, and transactions using standard Java APIs without confusing a call's return with business outcomes.

After this lesson, you will be able to:

- List a procedure's **side effects**, including changes made via triggers or nested procedures.
- Identify the contract for **who controls the transaction**: Java or database-side logic.
- Distinguish SQL exceptions, `OUT` status codes, return values, and actually committed data.
- Verify behavior using rollback tests, mid-execution failures, repeated calls, and reconciliation on a fresh connection.
- Recognize DBMS-specific limits regarding `COMMIT`, `ROLLBACK`, `SAVEPOINT`, DDL, and autonomous transactions.
- Design `CallableStatement` calls with clear resource management and error handling.

## 1. A Single CALL Can Hide Many Operations

Suppose an application reserves a product using the procedure `reserve_stock`. The Java layer sends:

```java
try (CallableStatement call =
         connection.prepareCall("{call reserve_stock(?, ?, ?, ?)}")) {
    call.setString(1, requestId);
    call.setLong(2, productId);
    call.setInt(3, quantity);
    call.registerOutParameter(4, java.sql.Types.BIGINT);
    call.execute();
    long reservationId = call.getLong(4);
}
```

Inside the procedure, the DBMS **may** perform:

1. Validate that quantity is positive.
2. Check whether the request ID has already been processed.
3. Deduct stock via `UPDATE ... WHERE available >= quantity`.
4. Insert a reservation record.
5. Write an audit log or fire a trigger.
6. Return the reservation ID through an `OUT` parameter.

Diagram:

```mermaid
sequenceDiagram
    participant Java as Java/JDBC
    participant Proc as reserve_stock
    participant DB as Data Tables
    Java->>Proc: CallableStatement.execute()
    Proc->>DB: Validate and UPDATE inventory
    Proc->>DB: INSERT reservation
    DB-->>Proc: SQL/trigger results
    Proc-->>Java: OUT reservation_id / error
    Note over Java,DB: Commit boundary depends on procedure contract and DBMS
```

A successfully executed `CALL` **does not by itself prove** that the entire business operation has been committed. Conversely, a procedure might **commit itself** before returning, making a subsequent Java `rollback()` unable to undo those committed changes.

You must separate three questions: **which SQL statements** the procedure ran, **which data** those SQL statements modified, and whether those changes **have been committed or can still be rolled back**.

## 2. Inspecting the Procedure Contract Before Integration

A procedure contract document should clearly state:

| Component | Question to Answer |
| --- | --- |
| `IN` parameters | What inputs are valid; are `NULL` values allowed; are there special numeric/string types? |
| `OUT`/`INOUT` parameters | What result codes, IDs, statuses, or details are returned? |
| Tables read/written | Which tables experience `INSERT`, `UPDATE`, or `DELETE` directly or indirectly? |
| Business branches | How are missing data, duplicate keys, insufficient stock, or mid-step errors handled? |
| Transactions | Does the procedure issue `COMMIT`, `ROLLBACK`, `SAVEPOINT`, or transaction control? |
| DDL and special operations | Are there `CREATE`, `ALTER`, `TRUNCATE`, temporary tables, or lock/session commands? |
| Triggers/sub-procedures | Are there auxiliary tables, audits, counters, outboxes, or indirect effects? |
| Errors | Are errors raised to JDBC or caught and returned as an `OUT` code? |
| SQL results | One result set, multiple result sets, update counts, or only `OUT`? |
| Repeated calls | Is there an idempotency/unique request ID key and concurrency handling? |
| Execution privileges | Does it run with caller or definer rights; can it access broader scope than intended? |

To verify the contract, read the procedure definition and the objects it invokes **using an appropriate database management tool** during development, then write integration tests for critical behaviors. Never infer from a name like `createOrder` that a procedure inserts into only one table, or from `getCustomer` that it has no side effects.

### Hidden logic behind triggers

An `INSERT INTO reservations` statement can fire a trigger that updates a summary table, writes an audit record, or sends notifications via a database-specific feature. When a procedure calls sub-procedures, the impact scope widens further.

Hence, the list of objects to inspect includes **both direct and indirect effects**. If a trigger writes to a transactional table in the same transaction, that data can usually roll back with the transaction. If sequences, non-transactional objects, or external communication are used, some effects **may not roll back**.

## 3. Who Owns the Transaction Boundary?

This is the most important decision before calling a stored procedure from JDBC.

| Model | How It Works | Conditions for Safe Use |
| --- | --- | --- |
| **Java orchestrates transaction** | Java calls `setAutoCommit(false)`, calls the procedure and other SQL, then `commit()` or `rollback()` | Procedure joins the active transaction and does not terminate it itself |
| **Procedure orchestrates transaction** | Database-side logic runs steps and controls commit/rollback, if allowed by DBMS | Do not assume Java still owns full rollback; define result states and reconciliation |
| **Transaction manager/framework** | Transaction manager layer owns the connection and boundaries | Procedure obeys the transaction manager contract; avoid undesigned internal commits |
| **Autonomous/separate transaction** | Part of the logic writes data in an independent transaction, if supported by DBMS | Accept that side effects may persist even if the outer transaction rolls back |

**Sharing a single `Connection` does not guarantee a single transaction** if the procedure inside can alter transaction boundaries or invoke operations with implicit commits.

### 3.1. Java-orchestrated model

A simple contract for `reserve_stock` could be:

> The procedure validates inputs, updates inventory, and creates a reservation within the connection's active transaction, returning results via `OUT` or raising an error. The procedure does not call `COMMIT`, `ROLLBACK`, implicit-commit DDL, or external operations requiring atomicity.

When this contract holds, a Java service can combine the procedure call with other DML on a single `Connection`, terminating at one place. If an error occurs before `commit()`, the transaction-owning layer requests `rollback()`.

### 3.2. Procedure self-terminating transaction model

A procedure may call `COMMIT` internally in some DBMSs/contexts. When it does, if Java ran DML prior to calling the procedure, **that prior DML may also be committed as part of the active transaction**, not just the procedure's own changes.

A risky scenario:

```text
Java: setAutoCommit(false)
Java: UPDATE table A
CALL: UPDATE table B
CALL: COMMIT                     <-- may confirm both A and B
Java: UPDATE table C (fails)
Java: rollback()                 <-- cannot undo already-committed A and B
```

This is a **conditional scenario**, applicable only when the DBMS permits a procedure to commit in that calling context. On other DBMSs, an internal `COMMIT` may be rejected. Always verify **actual semantics** rather than assuming all databases behave alike.

### 3.3. Differences across DBMSs

- **MySQL:** stored procedures can use transaction-control statements in supported contexts; an internal `COMMIT` can end the transaction in use by Java's connection. Stored functions and triggers have different restrictions than procedures.
- **PostgreSQL:** `CALL` supports procedures with transaction control under specific conditions, such as a suitable top-level call. When inside an explicit transaction block started by the caller, a procedure cannot freely `COMMIT`/`ROLLBACK` as at top level.
- **Oracle Database:** the call's transaction and the outer transaction are closely linked; procedures can alter the transaction via valid control statements. **Autonomous transactions** also allow a block of logic to commit independently of the calling transaction.
- **SQL Server:** `BEGIN TRANSACTION` inside a procedure does not mean a fully independent nested transaction; you must understand `@@TRANCOUNT`, transaction state, and `COMMIT`/`ROLLBACK` semantics in that environment.

These differences are directional guidelines. **Final correctness must be verified with your actual DBMS, version, driver, call syntax, and transaction management**, especially when frameworks or connection pools are involved.

## 4. Error Models: Thrown Outward or "Swallowed" Internally?

Within procedure logic, errors can be represented in several ways:

| Behavior Inside Procedure | What JDBC Sees | Risk |
| --- | --- | --- |
| SQL error raised outward | `CallableStatement.execute()` throws `SQLException` | Java layer must know whether the transaction is still usable |
| Error caught and `OUT status='FAILED'` returned | Call may return normally | If Java only checks exceptions, it will mistakenly commit failed business work |
| Error caught and remaining steps continue | Call may partially succeed | Inconsistent data if compensating rules are missing |
| Error caught and internal `ROLLBACK` executed | Consequences depend on DBMS and scope | May roll back caller's DML or violate transaction context |
| Error caught and completed part `COMMIT`ted | Call may finish normally | Java cannot undo the already-committed part |
| Connection error while sending or waiting for result | `SQLException`, timeout, or driver error | May be uncertain how far the procedure ran or committed |

**Never equate `execute()` returning normally with "reservation succeeded."** If the contract uses status codes, Java must inspect that code and reconcile with business data.

For instance, a procedure returns `statusCode = 0` on success and `statusCode = 1` when rejected due to insufficient stock. If Java ignores `statusCode` and calls `commit()`, the API layer could report wrong results. If the procedure already committed itself or only modified part of the data, `rollback()` afterward cannot restore everything automatically.

### When a transaction is marked aborted

Some DBMSs place a transaction into an aborted state after a SQL error where nothing further can proceed until rollback; in other systems, certain errors only abort the statement or allow continuing. Java should never assume "since the procedure caught the error, the transaction is still healthy."

Inspect error codes, transaction state, and DBMS behavior. For errors risking an invalid transaction, the safe course is typically to end the transaction per contract rather than blindly running subsequent DML.

## 5. Calling a Procedure from JDBC Using CallableStatement

### 5.1. Reservation contract example

Suppose there are two business tables:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL
);

CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    request_id VARCHAR(64) NOT NULL UNIQUE,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
```

This is an **illustrative schema** with no universal ID-generation mechanism for `reservation_id` across all DBMSs. Identity/sequence definitions and ID-generation procedures depend on the DBMS. Table creation statements belong to setup/migration steps, **not inside business transactions** before DDL semantics are verified.

Assume a procedure defined by the database team:

```text
reserve_stock(
    IN  request_id      VARCHAR(64),
    IN  product_id      BIGINT,
    IN  quantity        INTEGER,
    OUT reservation_id  BIGINT
)

Contract:
- quantity must be positive; product_id must exist with sufficient stock.
- Updates inventory and creates reservation in the SAME active transaction.
- request_id is a unique business key preventing duplicate requests.
- On success, returns non-NULL reservation_id.
- On failure, raises SQL error to caller; does not hide errors.
- NO COMMIT/ROLLBACK, NO DDL, NO side effects outside the DB.
```

The Java code below **relies on that assumed contract**. `{call ...}` is JDBC escape syntax; support for `OUT` parameters, specific procedures, and results can vary across drivers/DBMSs.

### 5.2. Java transaction-orchestration example

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long reserve(String requestId, long productId, int quantity)
            throws SQLException {
        if (requestId == null || requestId.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "requestId must be non-blank and quantity must be positive"
            );
        }

        try (Connection connection = dataSource.getConnection()) {
            // Set boundary before the first business SQL statement.
            connection.setAutoCommit(false);
            long reservationId;

            try (CallableStatement call = connection.prepareCall(
                    "{call reserve_stock(?, ?, ?, ?)}")) {
                call.setString(1, requestId);
                call.setLong(2, productId);
                call.setInt(3, quantity);
                call.registerOutParameter(4, Types.BIGINT);

                // Per contract: procedure emits no additional ResultSets.
                call.execute();

                reservationId = call.getLong(4);
                if (call.wasNull()) {
                    throw new SQLException(
                        "Procedure did not return reservation_id"
                    );
                }
            } catch (SQLException | RuntimeException error) {
                // This branch only handles errors BEFORE commit().
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Only commit if both the procedure and reading OUT succeeded.
            // Failure during commit() may leave an indeterminate state.
            connection.commit();
            return reservationId;
        }
    }
}
```

The example uses **Java 11+** because of `String.isBlank()`. Transaction and `CallableStatement` APIs are standard JDBC components; you can replace `isBlank()` with another check on older Java versions.

Points to check in the code:

1. `DataSource.getConnection()` supplies a connection owned by the service.
2. `setAutoCommit(false)` is called **before** executing the procedure.
3. `CallableStatement` uses `?` parameters and `registerOutParameter(...)`; inputs are never concatenated directly into SQL.
4. `call.execute()` runs the procedure. Per the illustrative contract, output is an `OUT` parameter and there is **no result set** to drain before reading OUT.
5. `call.getLong(4)` pairs with `call.wasNull()` to avoid confusing SQL `NULL` with ID 0.
6. If any operation before commit throws an error, the application requests `rollback()`; rollback errors are attached to the original exception.
7. `commit()` sits **outside** the rollback catch block so a failure at commit time is not assumed to have undone changes.
8. `try-with-resources` releases `CallableStatement` and `Connection`; with a connection pool, understand the pool's reset/rollback mechanics.

This code **is only transactionally sound if the procedure genuinely obeys the contract not to commit/roll back itself** and the tables support transactions. For critical workflows, include duplicate-request detection on retries, handle `SQLException` at `commit()`, and reconcile persisted state.

### 5.3. If the procedure returns multiple results

Some procedures return one or more `ResultSet`s and update counts before exposing `OUT` parameters. `CallableStatement.execute()` only indicates **whether the first result is a `ResultSet`**; `false` does not mean an error or no remaining results.

Example of iterating the JDBC result stream:

```java
boolean hasResultSet = call.execute();

while (true) {
    if (hasResultSet) {
        try (java.sql.ResultSet rs = call.getResultSet()) {
            while (rs.next()) {
                // Read columns per the current result set's contract.
            }
        }
    } else {
        int updateCount = call.getUpdateCount();
        if (updateCount == -1) {
            break; // No more result sets or update counts.
        }
        // There is an update count; process if required by the contract.
    }

    hasResultSet = call.getMoreResults();
}

// Read OUT parameters at the stage required by the driver.
```

This snippet is **illustrative inside a scope already holding `CallableStatement call`**, not a standalone program. Some drivers require draining all result sets and update counts before reading OUT parameters; result counts, column names, permissions, and result shapes must be defined in the contract. Do not treat every update count as a committed result.

## 6. Verifying Actual Behavior with Rollback Probes

Reading documentation and reviewing procedure definitions are necessary, yet **testing against the actual DBMS/driver and configuration** confirms the real boundary. Run tests on an isolated test database using a unique request ID per test and controlled inputs.

### 6.1. Probe principles

- Record data state **before the test**: stock, reservation records, related audit/outbox rows.
- Use a **unique request ID** to isolate a test run's changes from other data.
- Use **one connection** to run both the probe write and the procedure.
- Call `rollback()` explicitly when permitted by the DBMS/context.
- After the test transaction finishes, use a **fresh connection** to read from the authoritative data source; avoid potentially lagging replicas.
- Inspect tables modified indirectly by triggers or nested procedures as well.
- Test rollback errors and invalid-transaction states separately; never assume rollback always succeeds.

### 6.2. Example inserting a marker before CALL

You can create a dedicated probe table:

```sql
CREATE TABLE procedure_tx_probe (
    probe_id VARCHAR(64) PRIMARY KEY,
    marker VARCHAR(32) NOT NULL
);
```

Assume the table has been created and committed **before the test**. Then:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

// Run in a test environment. candidate_proc is the procedure under test.
static void probe(DataSource dataSource, String probeId)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        Throwable originalFailure = null;

        try {
            // Write a caller-owned change before calling the procedure.
            try (PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO procedure_tx_probe(probe_id, marker) "
                  + "VALUES (?, ?)")) {
                ps.setString(1, probeId);
                ps.setString(2, "BEFORE_CALL");
                ps.executeUpdate();
            }

            // Test contract: procedure takes one probeId.
            try (CallableStatement call = connection.prepareCall(
                    "{call candidate_proc(?)}")) {
                call.setString(1, probeId);
                call.execute();
            }

        } catch (SQLException | RuntimeException error) {
            originalFailure = error;
            throw error;
        } finally {
            // Intentionally roll back instead of committing to observe durability.
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                if (originalFailure != null) {
                    originalFailure.addSuppressed(rollbackError);
                } else {
                    throw rollbackError;
                }
            }
        }
    }
}
```

**Example assumptions:** `candidate_proc(?)` exists in the test database with separately defined logic. The code does not create the procedure and contains no cross-DBMS procedural SQL. It intentionally places an `INSERT` before the call so that if the procedure **commits the caller's transaction**, the `probe_id` row may still survive `rollback()`. If the DBMS forbids transaction control inside a procedure in that context, `CALL` may throw an error; record that finding as well.

If `rollback()` throws an error when an **original exception already exists**, the example preserves the rollback error in the original exception's `getSuppressed()`. If rollback fails when there was no original error, the code propagates the rollback error to the caller. The test still requires **re-reading via a fresh connection**, because calling rollback does not guarantee every side effect was undone.

### 6.3. Reading back on a fresh connection

```java
String sql = "SELECT marker FROM procedure_tx_probe WHERE probe_id = ?";

try (Connection inspect = dataSource.getConnection();
     PreparedStatement ps = inspect.prepareStatement(sql)) {
    ps.setString(1, probeId);
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(
                "Caller marker still exists: " + rs.getString("marker")
            );
        } else {
            System.out.println("Caller marker not found");
        }
    }
}
```

Also check any tables that `candidate_proc` or its triggers might modify. Draw conclusions only when the run uses an isolated environment, known initial state, finished transaction, and an authoritative inspection source.

| Post-Test Observation | Possible Conclusion to Investigate |
| --- | --- |
| No `procedure_tx_probe` row and no business changes remain | Consistent with the contract of joining the transaction and rolling back together |
| Probe row still exists after rollback and procedure ran | Sign that work before/during CALL was committed; investigate explicit/implicit commits |
| Probe rolled back but procedure's audit row still exists | Possible independent transaction or non-transactional effect; inspect specific mechanism |
| `CALL` throws an invalid transaction control error | DBMS or calling context forbids procedure commit/rollback as written |
| `SQLException` occurred yet data still changed | Call failure does not prove all writes were reverted |
| `rollback()` itself threw an error | Insufficient evidence of final state; reconcile data and handle connection health |

A single test **does not prove every business branch**. Test success, failure before DML, failure after the first DML, and internal exception-handling branches inside the procedure.

## 7. Logic and Transaction Test Matrix

| Scenario | Input / Fault Injection | What to Verify |
| --- | --- | --- |
| Success | Valid data, sufficient stock | Exactly one reservation, stock decremented properly, OUT matches data |
| Business rejection | Negative quantity or insufficient stock | OUT/error matches contract, no unintended modifications |
| Duplicate request ID | Send same `request_id` twice | Does not create two reservations; duplicate outcome is well-defined |
| Mid-procedure error | First DML succeeds, next violates a constraint | When caller rolls back, transactional changes vanish |
| Internally caught error | Procedure returns `FAILED` code | Java does not treat call as success; data stays consistent |
| Post-CALL error | Procedure returns, Java fails before commit | Does caller's rollback undo the procedure's changes? |
| Internal commit | If DBMS allows, procedure calls `COMMIT` | Were caller's pre-CALL changes committed unintentionally? |
| Internal DDL | Procedure creates/alters table or runs `TRUNCATE` | Is there an implicit commit, lost savepoint, or non-transactional effect? |
| Triggers/audit | Procedure write fires a trigger | Do audit/outbox share the transaction or run separately? |
| Concurrent calls | Two requests contend for the same product | Stock condition, locks, deadlocks, isolation, and retries |
| Dropped connection at commit | Java gets no `commit()` response | Is there a request ID to reconcile actual state? |

In transaction tests, successful `execute()` calls, `executeUpdate()` counts, or `OUT` codes do not replace **re-reading state after commit/rollback**. Those signals help diagnose issues, but do not by themselves prove the entire transaction ended as expected.

## 8. Special Operations Inside Procedures

### 8.1. DDL and implicit commits

In some DBMSs, statements like `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, or `TRUNCATE` can cause the current transaction to commit automatically. If a procedure contains such operations, an outer `rollback()` may not undo earlier DML.

Conversely, some DBMSs support transactional DDL for many statements while still restricting certain DDL inside transaction blocks or giving them special semantics. **Do not apply one blanket conclusion to all DBMSs.**

To reduce risk, manage schemas through an **independent migration process**, and keep business transactions focused on required DML.

### 8.2. Savepoints are not independent sub-transactions

A procedure may create savepoints if supported by the DBMS. `ROLLBACK TO SAVEPOINT` only undoes changes back to that marker within an active transaction; it does not equal `COMMIT`, nor does it create an independent transaction that can be confirmed separately.

If an implicit or internal commit occurs, earlier savepoints may become invalid. Never build logic assuming "roll back one part and reliably commit the rest" without checking error cases and DBMS recovery behavior.

### 8.3. Autonomous transactions and non-transactional side effects

Some DBMSs support executing work in an independent transaction, such as an autonomous transaction for audit logging. When the main transaction rolls back, the audit record **may still be committed**.

In addition, sequence/identity increments may not roll back like DML rows; sending messages, emails, API calls, or writing files are not automatically part of a JDBC transaction either. Never use "the sequence ID skipped a number" as proof that a reservation committed.

### 8.4. Session state and connection pools

A procedure can change session variables, default schema, settings, temporary tables, or connection-scoped attributes. These changes can outlive the transaction and affect the next borrower from a connection pool.

Check **what the pool resets** and whether the driver restores state. If an error leaves a connection/session untrustworthy, the connection management layer must discard it instead of returning it straight to the pool.

### 8.5. Dynamic SQL and execution privileges

A procedure may construct dynamic SQL. Java using `CallableStatement` with `?` protects **parameter passing from Java**; yet if the procedure itself concatenates input strings into unsafe dynamic SQL, SQL injection vulnerabilities can still exist **inside the database**.

Review the procedural language's parameter-binding mechanism, caller/definer execution rights, and the scope of tables the procedure can access. Scope application privileges to actual needs.

## 9. Error Handling, Retries, and Indeterminate Commit Results

Three situations must be distinguished:

1. **Error before calling `commit()`:** if the procedure honors the contract of joining Java's transaction, the service calls `rollback()`. Verify whether rollback was confirmed.
2. **Procedure self-committed:** changes may already be persisted before Java runs the next step. If later code fails, outer rollback cannot undo the committed part. Re-examine ownership and boundaries.
3. **Error during `commit()`:** the database may have persisted the transaction while the response was lost. `SQLException` alone is not enough to assert a rollback occurred.

For operations with real-world impact, use a **unique request ID** and persist a record committed **in the same transaction** as the business changes. When retrying, reuse the **same request ID** and verify payload consistency; never generate a fresh ID after a timeout.

```mermaid
flowchart TD
    A["Call procedure via CallableStatement"] --> B{"Did CALL produce valid result?"}
    B -->|No| C["Handle error/OUT code per contract"]
    B -->|Yes| D{"Who owns the transaction?"}
    C --> E["Attempt rollback if caller owns transaction"]
    D -->|"Caller; procedure does not commit"| F["Caller calls commit()"]
    D -->|"Procedure / separate transaction"| G["Reconcile state per contract"]
    F --> H{"Is commit confirmed?"}
    H -->|Yes| I["Complete successfully"]
    H -->|Unclear| G
    E --> J["Verify rollback and side effects"]
    G --> K["Check by requestId against authoritative data"]
```

When handling `SQLException`, you can traverse `getNextException()` for additional SQLStates and driver error codes, and check `getCause()` and `getSuppressed()` as needed. Those details aid diagnosis, **not proof of commit**. Above all, never blindly retry a procedure that could transfer money, place orders, deduct stock, or emit external side effects multiple times.

## 10. Common Misconceptions

| Misconception | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| "One `CALL` is an atomic transaction." | Procedures can have multiple branches, DDL, internal commits, or non-transactional side effects | Verify the contract and actual boundaries |
| "Java called `setAutoCommit(false)` so the procedure cannot commit." | Some DBMSs/contexts allow commits inside procedures | Test per DBMS/driver and ownership rules |
| "`execute()` throwing no error means business success." | Procedure may return a FAILED code or swallow errors | Inspect OUT/status and database state |
| "Procedure threw an error so all prior SQL rolled back." | An internal commit may have occurred or the error only aborted one statement | Check state and reconcile |
| "Java `rollback()` always cancels audit logs too." | Audit may be in an autonomous transaction or external system | Classify every side effect |
| "Savepoints are independent nested transactions." | Savepoints do not commit isolated portions | Understand transaction boundaries and DBMS rules |
| "`PreparedStatement`/`CallableStatement` prevents all SQL injection." | Dynamic SQL inside a procedure can unsafely concatenate strings | Bind parameters on both Java and procedure sides |
| "The procedure returned an ID, so the record is committed." | IDs can be generated before commit or sequences may not roll back | Confirm transaction outcome |
| "Retrying with a new ID after a commit error is safe." | Can duplicate business actions if the commit actually succeeded | Use idempotency and reconciliation |

## 11. Practice Exercises

**Exercise 1 — Transaction scope.** Java calls `setAutoCommit(false)`, executes `UPDATE A`, then calls a procedure containing an internal `COMMIT` (assuming the DBMS allows it). Then Java calls `rollback()`. Is `UPDATE A` guaranteed to be undone?

*Answer:* No. If the procedure commits the active transaction, the earlier `UPDATE A` may have been committed; verify the DBMS/context behavior.

**Exercise 2 — OUT reports failure.** A procedure catches an error and returns `status='FAILED'`, yet `CallableStatement.execute()` returns normally. What must Java do before `commit()`?

*Answer:* Read and check the status per contract, take the failure branch, and roll back when the caller owns the transaction; never treat the absence of an exception as success.

**Exercise 3 — Reading after rollback.** In a test database, Java inserts a probe row, calls a procedure, and rolls back. A fresh connection still sees the probe row. List at least two possibilities to investigate.

*Hint:* the procedure or DDL committed the transaction; a non-transactional table engine was used; rollback did not take effect; test data collided with another actor.

**Exercise 4 — Procedure with multiple result sets.** `call.execute()` returns `false`. Is it certain that the procedure returned no SQL results at all?

*Answer:* No. `false` can mean the first result is an update count or not a `ResultSet`; use `getUpdateCount()` and `getMoreResults()` per contract.

**Exercise 5 — Independent transaction.** Audit data is written and committed by the procedure in an independent transaction. The main calling transaction rolls back. Can the audit row still exist?

*Answer:* Yes, if the autonomous/separate transaction committed successfully; do not assume it rolled back together.

**Exercise 6 — Commit failure.** Java calls a procedure, receives a valid result, and then `commit()` throws a connection-loss error. Should it retry using a new `request_id`?

*Answer:* No. Keep the original request ID and reconcile the transaction; the commit may have succeeded even though Java never received the response.

## Conclusion

**Evaluating stored procedures in JDBC must go beyond checking whether `CallableStatement.execute()` succeeded.** You must determine all direct and indirect changes, how the procedure handles errors, what result types it returns, and especially **who owns the transaction boundary**. A procedure with internal `COMMIT`s, implicit-commit DDL, or autonomous transactions can prevent Java `rollback()` from restoring business state. Define clear contracts, verify on the real DBMS/driver using rollback probes and independent read connections, handle `OUT`/result sets carefully, and use idempotency when retrying. When these conditions are met, stored procedures can serve as reliable components in relational database access workflows with JDBC.
