# Distinguishing Savepoints from True Nested Transactions

When a JDBC business operation consists of multiple SQL statements, we sometimes want to **keep what has already completed** if a secondary step fails. For example, an application creates a new task and tries to attach a label; if the label has no remaining quota, the task must still be created while the label assignment must be undone. JDBC has `Savepoint` to perform partial rollback within **an active transaction**.

However, `Savepoint` is not equivalent to a **true nested transaction**, and even less equivalent to an **independent transaction** that can commit regardless of the parent transaction. Confusing these three models causes subtle bugs: assuming an inner operation is already committed, assuming a child transaction has its own isolation level, or thinking an outer rollback does not affect inner data.

This lesson belongs to the **Advanced Transactions** chapter of the **JDBC** module. It uses the standard APIs `DataSource`, `Connection`, `PreparedStatement`, `Savepoint`, `commit()`, and `rollback()` to explain the exact scope of each operation.

After this lesson, you will be able to:

- Explain that `Savepoint` only marks a rollback position within a single transaction.
- Distinguish savepoints, hierarchical child transactions, and independent transactions.
- Write JDBC code that rolls back to a savepoint while still committing earlier valid changes.
- Understand responsibility boundaries when multiple methods participate in one transaction.
- Identify limitations regarding drivers, DBMSs, auto-commit, isolation, locks, and error handling.
- Test commit/rollback behavior in nested scenarios.

## 1. Reviewing JDBC Transaction Boundaries

A transaction groups operations that must be treated as a consistent unit: either all are committed, or uncommitted changes are rolled back. With JDBC, transaction boundaries are typically managed by a `Connection` object:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

void updateTwoRows(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement ps = connection.prepareStatement(
                    "UPDATE accounts SET balance = balance - ? "
                    + "WHERE id = ?")) {
                ps.setBigDecimal(1,
                        new java.math.BigDecimal("100.00"));
                ps.setLong(2, 10L);
                ps.executeUpdate();
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    "UPDATE accounts SET balance = balance + ? "
                    + "WHERE id = ?")) {
                ps.setBigDecimal(1,
                        new java.math.BigDecimal("100.00"));
                ps.setLong(2, 20L);
                ps.executeUpdate();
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
~~~

This illustrates the transaction mechanism; a real money transfer must also check affected row counts, available balance, concurrency control, duplicate-prevention identifiers, and reconciliation rules. Keeping all operations on **the same connection** and calling `commit` after all mandatory steps succeed is the main point.

By default, many JDBC connections start with `autoCommit = true`: each SQL statement is committed upon completion according to JDBC rules. To use `Savepoint` in a self-managed transaction, you must switch to `connection.setAutoCommit(false)` before executing the transaction's operations. Calling `setAutoCommit` to **change modes** in the middle of a transaction can cause the current transaction to be committed under the JDBC contract; therefore, do not arbitrarily change modes in inner methods.

## 2. What Is a Savepoint Actually?

A `Savepoint` is a **marker inside the current transaction**, allowing the application to discard changes after the marker while keeping changes before it.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as JDBC Transaction T1
    App->>DB: setAutoCommit(false)
    App->>DB: SQL A
    App->>DB: setSavepoint(S1)
    App->>DB: SQL B
    App->>DB: SQL C
    App->>DB: rollback(S1)
    Note over DB: Undo B, C; A remains uncommitted
    App->>DB: SQL D
    App->>DB: commit()
    Note over DB: Commit A and D
~~~

Standard JDBC syntax example:

~~~java
import java.sql.Connection;
import java.sql.Savepoint;

connection.setAutoCommit(false);

// SQL A has executed, not yet committed.
Savepoint checkpoint = connection.setSavepoint("before_optional_step");

// SQL B, C occur after checkpoint.
connection.rollback(checkpoint); // Undo the part after checkpoint.

// SQL D can still be executed.
// Only this statement ends the transaction with a commit:
connection.commit();
~~~

Core principles:

1. `setSavepoint()` or `setSavepoint(String name)` creates a rollback marker **on that exact connection**.
2. `rollback(savepoint)` undoes changes after the marker, per DBMS semantics; it **does not roll back the entire transaction**.
3. Changes before the savepoint remain **uncommitted changes** until `commit()` is called.
4. `releaseSavepoint(savepoint)` releases the marker; it **does not commit** data.
5. `commit()` commits the remaining changes of the entire transaction and invalidates the transaction's savepoints.
6. No-argument `rollback()` rolls back the **entire** transaction; changes before the savepoint are also discarded.
7. Savepoints **do not create a new connection**, do not provide a separate isolation level, and do not have independent commit authority.

Corresponding JDBC methods:

| API | Scope | Ends transaction? |
| --- | --- | --- |
| `Connection.setSavepoint()` | Creates an unnamed rollback marker | No |
| `Connection.setSavepoint("s1")` | Creates a named rollback marker | No |
| `Connection.rollback(Savepoint s)` | Undoes to marker in current transaction | No |
| `Connection.releaseSavepoint(Savepoint s)` | Releases marker (if supported) | No |
| `Connection.rollback()` | Undoes entire current transaction | Yes, in the sense of ending the current transaction |
| `Connection.commit()` | Commits all remaining changes | Yes |

**Common misconception:** rolling back to a savepoint does not mean data before the savepoint is safe and durable. If an error occurs later and the program calls `rollback()`, data before the savepoint is lost too.

## 3. True Nested Transactions: A Different Concept

A **true nested transaction** in a hierarchical model has a parent–child relationship between transactions. The child transaction has its own scope of work and can make a commit/rollback decision at the child level. However, **a child commit is usually only a provisional commit into the parent transaction's scope**: if the parent transaction rolls back, the child's results do not become durable.

This is a key characteristic distinguishing it from an independent transaction. Whether this model can be implemented depends on the DBMS and transaction manager layers; **standard JDBC has no API to directly open an independent child transaction like `Connection.beginNestedTransaction()`**.

Three models frequently conflated:

| Characteristic | Savepoint within one transaction | True hierarchical nested transaction | Independent / autonomous transaction |
| --- | --- | --- | --- |
| Purpose | Roll back a segment after a marker | Manage parent–child transaction scopes | A transaction with its own commit/rollback lifecycle |
| Starting inner scope | `setSavepoint` | Child begin mechanism provided by DBMS/framework | Start another transaction, usually via another connection |
| Separate child-level commit? | **No** | May have a "child commit" step in the model, but still depends on parent commit | **Yes**, commits independently |
| Parent rolls back after child "succeeds" | Discards child's changes too | Usually discards provisionally committed child changes too | Does not undo already-committed independent transaction |
| Separate isolation/connection | No, uses same transaction/connection | Depends on DBMS mechanism; not independent by default | Has separate transaction boundary, usually separate connection |
| Direct support in standard JDBC | `Savepoint` | No general API | Self-manage another connection/transaction; "autonomous" may be a DBMS-specific feature |
| DBMS dependency | Driver and `supportsSavepoints()` | Very high | Depends on connection pool, architecture, and DBMS |

To see the difference between a "child commit" and an independent commit, consider two sequences:

~~~text
Hierarchical nested model (conceptual):
BEGIN parent
  A
  BEGIN child
    B
  COMMIT child       -- B is accepted into parent scope
ROLLBACK parent      -- Both A and B are undone

Independent transaction model:
BEGIN outer (connection 1)
  A
  BEGIN inner (connection 2)
    B
  COMMIT inner       -- B is committed independently
ROLLBACK outer       -- A is undone; B may still exist
~~~

These two sequences are **conceptual models**, not portable SQL syntax you can run verbatim on every DBMS. Even DBMSs that support multiple `BEGIN TRANSACTION` statements do not necessarily provide rollback/commit hierarchies like a true nested model.

### Is a Savepoint a Child Transaction?

Some documentation and frameworks call creating a savepoint a **nested transaction** in the sense of *nested scopes of work that can roll back separately*. That terminology is useful for application orchestration, but physically in JDBC:

- There is no separate transaction ID or connection for the inner step.
- There is no `commit(savepoint)`.
- `releaseSavepoint` does not make inner changes durable.
- An outer rollback can erase changes both before and after the marker.

Therefore, when encountering a "nested transaction" requirement, ask **what semantics are actually needed**: partial rollback only, an inner scope with provisional commit in a hierarchical model, or committing independently of the outer transaction?

## 4. Practical Example: Saving a Task and Attaching an Optional Label

Suppose an application has two requirements:

- **Mandatory:** create a new task in the `tasks` table.
- **Optional:** attach a label and deduct one unit of label quota. If no quota remains, skip attaching the label but **still save the task**.

If the label is inserted but quota cannot be deducted, we do not want to leave behind an invalid label assignment row. This fits `Savepoint`: keep creating the task, and undo **all steps after the savepoint** when the optional part does not meet the condition.

### 4.1. Example Schema

~~~sql
CREATE TABLE tasks (
    task_id BIGINT PRIMARY KEY,
    title VARCHAR(120) NOT NULL
);

CREATE TABLE label_quotas (
    label VARCHAR(40) PRIMARY KEY,
    remaining INT NOT NULL CHECK (remaining >= 0)
);

CREATE TABLE task_labels (
    task_id BIGINT NOT NULL REFERENCES tasks(task_id),
    label VARCHAR(40) NOT NULL,
    PRIMARY KEY (task_id, label)
);
~~~

Sample quota data:

~~~sql
INSERT INTO label_quotas (label, remaining)
VALUES ('urgent', 0), ('routine', 5);
~~~

The illustrative schema syntax uses common types and constraints. Actual runtime behavior must be tested against the DBMS and driver in use. An `UPDATE` with `remaining > 0` lets the quota-decrement operation check the condition directly in the database.

### 4.2. Implementation Using Standard JDBC

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Savepoint;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TaskService {
    private final DataSource dataSource;

    public TaskService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    /**
     * Create a task; attach label only if quota remains.
     *
     * @return true if the label was attached; false if not attached
     *         (no label provided or no quota remaining).
     */
    public boolean createTask(
            long taskId,
            String title,
            String optionalLabel) throws SQLException {

        Objects.requireNonNull(title, "title");

        // Method owns the connection and transaction boundaries.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Mandatory step: occurs only once.
                try (PreparedStatement ps = connection.prepareStatement(
                        "INSERT INTO tasks (task_id, title) VALUES (?, ?)")) {
                    ps.setLong(1, taskId);
                    ps.setString(2, title);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Insert task did not update one row");
                    }
                }

                boolean labelAssigned = false;

                if (optionalLabel != null) {
                    // Marker placed AFTER the mandatory operation.
                    Savepoint beforeLabel =
                            connection.setSavepoint("before_label");

                    // Optional step 1: attach label.
                    try (PreparedStatement ps = connection.prepareStatement(
                            "INSERT INTO task_labels (task_id, label) "
                            + "VALUES (?, ?)")) {
                        ps.setLong(1, taskId);
                        ps.setString(2, optionalLabel);

                        if (ps.executeUpdate() != 1) {
                            throw new SQLException(
                                    "Insert label did not update one row");
                        }
                    }

                    // Optional step 2: decrement quota if available.
                    int quotaRows;
                    try (PreparedStatement ps = connection.prepareStatement(
                            "UPDATE label_quotas "
                            + "SET remaining = remaining - 1 "
                            + "WHERE label = ? AND remaining > 0")) {
                        ps.setString(1, optionalLabel);
                        quotaRows = ps.executeUpdate();
                    }

                    if (quotaRows == 0) {
                        // Label attached above is discarded.
                        // Task created BEFORE the savepoint still exists
                        // inside the transaction (uncommitted).
                        connection.rollback(beforeLabel);
                    } else if (quotaRows == 1) {
                        labelAssigned = true;
                    } else {
                        // Quota label contract is PRIMARY KEY;
                        // > 1 row is abnormal.
                        throw new SQLException(
                                "Quota updated an unexpected number of rows");
                    }

                    // No need for releaseSavepoint in this example:
                    // commit below will end the transaction
                    // and invalidate its savepoints.
                }

                connection.commit();
                return labelAssigned;

            } catch (SQLException | RuntimeException failure) {
                // Any unexpected error cancels the task as well.
                // Only quotaRows == 0 is the business branch
                // that allows partial rollback.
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
~~~

This code has a single transaction boundary: `TaskService.createTask` opens a connection from `DataSource`, disables auto-commit, and decides commit/rollback. Both optional SQL statements **use the same connection**, so they participate in the same transaction. `try-with-resources` ensures closing the `PreparedStatement`s and `Connection` when exiting scope.

**Why not catch every `SQLException` in the label step and proceed to commit?** Because connection failures, timeouts, constraint violations, or unclassified SQL errors can leave the transaction state unfit to continue. Only **`quotaRows == 0`**, a well-defined business outcome, is permitted to roll back partially; other SQL errors propagate outward after attempting to roll back the entire transaction.

In practice, if an `SQLException` is classified as a recoverable optional error, the application must rely on the specific DBMS error type and roll back to the savepoint before executing further SQL. Avoid `catch (SQLException) { /* ignore */ }`.

### 4.3. Data Path

Assume initially:

- `tasks` does not yet contain `task_id = 501`.
- `label_quotas` contains `('urgent', 0)` and `('routine', 5)`.

Expected results:

| Call | What happens after savepoint | After `commit()` |
| --- | --- | --- |
| `createTask(501, "Review PR", "urgent")` | Insert label then `UPDATE` returns 0; roll back to savepoint | Task 501 exists, no `urgent` label, returns `false` |
| `createTask(502, "Clean build", "routine")` | Insert label, decrement quota from 5 to 4 | Task 502 and `routine` label both exist, returns `true` |
| `createTask(503, "Plan sprint", null)` | Skip entire label step | Task 503 exists, returns `false` |
| Create task with duplicate `task_id` | `INSERT tasks` throws constraint error | Full rollback; nothing committed |
| Label insert hits unclassified SQL error | Throws `SQLException` | Attempts full rollback; task not committed |

You should not verify results solely by the `true/false` return value. Integration tests must **read back all three tables** to guarantee quota balances and label links are consistent.

### 4.4. Limitations to Understand from the Example

- Committing the **entire transaction** happens only once at the end. The branch that rolls back to the savepoint does not commit the task itself.
- If `connection.commit()` fails, the final commit state may be unknown; a best-effort `rollback()` **does not prove** the transaction was not committed. Business-level verification/idempotency is required before retrying.
- If `connection.rollback()` fails, the connection state is untrustworthy; let the connection management layer handle it, avoiding `setAutoCommit(true)` while the transaction is uncertain because switching modes can trigger a commit.
- Because the method **owns the connection** from start to finish, it does not try to restore auto-commit on a caller-owned connection. When using a connection pool, configure and test state reset when connections return to the pool.
- Many DBMSs execute conditional `UPDATE`s using locking; actual outcomes under concurrent load depend on isolation and the DBMS. Concurrency testing must be included in the integration test plan.

## 5. When an Inner Method Wants to "Open Its Own Transaction"

A common mistake is for each repository method to call `setAutoCommit(false)` and then `commit()`, even when invoked inside a larger business operation. Consider the flow:

~~~text
OrderService.placeOrder()
  ├─ OrderRepository.insert()
  ├─ InventoryRepository.reserve()
  └─ AuditRepository.write()
~~~

If each repository opens a different connection and commits separately, the changes are no longer guaranteed to be atomic with each other. If the methods **share one connection** but an inner method commits on its own, it can end the caller's entire transaction prematurely.

A clear separation of responsibilities:

~~~java
// Service layer owns the transaction.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        orderRepository.insert(connection, order);
        inventoryRepository.reserve(connection, order);
        auditRepository.write(connection, order);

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
~~~

In the example above, the repository methods accept an existing `Connection` and do **not** call `commit()`, `rollback()`, `setAutoCommit()`, or `close()`. They only prepare/execute SQL statements and close the statements/result sets they own. If a secondary operation needs independent rollback, **the transaction-owning layer** creates the savepoint, decides exception handling, and rolls back to the marker.

This rule can be encapsulated in an internal transaction manager, but the contract must be transparent: is the inner method joining the current transaction or creating another physical transaction? Simply naming a method `runNested` is not enough to know its behavior.

## 6. Comparing with an Independent Transaction on Another Connection

Suppose business rules require recording an operational event even when the main transaction fails. One approach is to create another transaction using a separate connection:

~~~java
// Illustrative; these methods must manage their own
// connection, commit, rollback, and errors.
mainTransactionConnection.setAutoCommit(false);
try {
    // ... main operations, uncommitted

    auditService.writeUsingSeparateConnection(auditEvent);
    // Audit may already have committed on the second connection.

    mainTransactionConnection.rollback();
    // Rolling back here does not undo the already-committed audit.
} finally {
    // Clean up main transaction according to caller's contract.
}
~~~

**The snippet above only describes the relationship between two connections**, not a complete code template to copy into production. Creating and committing the audit transaction must also handle exceptions, rollback, and closing its own connection. In particular, do not let the audit transaction depend on an uncommitted row from the main transaction: it may not see that row or may block on a lock.

If a framework offers a mode like `REQUIRES_NEW`, it typically suspends the running transaction scope and opens a new physical transaction; the exact mechanism depends on the transaction manager and data source. Conversely, a mode named `NESTED` in some JDBC transaction managers is commonly implemented using a **savepoint on the same transaction**. Therefore:

- `NESTED` does not mean "child commit is durable even if parent rolls back."
- `REQUIRES_NEW` does not guarantee atomicity between the two transactions.
- Splitting connections can increase pool demand, cause lock waits, and introduce isolation issues.
- If atomicity across multiple data sources is required, consider distributed transaction mechanisms or application designs such as outbox/saga depending on your goal; savepoints do not solve that problem.

Do not use an independent transaction merely to "save" an optional SQL statement inside the same business operation when it actually needs to roll back with the parent. In that case, a savepoint is the more appropriate mechanism.

## 7. Practical Models in Various DBMSs

SQL DBMSs do not provide the exact same semantics for "nested transactions." Check the specific mechanism before writing code based on a feature name.

| DBMS / Model | What to remember |
| --- | --- |
| **PostgreSQL** | Supports `SAVEPOINT`, `ROLLBACK TO SAVEPOINT`, and `RELEASE SAVEPOINT`. `BEGIN` inside an existing transaction does not open an independent nested physical transaction. When an SQL statement causes an error, the transaction may enter an aborted state; rolling back to a savepoint created **before the error** is the proper recovery method. |
| **MySQL (InnoDB)** | Supports savepoints inside a transaction; starting a new transaction when one is already open can end/commit the current transaction under MySQL's SQL rules. Certain DDL statements cause an implicit commit, defeating savepoints in those scenarios. |
| **SQL Server** | Allows multiple `BEGIN TRANSACTION` statements and tracks nesting depth via `@@TRANCOUNT`, but an inner `COMMIT` does not make changes independently durable; `ROLLBACK TRANSACTION` without specifying a savepoint name can roll back the whole transaction. `SAVE TRANSACTION` is used for partial rollback. |
| **Oracle Database** | Has savepoints; the `AUTONOMOUS_TRANSACTION` mechanism is an independent transaction specific to Oracle, **not** a JDBC savepoint or parent-dependent nested commit. |

This table provides orientation only. Details of DDL, savepoint support levels, post-error rollback, locking, and SQLState accuracy still depend on DBMS version, storage engine, driver, and configuration. If you switch databases, do not assume all error-recovery logic remains compatible.

### Checking Support Before Relying on Savepoints

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import javax.sql.DataSource;

try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    if (!metadata.supportsSavepoints()) {
        throw new UnsupportedOperationException(
                "JDBC driver does not support savepoints");
    }
}
~~~

`supportsSavepoints()` is a capability check advertised by the driver, not a substitute for integration testing. There are additional restrictions regarding statements, tables, DDL, or storage engines that metadata does not fully describe. Some drivers/DBMSs may not support `releaseSavepoint` as expected; if only partial rollback is needed, letting `commit` or full `rollback` end the transaction is usually sufficient to invalidate markers.

## 8. Common Misunderstandings

### 8.1. Confusing `releaseSavepoint` with `commit`

~~~java
connection.setAutoCommit(false);

Savepoint sp = connection.setSavepoint();
insertRow(connection);

connection.releaseSavepoint(sp);

// This statement can still undo insertRow:
connection.rollback();
~~~

`releaseSavepoint` only makes the marker no longer usable. It does not change the uncommitted status of `insertRow`.

### 8.2. Creating a Savepoint While Auto-Commit Is Enabled

~~~java
// Wrong for using savepoints in a self-managed transaction:
connection.setAutoCommit(true);
Savepoint sp = connection.setSavepoint(); // May throw SQLException.
~~~

JDBC does not allow creating savepoints in auto-commit mode as an application-managed transaction. Set `autoCommit(false)` **before** the operations that belong to the same transaction; avoid toggling modes while a business operation is unfinished.

### 8.3. Using One Connection to Create Independent Physical Transactions

~~~text
Connection C:
  BEGIN / setAutoCommit(false)
  SQL A
  SAVEPOINT S
  SQL B
  RELEASE S
  COMMIT
~~~

Everything still belongs to **one physical transaction**. You cannot turn `S` into an independent transaction simply by giving it a different name. If an independent commit is needed, a different transaction structure is required and its atomicity/isolation consequences must be accepted.

### 8.4. Assuming Rolling Back to a Savepoint Always Releases All Locks

DBMSs handle locks and resources after a savepoint rollback differently. Some locks acquired after the savepoint may be released, but there is no universal guarantee that every lock/resource is immediately freed or that the transaction stops blocking other sessions. Test blocking/deadlocks with your actual DBMS; the transaction stays open until full commit/rollback.

### 8.5. Holding Onto `Savepoint` Objects Too Long

A `Savepoint` is valid only in the transaction/connection that created it. After `commit()`, full `rollback()`, or when invalidated, calling `rollback(sp)` typically causes an `SQLException`. Rolling back to an earlier marker may invalidate markers created after it. Do not store `Savepoint` in a cache, shared field, or pass it to another thread for delayed processing.

### 8.6. Believing Savepoints Can Undo All External Effects

Savepoints only control effects **managed by the DBMS inside a supported transaction**. They do not undo sent emails, HTTP requests made, messages processed by consumers, files written externally, or operations in other independent transactions. Even inside the database, certain DDL, sequences, and specialized operations may not roll back like regular DML.

To coordinate the database with external systems, appropriate strategies are needed such as transactional outbox, idempotent queues, or compensation. Do not put external actions between two savepoints and assume `rollback(sp)` will rewind the outside world.

### 8.7. Swallowing Errors and Committing When the Transaction Is Invalid

~~~java
try {
    optionalSql(connection);
} catch (SQLException ignored) {
    // Dangerous: the transaction may no longer be able to proceed.
}
connection.commit();
~~~

Instead, know **which errors** are recoverable, which savepoints remain valid, and whether the DBMS requires rolling back to a pre-error marker. When unsure, roll back the entire transaction and propagate the error to the caller. In PostgreSQL, continuing to execute SQL in a transaction marked aborted after an error without rolling back to a savepoint will cause subsequent statements to fail as well.

### 8.8. Mixing the Caller's Transaction with the Callee's Transaction

A method passed a shared `Connection` must not silently `commit`, fully `rollback`, or `close` that connection. Doing so breaks the caller's transaction boundary. If an optional section is needed, the caller creates a savepoint; if a truly separate transaction is required, another layer must be responsible for opening a connection and managing consistency.

## 9. Designing Error and Testing Strategies

When using savepoints, first identify which errors are allowed to **preserve the outer transaction**:

| Scenario | Usually appropriate approach | Why |
| --- | --- | --- |
| Optional step rejected by known rule | `rollback(savepoint)`, continue and `commit` valid part | The rest of the business operation stays consistent |
| A mandatory step fails | Full `rollback()` | Results missing a mandatory step are not allowed |
| Optional step's SQL fails with unclassified error | Full `rollback()`, report error | State may be unsafe to continue |
| Classified DB error and driver allows recovery via savepoint | `rollback(savepoint)` then continue per policy | Undoes failed SQL and post-marker changes before continuing |
| Lost connection or unknown commit outcome | Mark outcome uncertain, re-check state | Blind retry can write duplicates |
| Audit record must exist even if main transaction rolls back | Independent transaction, outbox, or appropriate model | Savepoints do not provide independent commits |

### Suggested Integration Test Suite

1. **No savepoint:** an error in a mandatory step causes all DML to roll back.
2. **Partial rollback:** insert A, set `S1`, insert B, rollback `S1`, insert C, commit; only A and C exist.
3. **Full rollback after partial rollback:** insert A, set `S1`, insert B, rollback `S1`, full rollback; neither A nor B remains.
4. **Multiple savepoints:** set `S1` then `S2`, rollback `S1`; verify DML outcome and that `S2` cannot be used per DBMS.
5. **Release does not commit:** set `S1`, insert B, release `S1`, full rollback; B is still undone.
6. **Other transactions do not see uncommitted data:** use two connections with appropriate isolation, check visibility before and after `commit` (results depend on isolation level).
7. **Simulate SQL error:** trigger an error in the optional step after a savepoint, test `rollback(sp)` and continuing with the specific DBMS.
8. **Connection pooling:** return connection after commit/rollback, borrow again, verify auto-commit/isolation were reset per pool config.
9. **Concurrency:** two requests updating quota simultaneously; verify quota does not go negative and no label is created without granted quota.
10. **Commit uncertainty:** simulate lost connection at commit time (if test tooling permits); verify inspection/idempotency mechanism instead of unconditional re-insertion.

Some tests should use a **real database with the production driver**, because in-memory fakes or mock `Connection`s struggle to simulate aborted transaction states, DDL implicit commits, deadlocks, and locking behavior.

## 10. Case Study Exercises

### Case 1: Roll Back Only the Optional Step

Transaction T executes:

~~~text
BEGIN T
  INSERT order A
  SAVEPOINT S
  INSERT optional_tag B
  ROLLBACK TO S
  INSERT order_line C
COMMIT T
~~~

**Question:** After commit, do A, B, and C exist?

**Hint:** A and C are committed; B is undone. A was not committed at the moment of rolling back to S; A is only committed at the end of the transaction.

### Case 2: Parent Rolls Back After "Child Commit"

A framework lets you run inner work using a savepoint, and the team refers to the inner work succeeding as a "child commit." Later the caller rolls back the outer transaction.

**Question:** Does the data written by the inner work remain in the DB?

**Hint:** No, if all of it shares the same JDBC transaction and only uses a savepoint. Only the outer transaction's commit makes those changes durable.

### Case 3: Audit Must Survive Rollback

The system wants to record an audit entry for a failed payment attempt, even when the balance-updating transaction rolls back.

**Question:** Why does a savepoint not satisfy this? What must you decide when separating the audit into another connection?

**Hint:** A savepoint cannot commit independently; you need an independent transaction or an appropriate event-recording architecture. You must consider visibility, locks, reliability if the audit fails, idempotency, and consistency across systems.

### Case 4: SQL Error After a Savepoint

~~~text
BEGIN
  INSERT task
  SAVEPOINT S
  INSERT task_label -- constraint error
  UPDATE label_quotas ...
  COMMIT
~~~

**Question:** Should you simply catch the exception and continue running `UPDATE`?

**Hint:** No. You must classify the error and roll back to the savepoint if it is a recoverable error. In PostgreSQL, after an SQL error the transaction must roll back to a valid savepoint before continuing; unclassified errors should trigger a full rollback.

### Case 5: Organizing Responsibilities Across Repositories

A `PaymentService` calls `DebitRepository` and `CreditRepository`. Both repositories receive a `Connection` from the service, yet each repository calls `commit()` upon completion.

**Question:** What is the risk and how should the contract be fixed?

**Hint:** Calling `commit()` inside a repository can commit the service's transaction before the remaining work finishes. The service should own the transaction boundary; repositories should only operate on the passed-in connection and never close or commit it.

---

### Short Checklist Before Applying to a System

- [ ] I have clearly identified which business steps are **mandatory** and which can roll back separately.
- [ ] All SQL statements needing the same transaction use **one connection**.
- [ ] `setAutoCommit(false)` is called before executing the transaction.
- [ ] Savepoints are created **before the optional part that may need to be undone**.
- [ ] I know exactly which errors allow partial rollback and which require full rollback.
- [ ] I do not treat `releaseSavepoint` or a savepoint-based "child commit" as a durable commit.
- [ ] I have checked `supportsSavepoints()` and tested on the exact DBMS/driver.
- [ ] I have considered DDL effects, locks, isolation, rollback failures, and uncertain commit outcomes.
- [ ] If an independent transaction is needed, I have clearly designed the connection boundary and consequences when the parent rolls back.

**Principle to remember:** `Savepoint` is a tool for *partial rollback of a single JDBC transaction*. A true nested transaction is a *parent–child* model with semantics implemented by the DBMS; a "child commit" in a hierarchical model can still be rolled back by the parent. An independent transaction is a different physical transaction with its own commit boundary. Choose the mechanism based on business requirements for **error recovery, atomicity, and data durability**, not merely on the label "nested."
