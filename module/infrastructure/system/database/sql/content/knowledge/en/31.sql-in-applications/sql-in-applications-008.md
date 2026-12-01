# Batch Execution and Partial Error Handling

Applications often need to send many SQL operations with the same structure: importing thousands of orders, updating the status of a set of tickets, writing multiple line items, or syncing data from an external source. Sending one statement at a time over the network creates excessive round trips between the application and the database. **Batch execution** lets you group similar operations to reduce communication overhead and boost throughput.

However, a batch may contain a row that violates a unique key, foreign key, `CHECK` constraint, trigger, or business rule. When one operation fails, the application must decide clearly:

- Cancel the entire batch to guarantee **all-or-nothing**?
- Keep valid rows and skip individual failing rows?
- Roll back a smaller group (*chunk*) and retry row by row to isolate the failure?
- Retry the entire transaction when a deadlock or serialization failure occurs?
- Determine accurately which rows actually committed if the driver throws `BatchUpdateException`?

This lesson belongs to the **SQL in Applications** chapter of the Database SQL module, focusing on Java JDBC and database transaction mechanisms. Primary examples use `PreparedStatement`, `addBatch()`, `executeBatch()`, `BatchUpdateException`, `Savepoint`, and explicit transactions.

**Key distinction:** batching is how multiple commands are sent/executed; a transaction is how commit/rollback boundaries are defined. A batch does not automatically mean "every command succeeds or fails together." For clear atomicity, the application must manage transactions appropriately for the DBMS and driver.

## 1. What Is Batch Execution?

Suppose the application needs to insert 1,000 ticket rows with the same structure:

```sql
INSERT INTO tickets (ticket_id, title, status)
VALUES (?, ?, ?);
```

Sending each SQL statement individually can incur 1,000 prepare/send/receive cycles. With batching, the application prepares the statement once, swaps parameters and adds each parameter set to the batch, then sends the batch:

```java
PreparedStatement ps = conn.prepareStatement(
    "INSERT INTO tickets (ticket_id, title, status) VALUES (?, ?, ?)"
);

for (Ticket ticket : tickets) {
    ps.setLong(1, ticket.id());
    ps.setString(2, ticket.title());
    ps.setString(3, ticket.status());
    ps.addBatch();
}

int[] counts = ps.executeBatch();
```

Drivers and DBMSs may optimize how the batch is transmitted and executed. Depending on the driver, a batch may be sent as multiple commands, via a dedicated batch protocol, or rewritten into a multi-row form. Therefore, never assume a batch always executes as **a single SQL statement** on the database side.

### 1.1. What Work Fits Batching?

- Importing many records with the same schema.
- Updating statuses across many orders.
- Inserting multiple detail lines for a single business operation.
- Loading staging tables chunk by chunk.
- Syncing data from a message queue or file.
- Deleting/updating many rows by a controlled list of keys.

### 1.2. When Not to Group Into One Batch?

- Each operation depends on the previous operation's returned result so parameters cannot be known upfront.
- Each row follows different logic requiring separate SQL branches.
- One command must return data to decide whether to send the next command.
- Oversized batches inflate memory usage, lock hold time, and rollback cost.
- Business rules require each record to commit independently and be individually retryable.

Batching is a communication optimization tool, not a rule that "bigger batches are always better."

## 2. Distinguishing Batch, Transaction, and Chunk

These three concepts are related yet answer different questions.

| Concept | Question answered | Example |
| --- | --- | --- |
| **Batch** | How are many similar commands sent? | `addBatch()` then `executeBatch()` |
| **Transaction** | Which changes commit or roll back together? | `setAutoCommit(false)`, `commit()`, `rollback()` |
| **Chunk** | How is a large data set split into processing groups? | 500 records/chunk |

A transaction can contain multiple batches. A batch can run inside a transaction. A chunk can map to one transaction or be part of a larger transaction.

### 2.1. Three Common Policies

**All-or-nothing:** Every row in the batch commits together or the whole transaction rolls back. Use when rows form an indivisible business unit.

**Per-row best-effort:** Each row has a savepoint; failing rows roll back individually while valid rows proceed. Use only when business rules permit partial results.

**Per-chunk best-effort:** A group runs as a batch; if the group fails, roll back the chunk and either retry row by row or mark the entire chunk failed. Well suited for large imports.

### 2.2. Processing Flow Diagram

```mermaid
flowchart TD
    A["Receive list of records"] --> B["Split into suitable chunks"]
    B --> C["Open transaction"]
    C --> D["Create PreparedStatement and addBatch"]
    D --> E["executeBatch"]
    E --> F{"Succeeded?"}
    F -- Yes --> G["Commit per policy"]
    F -- No --> H{"Error policy"}
    H -- "All-or-nothing" --> I["Roll back entire transaction"]
    H -- "Per chunk" --> J["Roll back to chunk savepoint"]
    H -- "Per row" --> K["Roll back failing row savepoint"]
    J --> L["Retry row by row or mark chunk"]
    K --> M["Record skippable error"]
    L --> N["Commit permitted portion"]
    M --> N
```

This diagram illustrates architectural options only. Each DBMS has its own transaction and error rules; some errors render a transaction unusable until rollback.

## 3. Practice Dataset

Primary examples use PostgreSQL with a tickets table. You can create a dedicated `demo_batch_393` schema on a sandbox database.

### 3.1. Create Table

```sql
CREATE SCHEMA demo_batch_393;

CREATE TABLE demo_batch_393.tickets (
    ticket_id BIGINT PRIMARY KEY,
    external_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    priority INTEGER NOT NULL
        CHECK (priority BETWEEN 1 AND 5),
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_progress', 'done')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Each row has:

- `ticket_id`: primary key supplied by the application.
- `external_key`: identifier from an external system, must be unique.
- `title`: required description.
- `priority`: from 1 to 5.
- `status`: accepts only the three defined states.

These constraints produce predictable errors during batch testing.

### 3.2. Insert Sample Data

```sql
INSERT INTO demo_batch_393.tickets (
    ticket_id, external_key, title, priority, status
)
VALUES
    (1, 'EXT-001', 'Cannot log in', 3, 'open'),
    (2, 'EXT-002', 'Update profile', 2, 'open');
```

Sample input rows for batch testing:

| ticket_id | external_key | title | priority | Condition |
| ---: | --- | --- | ---: | --- |
| 3 | EXT-003 | Missing email | 4 | Valid |
| 4 | EXT-004 | Payment error | 5 | Valid |
| 5 | EXT-002 | Duplicate external key | 2 | Violates UNIQUE |
| 6 | EXT-006 | Missing title | 3 | Violates NOT NULL if NULL passed |
| 7 | EXT-007 | Priority 9 | 9 | Violates CHECK |
| 8 | EXT-008 | Cannot update | 1 | Valid |

### 3.3. Verify State

```sql
SELECT ticket_id, external_key, title, priority, status
FROM demo_batch_393.tickets
ORDER BY ticket_id;
```

Before running examples, the table contains only tickets 1 and 2. If you ran tests earlier, reset sample data safely in the sandbox or use new IDs; never delete shared data.

## 4. JDBC PreparedStatement and addBatch

### 4.1. Prepare a Parameterized SQL Statement

In Java, use `PreparedStatement` for commands sharing the same structure:

```java
String sql =
    "INSERT INTO demo_batch_393.tickets " +
    "(ticket_id, external_key, title, priority, status) " +
    "VALUES (?, ?, ?, ?, ?)";

PreparedStatement ps = conn.prepareStatement(sql);
```

The `?` symbols mark parameter positions. Values are bound using methods such as `setLong`, `setString`, `setInt`, `setNull`, and `setBigDecimal` instead of concatenating user data into the SQL string.

### 4.2. Add Multiple Parameter Sets to the Batch

```java
for (TicketInput ticket : tickets) {
    ps.setLong(1, ticket.id());
    ps.setString(2, ticket.externalKey());
    ps.setString(3, ticket.title());
    ps.setInt(4, ticket.priority());
    ps.setString(5, "open");

    ps.addBatch();
}

int[] counts = ps.executeBatch();
```

`addBatch()` stores the current parameter set as an item in the batch. `executeBatch()` instructs the driver to execute the queued items.

Every loop iteration must bind **all parameters** of the SQL statement. If you forget a parameter, the driver may throw an unset-parameter error or retain the prior value depending on statement handling; write code that never relies on leftover values.

### 4.3. PreparedStatement vs. Statement

| Type | How batch items are added | Suitable for |
| --- | --- | --- |
| `Statement` | `addBatch("UPDATE ...")` | Different SQL statements constructed safely |
| `PreparedStatement` | Bind parameters then `addBatch()` | Same SQL, multiple data sets |

Never concatenate untrusted input into `Statement.addBatch(String)`. `PreparedStatement` both separates data from SQL syntax and reuses the statement structure.

### 4.4. clearBatch and clearParameters

- `clearBatch()` removes queued commands not yet executed.
- `clearParameters()` clears currently bound parameter values on the prepared statement.
- Close the statement via try-with-resources when done.

You do not need to call `clearParameters()` after each `addBatch()` in typical loops; current parameter values are captured into the batch per the JDBC contract. Still, bind every parameter cleanly for the next item.

## 5. Java Example: Atomic Batch in One Transaction

Policy: **if any ticket fails, no ticket in the batch commits**.

### 5.1. Java Data Model

The example below uses Java 8+ without relying on records:

```java
public final class TicketInput {
    private final long id;
    private final String externalKey;
    private final String title;
    private final int priority;

    public TicketInput(
            long id,
            String externalKey,
            String title,
            int priority
    ) {
        this.id = id;
        this.externalKey = externalKey;
        this.title = title;
        this.priority = priority;
    }

    public long id() { return id; }
    public String externalKey() { return externalKey; }
    public String title() { return title; }
    public int priority() { return priority; }
}
```

### 5.2. The insertAtomically Method

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class TicketBatchWriter {
    private final DataSource dataSource;

    public TicketBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int[] insertAtomically(List<TicketInput> tickets)
            throws SQLException {

        String sql =
            "INSERT INTO demo_batch_393.tickets " +
            "(ticket_id, external_key, title, priority, status) " +
            "VALUES (?, ?, ?, ?, 'open')";

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);

            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                for (TicketInput ticket : tickets) {
                    ps.setLong(1, ticket.id());
                    ps.setString(2, ticket.externalKey());
                    ps.setString(3, ticket.title());
                    ps.setInt(4, ticket.priority());
                    ps.addBatch();
                }

                int[] counts = ps.executeBatch();
                conn.commit();
                return counts;

            } catch (SQLException | RuntimeException error) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Key points:

1. `setAutoCommit(false)` starts an application-managed transaction.
2. All items are added to the same batch.
3. `commit()` runs only if `executeBatch()` completes without throwing.
4. On `SQLException` or runtime error during preparation/execution, `rollback()` is called.
5. If `rollback()` also fails, the rollback error is attached to the original error via `addSuppressed()`.
6. `Connection` and `PreparedStatement` are closed by try-with-resources.

In practice, keep parameter binding and batching inside the error-handling block as shown. If a transaction started and code exits via an error other than the caught `SQLException`/`RuntimeException`, the connection must be handled per your application's pool/transaction policy. Never return a connection with an unresolved transaction to the pool.

### 5.3. Why Is setAutoCommit(false) Needed?

A fresh JDBC connection typically defaults to auto-commit mode. When auto-commit is on, each statement is committed per driver/database rules upon completion. Never assume a single `executeBatch()` under auto-commit always creates an atomic unit covering all items across every driver.

When **the entire batch must commit or roll back together**, disable auto-commit, execute the batch, and call `commit()`/`rollback()` explicitly.

### 5.4. Never Put commit Inside a Loop

Pattern unsuitable for all-or-nothing:

```java
for (TicketInput ticket : tickets) {
    insertOne(conn, ticket);
    conn.commit();
}
```

Every commit forfeits the ability to roll back the entire batch if a later row fails. That is a "one transaction per row" policy, not an atomic batch transaction.

## 6. executeBatch Results and BatchUpdateException

`executeBatch()` returns an `int[]` containing result codes for the commands in the batch.

### 6.1. Common Values

| Value | JDBC constant | Meaning |
| ---: | --- | --- |
| Non-negative integer | Affected row count | Driver reports rows updated/inserted/deleted |
| -2 | `Statement.SUCCESS_NO_INFO` | Command succeeded, affected row count unknown |
| -3 | `Statement.EXECUTE_FAILED` | Command recorded as failed in batch result |

Do not compare every element against `1`. Valid operations can affect `0` rows; some drivers return `SUCCESS_NO_INFO` even when commands succeed.

### 6.2. BatchUpdateException

If a command in the batch fails, the driver may throw `BatchUpdateException`, a subclass of `SQLException`.

```java
try {
    int[] counts = ps.executeBatch();
    System.out.println("Batch completed: " + counts.length);
} catch (BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();

    System.err.println(
        "Batch failed; reported update counts = " + counts.length
    );

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];

        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("Command " + i + " failed");
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println(
                "Command " + i + " succeeded; row count unknown"
            );
        } else {
            System.out.println(
                "Command " + i + " affected " + count + " rows"
            );
        }
    }

    throw error;
}
```

`getUpdateCounts()` returns what the driver reports for processed commands. **Never assume the array always has one element per original command**, or that every driver always stops or continues at the exact same position after an error.

One driver may stop at the failing command; another may continue processing remaining commands and mark `EXECUTE_FAILED` at corresponding positions. Array length and contents depend on driver behavior per JDBC and how the batch was sent.

### 6.3. Do Not Infer Committed Data Solely from Update Counts

A `BatchUpdateException` may show that some commands executed before the failure. However, if the batch ran inside an explicit transaction and the application rolls back, **commands that succeeded before the error are no longer committed**.

Conversely, under auto-commit or different driver/database execution modes, partial results may already be persisted. Therefore:

- Update counts describe execution outcomes reported by the driver.
- Transaction/commit determines which data is durable.
- Reconciliation queries or idempotency keys determine outcomes when commit status is uncertain.

### 6.4. Walking the Exception Chain

An error may carry additional details via `getNextException()`:

```java
SQLException current = error;

while (current != null) {
    System.err.println("SQLState: " + current.getSQLState());
    System.err.println("Vendor code: " + current.getErrorCode());
    System.err.println("Message: " + current.getMessage());

    current = current.getNextException();
}
```

Never log passwords, tokens, personal data, or full sensitive payloads when printing errors. Log only correlation IDs, `SQLState`, constraint names if provided by the driver, and approved fields.

### 6.5. Large Batches and executeLargeBatch

JDBC 4.2 (Java 8+) provides `executeLargeBatch()` returning `long[]` to support update counts exceeding `int` range:

```java
long[] counts = ps.executeLargeBatch();
```

`BatchUpdateException` also offers `getLargeUpdateCounts()` in matching JDBC versions. The driver must support this API and result type; for older drivers, `executeBatch()` remains the more widely compatible option.

## 7. Why Can One Failing Row Break the Whole Transaction?

Suppose a batch contains three operations:

```text
1. INSERT ticket 3 — valid
2. INSERT ticket 5 — duplicate external_key
3. INSERT ticket 8 — valid
```

In PostgreSQL, if commands run in one transaction and the second encounters an unhandled SQL error, the transaction enters an aborted state. Subsequent SQL statements in that transaction are rejected until rollback or rollback to a valid savepoint.

Flow:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant DB as PostgreSQL
    App->>DB: BEGIN (autoCommit=false)
    App->>DB: INSERT ticket 3
    DB-->>App: success
    App->>DB: INSERT ticket 5 (duplicate key)
    DB-->>App: SQLSTATE 23505
    App->>DB: INSERT ticket 8
    DB-->>App: transaction is aborted
    App->>DB: ROLLBACK
    DB-->>App: ticket 3/5/8 changes undone
```

Even if the driver reported a successful update count for ticket 3, ticket 3 is still rolled back if the application rolls back the entire transaction.

### 7.1. Statement Atomicity vs. Transaction Atomicity

Distinguish two levels:

- **Statement atomicity:** a failed SQL statement leaves no half-completed change per DBMS semantics.
- **Transaction atomicity:** all transactional changes in an uncommitted transaction are confirmed or undone together.

A JDBC batch can contain many statements. A transaction can contain many batches and additional statements.

### 7.2. When Can a Partial Subset Be Kept?

If the application uses auto-commit, gives each command its own transaction, or uses savepoints to recover from individual errors, some changes before/after an error may commit per policy. That is an explicit design choice, not an automatic property of `executeBatch()`.

## 8. Partial Error Handling with SAVEPOINT

If business rules allow keeping valid tickets and skipping failing ones, create a savepoint before each row. When a statement fails, roll back to that savepoint and continue.

### 8.1. Idea

```text
BEGIN TRANSACTION
  SAVEPOINT row_1
  INSERT ticket 3
  RELEASE row_1

  SAVEPOINT row_2
  INSERT ticket 5 → UNIQUE error
  ROLLBACK TO row_2
  RELEASE row_2

  SAVEPOINT row_3
  INSERT ticket 8
  RELEASE row_3
COMMIT
```

Result: tickets 3 and 8 commit; ticket 5 is skipped and recorded as failed.

### 8.2. Java: Row-by-Row Handling with Savepoints

This example targets PostgreSQL/DBMSs supporting savepoints and transactions. `isSkippableDataError()` must be defined per the application's **business error contract**, never ignoring arbitrary SQL errors.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;
import java.util.ArrayList;
import java.util.List;

public final class PartialBatchWriter {

    public static final class Failure {
        private final long ticketId;
        private final String sqlState;
        private final String message;

        public Failure(long ticketId, SQLException error) {
            this.ticketId = ticketId;
            this.sqlState = error.getSQLState();
            this.message = error.getMessage();
        }

        public long ticketId() { return ticketId; }
        public String sqlState() { return sqlState; }
        public String message() { return message; }
    }

    public static final class Result {
        private final int inserted;
        private final List<Failure> failures;

        public Result(int inserted, List<Failure> failures) {
            this.inserted = inserted;
            this.failures = failures;
        }

        public int inserted() { return inserted; }
        public List<Failure> failures() { return failures; }
    }

    private static boolean isSkippableDataError(SQLException error) {
        String state = error.getSQLState();

        // Skip only specific business-approved data errors.
        // 23505: unique_violation (PostgreSQL)
        // 23514: check_violation (PostgreSQL)
        return "23505".equals(state) || "23514".equals(state);
    }

    public static Result insertBestEffort(
            Connection conn,
            List<TicketInput> tickets
    ) throws SQLException {

        if (conn.getAutoCommit()) {
            throw new SQLException(
                "Best-effort savepoint mode requires autoCommit=false"
            );
        }

        String sql =
            "INSERT INTO demo_batch_393.tickets " +
            "(ticket_id, external_key, title, priority, status) " +
            "VALUES (?, ?, ?, ?, 'open')";

        int inserted = 0;
        List<Failure> failures = new ArrayList<>();

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            for (TicketInput ticket : tickets) {
                Savepoint savepoint = conn.setSavepoint();

                try {
                    ps.setLong(1, ticket.id());
                    ps.setString(2, ticket.externalKey());
                    ps.setString(3, ticket.title());
                    ps.setInt(4, ticket.priority());

                    ps.executeUpdate();
                    conn.releaseSavepoint(savepoint);
                    inserted++;

                } catch (SQLException error) {
                    try {
                        conn.rollback(savepoint);
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                        throw error;
                    }

                    if (!isSkippableDataError(error)) {
                        throw error;
                    }

                    failures.add(new Failure(ticket.id(), error));
                    conn.releaseSavepoint(savepoint);
                }
            }
        }

        return new Result(inserted, failures);
    }
}
```

### 8.3. Caller Must Decide Commit or Rollback

The method above **does not commit itself**. The caller owns the transaction:

```java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        PartialBatchWriter.Result result =
            PartialBatchWriter.insertBestEffort(conn, tickets);

        // Error results can be persisted where appropriate
        // if they should commit alongside valid rows.
        conn.commit();

        System.out.println("Inserted: " + result.inserted());
        System.out.println("Rejected: " + result.failures().size());

    } catch (SQLException | RuntimeException error) {
        try {
            conn.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

If any non-skippable error occurs, the caller rolls back the entire transaction. Earlier valid rows in the transaction are not committed either.

### 8.4. Why Not Catch Every SQLException and Continue?

An error might be:

- A business-skippable data error, such as duplicate key.
- A database connection drop.
- A deadlock or serialization failure.
- Missing permissions.
- An SQL syntax error.
- A configuration or driver bug.
- An unrecoverable transaction state.

Swallowing all errors can make the application report "completed" while the connection dropped, the transaction aborted, or configuration broke.

Continue only for **an explicitly approved list of skippable errors**. For connection or transaction errors, normally stop and handle at the full-transaction level.

### 8.5. Limitations of the Example

- `releaseSavepoint()` may be unsupported or behave differently depending on the driver; handle errors accordingly.
- Some severe errors cause rolling back to a savepoint to fail too; then roll back the whole transaction and discard the connection.
- `Failure` in the example stores `message` for illustration; production should avoid logging sensitive data inside messages.
- Writing error rows into a table inside the same transaction means a full transaction rollback also rolls back those error rows. To persist rejection logs durably, write after rollback or via an independent observability pipeline.

## 9. Chunked Batching and Fallback When a Group Fails

With millions of records, creating a savepoint per row can add overhead. A balanced approach splits data into chunks—such as 200 or 500 records—and sends each chunk via `executeBatch()`.

These numbers are illustrative only; measure based on payload size, latency, driver, indexes, triggers, locks, and DB resources.

### 9.1. Chunk Flow

```text
List of 10,000 rows
  ├── Chunk 1: 500 rows → batch succeeded → keep
  ├── Chunk 2: 500 rows → error → roll back chunk
  │       └── retry row by row to isolate failing record
  ├── Chunk 3: 500 rows → batch succeeded → keep
  └── ...
COMMIT transaction per import policy
```

If the whole import is one atomic unit, commit only after all chunks finish; an unrecoverable chunk rolls back **the entire transaction**.

If the import allows independent chunks, each chunk can run in its own transaction. Earlier committed chunks then persist if a later chunk fails. Record checkpoints so execution can resume from the right position.

### 9.2. Savepoint per Chunk

```java
conn.setAutoCommit(false);

Savepoint chunkSavepoint = conn.setSavepoint();

try {
    // Add chunk elements to PreparedStatement.
    // ps.executeBatch();
    conn.releaseSavepoint(chunkSavepoint);

} catch (BatchUpdateException error) {
    conn.rollback(chunkSavepoint);

    // The batch was undone back to the start of the chunk.
    // Can retry row by row with per-row savepoints
    // if business rules allow partial success.
}
```

If the batch executed some commands before failing, rolling back to the savepoint undoes transactional changes made after the savepoint on supporting engines. That is why placing the savepoint **before sending the chunk** is essential.

### 9.3. Row-by-Row Fallback to Isolate Errors

After rolling back the chunk, you can:

1. Create a savepoint for each row.
2. Execute each row individually using the same prepared statement.
3. Roll back failing rows.
4. Record error codes and row identifiers.
5. Keep valid rows if permitted by business rules.

This uses more round trips than the initial batch, but only for failing chunks—balancing throughput and diagnostic precision.

### 9.4. Never Use Update Counts as a Commit Checkpoint

Do not mark a chunk "committed" merely because `executeBatch()` returned expected update counts. Confirm `commit()` succeeded and update checkpoints in a consistent transactional design.

If checkpoints live in the database, ideally write the checkpoint **in the same transaction** as the chunk's rows. If writing checkpoints externally, use idempotency/reconciliation to handle cases where commit succeeded yet the connection dropped before receiving the reply.

## 10. BatchUpdateException: Reading Errors with Discipline

### 10.1. Do Not Assume the Driver Stops at the Failing Command

JDBC allows drivers to handle batches according to DBMS capabilities. When a command fails, a driver may stop or continue remaining commands per its supported behavior; `BatchUpdateException` contains the update counts reported by the driver.

Thus, a 10-command batch can return:

- A `counts` array shorter than 10 if the driver halted early.
- An array containing success entries and `EXECUTE_FAILED` if the driver continued.
- `SUCCESS_NO_INFO` for commands that succeeded with unknown row counts.

Do not write logic claiming "command 4 definitely failed because the array has 3 elements" without verifying your driver and batch implementation.

### 10.2. Batch Rewriting Changes Error Granularity

Some drivers have options to rewrite a batch of statements into a single multi-row statement or more efficient wire protocol. This can improve performance, while **error granularity and update counts** may differ from executing individual statements.

For example, PostgreSQL JDBC offers batch-insert optimizations such as `reWriteBatchedInserts` in applicable driver versions. When toggling such options, test:

- Performance.
- Update count results.
- How unique/check errors are reported.
- Ability to pinpoint failing rows.
- Transaction/rollback behavior.

Never depend on specific failure ordering when changing driver versions or rewrite settings.

### 10.3. SQLState Helps Classify Error Categories

| SQLState class | General meaning | Typical handling |
| --- | --- | --- |
| `23` | Integrity constraint violation | Check data/constraints; possibly skip per policy |
| `40` | Transaction rollback | Consider bounded full-transaction retry |
| `08` | Connection exception | Check connection; commit outcome may be unknown |
| `42` | Syntax/access rule violation | Fix SQL/privileges/schema; do not retry blindly |
| `25` | Invalid transaction state | Check transaction state and rollback/savepoint |

PostgreSQL examples:

- `23505`: unique violation.
- `23503`: foreign key violation.
- `23514`: check violation.
- `40001`: serialization failure.
- `40P01`: deadlock detected.
- `25P02`: transaction is in aborted state.

Standard `SQLState` and vendor error codes vary by DBMS. Never treat a PostgreSQL-specific code as a multi-DBMS contract without a mapping layer.

### 10.4. Duplicate Errors Can Represent Valid Business Conflicts

An existing external key can have three meanings:

- A duplicate record that must be rejected.
- A retry of an already succeeded message that should return the prior result.
- A request to update an existing record, fitting an `UPSERT`.

Seeing `23505` does not automatically mean it is safe to skip. The application must know which **idempotency key** or sync rule applies.

## 11. Retries: Retry Only the Right Errors and Right Scope

A batch can fail due to bad data or concurrency conflicts. These two must not be handled identically.

### 11.1. Data Errors Do Not Heal on Retry

Examples:

- `NOT NULL` violated.
- `CHECK` violated.
- Missing foreign key.
- Unparseable data.
- Unique key colliding with an existing record where business rules do not define upsert.

Resending the exact same batch with the same data simply reproduces the same failure. Fix the data, mark rejected, or apply defined business rules.

### 11.2. Deadlocks and Serialization Failures Can Be Retried

A transaction may be aborted due to lock contention or isolation serialization checks.

In PostgreSQL, `40001` and `40P01` are common candidates for retrying **the entire transaction**.

Never retry only the last SQL statement if the prior transaction already rolled back; re-run the read–validate–write logic from the start against fresh state.

### 11.3. Bounded Retries with Backoff

Conceptual pattern:

```java
int maxAttempts = 3;

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        executeWholeTransaction();
        break;
    } catch (SQLException error) {
        if (!isRetryableTransactionError(error)
                || attempt == maxAttempts) {
            throw error;
        }

        sleepWithBackoffAndJitter(attempt);
    }
}
```

`executeWholeTransaction()` must create and finish a fresh transaction each attempt. `sleepWithBackoffAndJitter()` is illustrative; production needs timeouts, interrupt handling, total time budgets, and avoiding thundering-herd retry storms.

### 11.4. Idempotency When COMMIT Outcome Is Unknown

A tricky scenario:

1. Application sends `COMMIT`.
2. Database commits successfully.
3. Connection drops before the application receives the reply.
4. Application does not know whether the transaction committed.

Retrying an order-creation batch without idempotency can create duplicate orders or fail with duplicate keys.

Common solution:

- Every request carries a stable idempotency key.
- Database protects the key with a `UNIQUE` constraint.
- Store the key's processing outcome in the same transaction.
- On retry, query the saved outcome and return it instead of executing the business work again.

Never treat a `BatchUpdateException` or connection drop after `commit()` as proof that no changes committed.

## 12. Idempotency and UPSERT in Batches

### 12.1. Using external_key as an Idempotency Key

The demo table already has:

```sql
external_key TEXT NOT NULL UNIQUE
```

This prevents creating two tickets with the same external key. Still, for safe retries, you must define what happens when the key already exists.

### 12.2. PostgreSQL ON CONFLICT DO NOTHING

Example:

```sql
INSERT INTO demo_batch_393.tickets (
    ticket_id, external_key, title, priority, status
)
VALUES (?, ?, ?, ?, 'open')
ON CONFLICT (external_key) DO NOTHING;
```

The command can succeed in SQL while affecting `0` rows when `external_key` already exists. Thus an update count of `0` does not mean an error.

### 12.3. PostgreSQL ON CONFLICT DO UPDATE

If business rules call for updating existing tickets:

```sql
INSERT INTO demo_batch_393.tickets (
    ticket_id, external_key, title, priority, status
)
VALUES (?, ?, ?, ?, 'open')
ON CONFLICT (external_key)
DO UPDATE SET
    title = EXCLUDED.title,
    priority = EXCLUDED.priority;
```

This is a specific synchronization policy. Decide:

- May `status` be overwritten?
- Should already-`done` tickets be preserved?
- Can `ticket_id` from external sources change?
- If the same key arrives from two workers, which timestamp/version decides the newer record?

`UPSERT` does not resolve business event-ordering conflicts by itself.

### 12.4. Idempotency Does Not Make Every Re-Run Harmless

A batch may trigger emails, debit funds, or publish external events. If the database transaction rolls back after external side effects occurred, retrying can send or debit again.

Use transactional outboxes, consumer idempotency keys, and external deduplication. Never call external APIs/email inside a batch loop assuming a DB rollback will undo them.

## 13. Generated Keys and Batch Results

Sometimes an application needs DB-generated IDs to insert child rows after inserting parent rows.

### 13.1. getGeneratedKeys

JDBC provides:

```java
PreparedStatement ps = conn.prepareStatement(
    "INSERT INTO tickets (external_key, title, priority, status) " +
    "VALUES (?, ?, ?, 'open')",
    Statement.RETURN_GENERATED_KEYS
);
```

After execution, the application can call `getGeneratedKeys()`. However, support for **multiple generated keys in a batch** depends on driver, DBMS, and version; never assume the keys array maps cleanly 1:1 to every batch item when conflicts or errors occur.

### 13.2. Pre-Assign IDs for Clear Parent–Child Links

For multi-table imports with FKs, one option is generating stable IDs in the application (UUIDs or source-system IDs) before batching:

```text
orders:
  order_id = 8f... (already known)

order_items:
  order_id = 8f... (references same ID)
```

Parent and child batches can then be built without reading back generated keys row by row.

### 13.3. PostgreSQL RETURNING

PostgreSQL supports `INSERT ... RETURNING`, though how the JDBC driver combines `RETURNING` with batching and generated keys varies. When exact ID correlation is needed, test your real driver; sometimes a multi-row insert with `RETURNING` or application-generated IDs fits better.

### 13.4. Never Infer Generated Key Positions from Update Counts

An `ON CONFLICT DO NOTHING` item may affect `0` rows while the next item inserts successfully. If the driver returns only generated keys for inserted rows, key positions no longer match the application's assumed command indexes.

Correlate results via a stable business key or verify the exact driver contract. Never zip generated keys to inputs solely by position unless guaranteed by the driver.

## 14. Splitting Batches and Choosing Chunk Size

Too small a batch creates excessive round trips; too large a batch increases memory usage, lock duration, rollback time, and failure-isolation effort.

### 14.1. Influencing Factors

- Column count and payload size per row.
- Network latency between application and database.
- Whether the driver rewrites batches.
- Indexes, foreign keys, triggers, and constraints.
- Lock contention levels.
- Application and database memory.
- Maximum allowed transaction duration.
- Retryability and checkpoint recovery needs.

### 14.2. There Is No Universal Optimal Batch Size

Benchmark levels such as 100, 250, 500, and 1,000 rows/chunk on representative data, measuring:

- Rows/second.
- P50/P95 latency per chunk.
- CPU, I/O, and WAL/redo volume.
- Deadlock/serialization failure rates.
- Application heap usage.
- Error rate and fallback handling time.
- Rollback duration when a chunk fails.

Pick sizes from measurements, not a myth that "500 is always best."

### 14.3. Chunks and Transaction Boundaries

| Strategy | Advantage | Trade-off |
| --- | --- | --- |
| One transaction for whole import | Whole import is atomic | Long transaction, huge rollback, long-held locks |
| One transaction per chunk | Easier chunk checkpoints and retries | Earlier chunks remain committed if a later chunk fails |

When committing per chunk, persist progress and design idempotency so reruns do not duplicate records.

### 14.4. Example Chunking a List in Java

```java
static <T> List<List<T>> chunks(List<T> items, int chunkSize) {
    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize must be positive");
    }

    List<List<T>> result = new ArrayList<>();

    for (int start = 0; start < items.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, items.size());
        result.add(items.subList(start, end));
    }

    return result;
}
```

`subList()` is a view over the original list; do not mutate the list while chunks are being processed. For large streaming imports, read chunk by chunk from the source instead of materializing all records in memory.

## 15. Batch Ordering and Foreign Key Relationships

When importing parent–child data, execution order determines whether FKs pass.

Example:

```text
customers
  └── orders
        └── order_items
```

If FKs are checked immediately on statement execution:

1. Insert `customers`.
2. Insert `orders` referencing `customers`.
3. Insert `order_items` referencing `orders`.

Running the `order_items` batch before `orders` exists will be rejected.

### 15.1. One Transaction, Ordered Batches

```java
conn.setAutoCommit(false);

try {
    batchInsertCustomers(conn, customers);
    batchInsertOrders(conn, orders);
    batchInsertOrderItems(conn, items);

    conn.commit();
} catch (SQLException | RuntimeException error) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
}
```

If the `order_items` batch fails, uncommitted `customers` and `orders` also roll back under the all-or-nothing transaction.

### 15.2. Deferred Constraints

Some DBMSs, including PostgreSQL with appropriately defined constraints, allow deferring FK checks until transaction end. However, not all constraints are deferrable, and deferring should not replace a clear write order unnecessarily.

With deferred constraints, a batch may finish without error while `COMMIT` later detects the invalid reference. Callers must handle commit errors as transaction failures.

### 15.3. Triggers and Batches

Triggers may fire per row or per statement depending on the DBMS. A large batch can invoke triggers many times, writing audit rows or updating other tables. When measuring performance, include trigger work and impacted indexes/constraints—not just batch transmission time.

## 16. Savepoints per Row or per Chunk?

Not every error should be skipped. Choose the right granularity.

| Approach | When suitable | Cost / trade-off |
| --- | --- | --- |
| No savepoints, roll back whole transaction | Batch is one business unit | Simple, atomic; one error cancels all |
| Savepoint per row | Rows are independent, data errors skippable | Many savepoint operations, less batch optimization |
| Savepoint per chunk | Large batch, only failing group needs rollback | Requires fallback to pinpoint failing rows |
| Transaction per chunk | Import may commit incrementally | Needs checkpoints/idempotency; not globally atomic |

### 16.1. Savepoints Only Make Sense Inside a Transaction

In JDBC, disable auto-commit before calling `setSavepoint()`. If the connection is in auto-commit mode, the driver may reject savepoint operations.

### 16.2. PostgreSQL Requires Rolling Back to a Savepoint After Error

If a statement fails inside a PostgreSQL transaction, the transaction enters an aborted state. `ROLLBACK TO SAVEPOINT` restores state back to the savepoint so work can continue, provided the error and connection are recoverable.

Never merely catch the Java exception and send the next SQL statement; the database will return `25P02` because the transaction is still in an error state.

### 16.3. Savepoints Do Not Commit Independently

`releaseSavepoint()` only frees the savepoint marker. It does not commit changes made after the savepoint. If the caller rolls back the whole transaction, previously "successful" rows are still undone.

### 16.4. Some Errors Cannot Be Skipped Safely

Connection drops, deadlocks, serialization failures, permission denials, syntax errors, and uncommittable transactions are not suitable for best-effort continuation. Roll back the transaction, classify the error, and retry the whole unit if appropriate.

## 17. DBMS Differences Affecting Batches and Errors

JDBC standardizes the Java API, not DBMS transaction and batch internals.

### 17.1. PostgreSQL

- An SQL error inside a transaction normally puts the transaction into an aborted state.
- Requires `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before continuing.
- Has `ON CONFLICT`, `RETURNING`, deferred constraints, and specific trigger types.
- PostgreSQL JDBC can rewrite batch inserts based on driver options; test update counts and error reporting on your exact version.
- `COPY` is a dedicated bulk loader that may outperform JDBC batches for very large imports.

### 17.2. MySQL/InnoDB

- Transactions and rollbacks depend on storage engine; InnoDB is transactional.
- Constraint errors in a batch can affect transactions depending on context/engine.
- Never extrapolate atomicity to non-transactional table engines.
- `INSERT ... ON DUPLICATE KEY UPDATE` has distinct semantics; verify update counts and driver behavior.
- `LOAD DATA` is an alternative bulk-load option outside JDBC batches.

### 17.3. SQL Server

- The JDBC driver executes batches within transactions per configuration and API usage.
- `SET XACT_ABORT ON` affects how errors abort transactions.
- `XACT_STATE()` indicates whether a transaction is committable or rollback-only in T-SQL blocks.
- `SqlBulkCopy` (.NET) is a dedicated bulk tool; the JDBC driver has its own bulk/batch APIs.
- Deadlocks normally require retrying the whole transaction after the DBMS aborts the victim.

### 17.4. Oracle Database

- JDBC supports batch updates and `BatchUpdateException`; drivers may report update counts in Oracle-specific ways.
- Oracle has batch DML and PL/SQL bulk features like `FORALL` and `SAVE EXCEPTIONS`.
- `SAVE EXCEPTIONS` collects per-element errors in certain PL/SQL bulk operations; it is not standard JDBC syntax.
- Understand Oracle transactions, savepoints, and driver behavior on batch errors.

### 17.5. SQLite

- SQLite has conflict resolution algorithms including `ABORT`, `FAIL`, `ROLLBACK`, `IGNORE`, and `REPLACE`.
- These differ in what portion of a statement's changes is kept or undone.
- SQLite JDBC wrappers may add driver-specific behaviors; test your exact driver version.
- Concurrent writes follow SQLite's locking model; long transactions hold locks and block other writers.

### 17.6. Summary Table

| DBMS | What to verify on batch error |
| --- | --- |
| PostgreSQL | Aborted transaction state, savepoints, deferred constraints, driver rewrite |
| MySQL/InnoDB | Storage engine, autocommit, duplicate handling, update counts |
| SQL Server | `XACT_ABORT`, `XACT_STATE`, transaction scope, driver behavior |
| Oracle | Batch error reporting, savepoints, PL/SQL bulk exceptions |
| SQLite | Conflict algorithm, transaction scope, driver wrapping |

**Never infer one universal rollback rule just because Java always throws `BatchUpdateException`.** Verify your running DBMS, driver, and configuration.

## 18. Bulk Loading Is Not Always JDBC Batching

For millions or tens of millions of rows, specialized bulk APIs can outperform repeated `addBatch()` loops.

| Mechanism | DBMS | Purpose |
| --- | --- | --- |
| JDBC `executeBatch()` | Many DBMSs | Batch DML from Java |
| PostgreSQL `COPY` | PostgreSQL | High-volume data loading |
| MySQL `LOAD DATA` | MySQL | Loading data from files |
| SQL Server bulk mechanisms | SQL Server | High-volume imports |
| Oracle SQL*Loader / direct path and PL/SQL bulk | Oracle | Bulk loading/processing |
| SQLite transaction + prepared statement | SQLite | Reduce transaction/prepare overhead on many rows |

Bulk loaders may follow different rules for triggers, constraints, logging, error files, and atomicity. Never disable constraints or triggers for speed without a post-load data validation plan.

## 19. Recording Partial Errors and Import Results

A solid import system should report:

- Total records received.
- Records committed.
- Records rejected.
- Failing record identifiers.
- Classifiable error codes.
- Completed chunks/checkpoints.
- Whether retries or manual data fixes are needed.

### 19.1. Do Not Store Errors and Commit Inconsistent Data

If persisting error rows in an `import_errors` table, define the transaction scope carefully:

- If a row was skipped via a savepoint, you can write the error into the results table in the active transaction and commit alongside valid rows.
- If the entire transaction rolls back, `import_errors` writes inside that same transaction also roll back.
- To log full-transaction failures durably, write after rollback or via an independent controlled observability channel.

### 19.2. Never Dump Sensitive Data Into Error Logs

A row may contain emails, phone numbers, payment details, or tokens. Error logs should capture correlation IDs, `SQLState`, constraint names, and needed field names; mask or encrypt data per policy.

### 19.3. Represent Partial Results Explicitly

Do not return a plain `success=true` when 900/1,000 rows succeeded and 100 were rejected. Use an explicit status like `COMPLETED_WITH_ERRORS` or a structured result containing `inserted`, `rejected`, `retryable`, and `chunkId` per API contract.

Never force clients to guess from internal JDBC update counts.

## 20. Testing Batches and Partial Errors

Test suites should run against a real test database with the exact production driver and version.

### 20.1. Testing All-or-Nothing

1. Prepare an empty table or fresh IDs.
2. Build a batch with two valid rows and one `UNIQUE`-violating row.
3. Catch `BatchUpdateException`.
4. Roll back the transaction.
5. Query the table and confirm zero rows from the batch committed.
6. Confirm pre-existing data remains intact.

### 20.2. Testing Best-Effort with Savepoints

1. Disable auto-commit.
2. Insert three rows, one violating `CHECK`.
3. Create a savepoint before each row.
4. Roll back only the failing row.
5. Commit.
6. Confirm the two valid rows exist, the invalid row is absent, and the import result reports the exact failing ID.

### 20.3. Testing Chunk Fallback

1. Build a chunk of multiple rows.
2. Place a duplicate row in the middle of the chunk.
3. Execute the batch.
4. On error, roll back to the chunk savepoint.
5. Re-execute row by row to isolate the error.
6. Confirm no records from the first batch attempt were duplicated.

### 20.4. Testing Driver and Autocommit

Run the same dataset in two modes:

- `autoCommit=true`.
- `autoCommit=false` with explicit commit/rollback.

Check which rows actually exist after failure. Never draw conclusions solely from logged update counts.

### 20.5. Testing Transaction Errors and Retries

Use two connections in a sandbox to trigger a deadlock or serialization conflict. Verify:

- `SQLState` is recognized.
- The entire transaction rolls back.
- Retry opens a fresh transaction.
- Idempotency keys prevent duplicate business effects.
- Retries are bounded and stop immediately on deterministic data errors.

### 20.6. Testing Lost Commit Responses

Simulate a connection drop around commit time if supported by your test harness. Verify the application uses idempotency keys or reconciliation queries to check the outcome instead of blindly re-submitting a non-idempotent operation.

## 21. Application Batch Design Checklist

1. Does the batch share one SQL structure using `PreparedStatement`?
2. Are all parameters rebound for every row?
3. Was batch size benchmarked on realistic data?
4. Do transaction boundaries match the business unit of work?
5. Is all-or-nothing or partial success required?
6. For partial success, are savepoints and error lists explicit?
7. Are only approved `SQLState`/error codes skipped?
8. Are `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, and `0` update counts distinguished?
9. Do you avoid inferring committed rows solely from `getUpdateCounts()`?
10. Are `BatchUpdateException` and `getNextException()` handled?
11. Are errors rolled back with rollback failures preserved as suppressed?
12. Is the connection pool protected from receiving aborted-transaction connections?
13. Is `25P02`/aborted transaction state handled per DBMS?
14. Are serialization/deadlock errors retried at full-transaction scope with bounds?
15. Are blind retries avoided for `CHECK`/`FK`/`NOT NULL`/permission errors?
16. Do repeatable imports/syncs have idempotency keys?
17. Are dropped commit responses handled?
18. Are generated keys and input/output mapping considered?
19. Is parent/child order preserved for foreign keys?
20. Are triggers, audits, indexes, and constraints factored into batch cost?
21. Is there a checkpoint/chunk strategy for large imports?
22. Have memory, latency, throughput, locks, and rollback duration been measured?
23. Were tests run on the exact production driver, DBMS, and version?
24. Is sensitive data protected in error logs?
25. Are partial results communicated clearly to callers?

## 22. Cleaning Up Practice Data

Once finished on a **dedicated sandbox database**, you can remove the sample schema:

```sql
DROP SCHEMA demo_batch_393 CASCADE;
```

`CASCADE` deletes dependent objects inside the schema. Only run this after confirming the schema was created solely for this lesson and holds no application or shared data.

## 23. Practice Exercises with Answers

Questions use `demo_batch_393.tickets` and Java JDBC as above unless a hypothetical scenario is stated.

### Exercise 1 — How Does a Batch Differ from a Transaction?

**Answer:** A batch groups multiple commands for more efficient sending/execution; a transaction defines commit/rollback boundaries. A batch may run inside one transaction, multiple transactions, or auto-commit depending on application design.

### Exercise 2 — PreparedStatement

Why use `PreparedStatement` when batching many tickets?

**Answer:** The same SQL structure is prepared once, values are bound separately, repeated parsing is reduced, and concatenating input into SQL injection is avoided.

### Exercise 3 — addBatch

Does `addBatch()` immediately send SQL to the database?

**Answer:** Normally it queues the parameter set/command in the JDBC batch; execution is triggered when calling `executeBatch()` or an equivalent API.

### Exercise 4 — What Does executeBatch Return?

**Answer:** An `int[]` of update counts, each element reflecting the driver-reported result for processed commands; it can contain row counts, `SUCCESS_NO_INFO`, or special sentinel values.

### Exercise 5 — SUCCESS_NO_INFO

What does `Statement.SUCCESS_NO_INFO` mean?

**Answer:** The command succeeded, but the driver cannot determine the exact affected row count.

### Exercise 6 — EXECUTE_FAILED

What does `Statement.EXECUTE_FAILED` mean?

**Answer:** The command was reported as failed in batch results; combine with exceptions and transaction status to determine whether data committed.

### Exercise 7 — BatchUpdateException

**Answer:** An `SQLException` providing batch update counts when an error occurs; drivers may stop or continue depending on capabilities and execution mode. Never assume the `counts` array always has full length.

### Exercise 8 — All-or-Nothing

Two rows are valid, the third is a duplicate. How do you ensure the entire batch rolls back?

**Answer:** Disable auto-commit, run the batch inside a transaction, commit only on success, and roll back the entire transaction on error.

### Exercise 9 — Auto-Commit

Can you assume `executeBatch()` under auto-commit is always atomic across every driver?

**Answer:** No. How drivers and databases execute and commit batches varies. For guaranteed all-or-nothing, use an explicit transaction.

### Exercise 10 — Savepoints

How do you skip one failing row while keeping valid rows inside a transaction?

**Answer:** Create a savepoint before each row, roll back to the savepoint when that row hits a skippable error, and then continue and commit the transaction if remaining conditions hold.

### Exercise 11 — Savepoint Release

Does `releaseSavepoint()` commit changes made after the savepoint?

**Answer:** No. It only releases the marker; the enclosing transaction still governs commit/rollback.

### Exercise 12 — PostgreSQL Aborted Transaction

After a unique error inside a PostgreSQL transaction, the application catches the exception and immediately runs the next `INSERT`. What happens?

**Answer:** PostgreSQL reports the transaction is aborted (`25P02`) until a full rollback or rollback to a pre-error savepoint.

### Exercise 13 — Skippable Errors

Should you catch every `SQLException` and continue a best-effort batch?

**Answer:** No. Continue only for business-approved data errors; connection, permission, syntax, deadlock, and transaction-state errors require handling at a broader scope.

### Exercise 14 — Chunks

Why consider chunking a 1-million-row import?

**Answer:** It reduces memory footprint, transaction/lock duration, and rollback scope while enabling checkpoints/retries. Chunk size must be benchmarked—there is no single magic number.

### Exercise 15 — Batch Counts and Commit

A batch returns 100 successful update counts. Can you conclude all 100 rows committed?

**Answer:** No. If the transaction later rolls back or commit fails, those changes may not persist. Verify commit or reconcile.

### Exercise 16 — Duplicate External Key

Ticket `EXT-002` already exists. What should happen on retry?

**Answer:** Follow policy: reject duplicate, return prior outcome via idempotency key, `ON CONFLICT DO NOTHING`, or `UPSERT`. Never silently ignore every duplicate.

### Exercise 17 — Retrying Deadlocks

PostgreSQL reports `40P01`. Retry only the last statement or the whole transaction?

**Answer:** Normally retry the whole transaction inside a fresh transaction, with bounded attempts/backoff and re-reading current state.

### Exercise 18 — Retrying CHECK Violations

PostgreSQL reports `23514` because `priority=9`. Does retrying the same data help?

**Answer:** No. Data must be corrected or rejected; retrying will never make `9` valid.

### Exercise 19 — Lost Connection After COMMIT

The application receives no `COMMIT` response. Did the database definitely roll back?

**Answer:** No. The commit may have succeeded while the reply was lost. Use idempotency keys/reconciliation to verify the outcome before retrying the business operation.

### Exercise 20 — Generated Keys

Does `getGeneratedKeys()` guarantee every driver returns keys in exact input order for a batch?

**Answer:** Never assume that. Support and mapping depend on driver/DBMS, especially when a batch hits conflicts, errors, or 0-row statements.

### Exercise 21 — Foreign Keys

When batch-importing `customers`, `orders`, and `order_items`, in what order should they run if FKs are checked immediately?

**Answer:** Insert parent tables first: `customers`, then `orders`, then `order_items`.

### Exercise 22 — Deferred FKs

If FKs are deferred, does a successful `executeBatch()` guarantee `COMMIT` succeeds?

**Answer:** No. Deferred constraints can still fail when `COMMIT` runs.

### Exercise 23 — Driver Rewrite

What can enabling a batch-insert rewrite option affect?

**Answer:** Throughput, SQL statement grouping, update counts, error granularity, and ability to pinpoint failing rows. Test on your exact driver/version.

### Exercise 24 — Triggers

Can batch-inserting 500 rows fire triggers multiple times?

**Answer:** Yes. Depending on trigger type and DBMS, triggers may fire per row or per statement; factor trigger work into batch performance.

### Exercise 25 — Oracle SAVE EXCEPTIONS

Is `SAVE EXCEPTIONS` a standard JDBC API across all DBMSs?

**Answer:** No. It is an Oracle PL/SQL bulk mechanism; standard JDBC uses `BatchUpdateException`/savepoints and driver-supported APIs.

### Exercise 26 — SQLite FAIL and ABORT

Do all SQLite conflict errors roll back the same scope as PostgreSQL?

**Answer:** No. SQLite has conflict algorithms such as `ABORT`, `FAIL`, `ROLLBACK`, and `IGNORE` with distinct scopes.

### Exercise 27 — Batch Size

Are 500 rows per chunk always better than 100?

**Answer:** No. Benchmark against payload size, driver, latency, indexes, triggers, resources, and workload.

### Exercise 28 — Is Best-Effort Suitable for Money Transfers?

A batch of 10 money transfers has one transfer with insufficient balance. Should the remaining 9 commit?

**Answer:** Depends on the business contract. If all 10 form one indivisible unit, roll back everything. If each transfer is independent, process per transaction/chunk with explicit idempotency and reconciliation.

### Exercise 29 — Logging Errors in the Same Transaction

The whole batch transaction rolls back. Do `import_errors` rows inserted in that same transaction survive?

**Answer:** No. They roll back with the transaction. To persist failure logs durably, write after rollback or use an intentional separate logging path.

### Exercise 30 — Designing a Safe Batch Import

List the key components of a repeatable 100,000-row import that tolerates per-row errors.

**Suggested answer:** Chunking; `PreparedStatement`; clear transaction boundaries; per-chunk or per-row savepoints as required; `SQLState` classification; rollback on non-skippable errors; idempotency keys / unique constraints; transactional checkpoints where appropriate; error logs free of sensitive data; bounded retries for transaction errors; measured batch sizes and testing on the real driver/DBMS.
