# Evaluating the Impact of DDL and Special Operations on Transaction Boundaries

## Learning Objectives

When working with **JDBC**, Java applications commonly use a `DataSource` to acquire a `Connection`, disable `autoCommit`, and call `commit()` or `rollback()` to control a group of SQL statements. This works well for ordinary data modifications on tables and storage engines that support transactions. However, **not every statement sent over the same `Connection` can always be rolled back in the same way**.

Statements that modify database structure (**DDL**), bulk cleanup like `TRUNCATE`, lock management, session attribute changes, stored procedures, transaction control statements, and operations on non-transactional objects can alter or break out of the transaction boundary the application thinks it established. Exact behavior depends on the **DBMS, version, storage engine, statement type, and sometimes even the JDBC driver**.

After this lesson in the **Advanced Transactions** chapter, you will be able to:

- Distinguish **JDBC-managed transactions** from the actual transactional capability of individual SQL statements.
- Explain **implicit commits**, commands prohibited inside transactions, and unrollbackable effects.
- Assess the impact of `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, locking statements, session settings, stored procedures, and batches mixing DDL.
- Write safe tests to verify assumptions about `rollback()` using `PreparedStatement` and `ResultSet`.
- Design clear boundaries between **schema migrations** and **business transactions**, reducing the risk of partially persisted data.

## 1. The Boundary the Application Wants vs. the Actual Boundary

Suppose a service handles order placement:

1. Deduct inventory.
2. Insert the order record.
3. Call `commit()` if both steps succeed; otherwise call `rollback()`.

With transaction-supporting tables, both DML statements run on **the same connection**, creating a business unit that commits or rolls back together. However, if a **DDL** statement is inserted between the two steps, some DBMSs **automatically commit the changes performed prior to the DDL**, even while `connection.getAutoCommit()` still returns `false`.

```mermaid
sequenceDiagram
    participant App as JDBC Application
    participant DB as Database
    App->>DB: setAutoCommit(false)
    App->>DB: UPDATE inventory
    App->>DB: ALTER TABLE ...
    Note over DB: DBMS may implicitly COMMIT before/after DDL
    App->>DB: INSERT order (error)
    App->>DB: ROLLBACK
    Note over App,DB: Depending on DBMS, UPDATE before DDL may already be committed
```

**Core point:** Java code may show a single `try` scope, yet the actual commit boundary is determined by **SQL and DBMS semantics**. `setAutoCommit(false)` is not a promise that every operation on that connection lies inside a reversible transaction.

## 2. Terms to Distinguish

| Concept | Meaning | Why does it matter? |
| --- | --- | --- |
| **DML** (*Data Manipulation Language*) | Data-modifying statements like `INSERT`, `UPDATE`, `DELETE` | Usually rollbackable when table/engine supports transactions |
| **DDL** (*Data Definition Language*) | Structure-creating, altering, dropping statements like `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` | May implicitly commit, join the transaction, or be restricted depending on DBMS |
| **TCL** (*Transaction Control Language*) | `COMMIT`, `ROLLBACK`, `SAVEPOINT`, and related statements | Directly changes transaction boundaries or state |
| **Implicit commit** | DBMS automatically ends a transaction with a commit due to a specific operation | Changes **before** that operation may already be durable even though Java never called `commit()` |
| **Transactional DDL** | DDL that can execute and roll back inside a transaction within DBMS-supported scope | `ROLLBACK` can revert both schema and data changes, though not automatically for every DDL |
| **Nontransactional side effect** | Effect outside the controlled transaction | `rollback()` cannot reverse all expected effects |
| **Session state** | Attributes tied to a connection/session, such as active schema or specific settings | May persist across transactions and affect the next connection borrow |

Do not deduce rollback capability solely from command category names. For instance, `TRUNCATE` has different transactional behavior across DBMSs; in one system it is handled as DDL with an implicit commit, while in another it can roll back inside a transaction.

### Three Types of Impact to Check

1. **Auto-commit (implicit):** the statement ends the active transaction, usually before or after executing the operation. Committed changes cannot be undone by a later rollback.
2. **Rejected inside transaction:** the DBMS returns an error because the statement is disallowed inside a transaction block or a particular mode. Whether the prior transaction can keep being used also depends on the DBMS.
3. **Effects outside rollback scope:** the statement runs, but one or more of its effects are not rolled back even when `ROLLBACK` is confirmed.

The second case is **not synonymous** with an implicit commit. A rejected command may leave the transaction intact, put the transaction into an error state forcing rollback, or behave otherwise. Check specifically; never lump every DDL error together as "already committed."

## 3. Evaluating Common DDL Statements

The following examples describe **typical** behaviors, not a uniform contract across all DBMS versions.

| Command or operation type | Risk to question | What to verify |
| --- | --- | --- |
| `CREATE TABLE` | Does it implicitly commit? Can the created table be rolled back? | DBMS DDL transaction docs and table type |
| `ALTER TABLE` | Does it commit the current transaction, hold long schema locks, or require a special DDL mechanism? | ALTER type, online/offline algorithm, DBMS version |
| `DROP TABLE` | Loses structure and data; can it roll back? | DBMS and transactional DDL capability |
| `CREATE INDEX` / `DROP INDEX` | Is it restricted inside transactions, especially concurrent/online modes? | Exact syntax, version, and transaction state |
| `TRUNCATE TABLE` | Implicit commit or rollbackable? Does it reset identity/sequence? | DBMS `TRUNCATE` semantics |
| `CREATE DATABASE` / database admin ops | Does it require running outside a transaction block? | Admin command documentation |
| DDL on temporary tables | Can creating/dropping temp tables roll back? Session or transaction lifetime? | Temporary table kind and DBMS |

### 3.1. Examples of Differences Across DBMSs

- **MySQL with transaction-supporting tables like InnoDB:** many common DDL statements such as `CREATE TABLE`, `ALTER TABLE`, or `DROP TABLE` cause an **implicit commit**. Some variants like `CREATE TEMPORARY TABLE` have exceptions regarding implicit commits, yet creating temporary tables is not automatically rollbackable because of that. Consult documentation for the exact command and version.
- **Oracle Database:** ordinary DDL performs implicit commits around the operation. Notably, a commit **before executing the DDL** can confirm prior DML changes even if the DDL itself subsequently fails. Do not assume after a DDL error and `ROLLBACK` that all earlier DML was canceled.
- **PostgreSQL:** most ordinary DDL can participate in a transaction and roll back along with data. However, some commands are prohibited inside a transaction block, such as `CREATE DATABASE`; `CREATE INDEX CONCURRENTLY` likewise cannot run inside a normal transaction block. Do not apply the conclusion "all DDL rolls back" across the whole system.
- **Other DBMSs such as SQL Server:** many schema changes can participate in transactions, yet administrative commands or special variants still have restrictions. Verify each command rather than inferring from the "DDL" label.

**Technical evaluation must match the actual configuration.** Even within the same DBMS family, online schema change features, storage engines, object types, extensions, and versions can change how commands are allowed to execute or roll back.

### 3.2. Failed DDL Does Not Prove the Transaction Remained Intact

Consider this scenario:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

-- A DDL command runs next on the same session:
ALTER TABLE accounts ADD COLUMN note VARCHAR(50);

-- Then the application encounters an error and sends:
ROLLBACK;
```

If the DBMS **implicitly commits before DDL**, the balance update may already be confirmed before the `ALTER` even starts. Even if `ALTER` throws an error due to a column name conflict or schema restriction, that **does not automatically revert** the earlier change.

With a DBMS supporting **transactional DDL** for this specific `ALTER`, `ROLLBACK` can cancel both `UPDATE` and `ALTER`. Both outcomes are valid in different environments; you must know which outcome your system produces.

## 4. Special Operations That Easily Break Assumptions

### 4.1. `TRUNCATE` Is Not Always Equivalent to `DELETE`

`DELETE FROM audit_log` and `TRUNCATE TABLE audit_log` may both empty a table, but they differ in transaction semantics, triggers, identity/sequence reset, permissions, and locks depending on the DBMS.

- Some systems treat `TRUNCATE` as a DDL operation with an implicit commit.
- Some systems allow rolling back `TRUNCATE` inside a transaction.
- Effects on identity/sequences and related features must be checked per DBMS.

Therefore, **do not replace `DELETE` with `TRUNCATE` purely for performance** inside a business operation requiring rollback. Verify functionality and transaction boundaries first.

### 4.2. Row Locks and Table Locks

`SELECT ... FOR UPDATE` can place row locks (on DBMSs supporting this syntax). If using a connection in auto-commit mode, the transaction may finish as soon as the statement completes, so the lock is no longer held across subsequent operations.

```sql
-- Conceptual example: use manual transaction when locks must be held
SELECT balance
FROM accounts
WHERE id = ?
FOR UPDATE;

UPDATE accounts
SET balance = ?
WHERE id = ?;
```

To rely on locks throughout a business flow, you must use **the same connection**, appropriate transaction boundaries, and check DBMS isolation and locking traits.

**Explicit table-locking** commands like `LOCK TABLES` (on DBMSs supporting them) have different semantics from `SELECT ... FOR UPDATE`. For example, in MySQL, `LOCK TABLES` can implicitly commit the current transaction. Do not swap lock types arbitrarily to "increase safety."

### 4.3. Changing Transaction Mode via SQL or JDBC API

`Connection.setAutoCommit(false)` is the JDBC API to switch to manual transaction control. Specifically:

- `commit()` and `rollback()` end the transaction per DBMS semantics, but **do not automatically re-enable** `autoCommit=true`.
- Switching `setAutoCommit(true)` from `false` while a transaction is active can **commit the active transaction**. End the transaction safely before changing modes.
- Sending raw SQL like `SET autocommit = 1`, `BEGIN`, `START TRANSACTION`, or `COMMIT` directly has DBMS-dependent behavior and can desynchronize actual state from the transaction management layer's assumptions.
- Calling `Connection.setTransactionIsolation(...)` while a transaction is active has **implementation-dependent** results under JDBC. Configure isolation before running transaction SQL and per driver docs.
- `SAVEPOINT` is only a rollback marker **inside a living transaction**; if an earlier command caused an implicit commit, savepoints can no longer recover earlier steps.

Let **a single layer own transaction boundaries**. Never allow lower-level repositories to arbitrarily call `commit()`, `rollback()`, alter `autoCommit`, or issue transaction-control SQL while the service layer is orchestrating.

### 4.4. Session, Schema, and Connection Attribute Changes

Some commands do not alter business data but change **session state**, such as the current schema, time zone, SQL mode, or vendor-specific variables. This state may **not share the same lifecycle** as rolled-back data.

Examples:

- Switching the default schema/catalog via `Connection.setSchema(...)`, `setCatalog(...)`, or DBMS-specific syntax.
- Changing session-level variables or settings via `SET ...`.
- Enabling/disabling checks, triggers, or constraints in DBMS-specific ways.

Such effects can survive `rollback()` or alter the semantics of subsequent statements. With a connection pool, a returned logical connection may reuse the physical session. Thus you must verify **which attributes the pool resets**, which you must restore manually, and when an untrustworthy connection must be discarded.

Do not assume a session command always triggers an implicit commit, nor assume it always rolls back. **Evaluate each specific attribute and syntax.**

### 4.5. Stored Procedures and In-Database Operations

A `CALL stored_procedure(...)` statement looks like a single command from JDBC, yet the procedure may execute **multiple SQL statements**, DDL, other operations, or alter transaction state if the DBMS and context allow it.

When a service invokes a procedure:

1. Determine whether the procedure contains internal `COMMIT`/`ROLLBACK` and whether those commands are valid in the calling context.
2. Check whether the procedure executes DDL or implicit-commit statements.
3. Check triggers, helper functions, and non-transactional objects the procedure might affect.
4. Document the contract: **who owns the final commit**, caller or procedure.

Do not deduce "JDBC made one call so there is only one transaction" or "if the procedure throws an error, all internal changes are automatically canceled."

### 4.6. Non-Transactional Tables or Storage Engines

In systems supporting multiple table types/storage engines, an `UPDATE` on a table **that does not support rollback** can leave changes behind even when code uses `autoCommit=false` and subsequently calls `rollback()`.

In multi-engine ecosystems, inspect the actual table type rather than looking only at the DBMS name or SQL syntax. Avoid placing non-transactional tables inside an operation requiring atomicity without a compensating design.

### 4.7. Effects Outside the Database

Sending emails, publishing events to a message broker, calling payment services, or writing files **do not inherently** belong to a JDBC transaction. A `rollback()` can undo database DML, but cannot "recall" a sent email.

If business logic must coordinate data with external events, consider the **transactional outbox** pattern, idempotency mechanisms, or suitable compensating workflows. Do not confuse local transaction atomicity with system-wide atomicity.

## 5. Quick Evaluation Table Before Including a Command in a Transaction

| Activity | Should it be assumed part of the current JDBC transaction? | Action before implementation |
| --- | --- | --- |
| `INSERT/UPDATE/DELETE` on transactional tables | Usually yes, if using the same connection | Check locks, constraints, and isolation |
| `CREATE/ALTER/DROP TABLE` | **No** | Verify implicit commit / transactional DDL |
| `TRUNCATE` | **No** | Verify rollback, identity, triggers, permissions |
| `CREATE INDEX`, especially concurrent/online | **No** | Check restrictions of the specific command form |
| `LOCK TABLES`, `SELECT ... FOR UPDATE` | Depends on lock type and DBMS | Check lock hold/release timing and implicit commits |
| `SET`, schema/isolation/session changes | **No** | Verify session, transaction, and pool-reset scope |
| `CALL` stored procedure | **No** if contents are unknown | Check internal DDL, TCL, and side effects |
| SQL `COMMIT/ROLLBACK` | Direct impact, can conflict with transaction manager | Centralize orchestration in one place; prefer proper APIs |
| DML on non-transactional tables | **No** | Change engine/design or plan compensation |
| External API calls outside DB | **No** | Outbox, idempotency, saga, or other guarantees |

"No" in the table means **you must not assume** it is safe or rollbackable, not that the operation always causes an implicit commit. The goal is to require evidence-based verification.

## 6. Probing DDL Rollback Capability in an Isolated Environment

DBMS documentation is the authoritative source, yet testing on your **exact version, driver, and configuration** verifies the deployed behavior. Never run destructive DDL probes on a production database.

### 6.1. Preparation

On an isolated test database/schema:

```sql
CREATE TABLE jdbc_tx_probe (
    id INTEGER PRIMARY KEY,
    marker INTEGER NOT NULL
);

INSERT INTO jdbc_tx_probe (id, marker) VALUES (1, 0);
```

Complete and confirm preparation **before starting the experiment**. Pick a new DDL table name that does not exist yet, such as `jdbc_tx_probe_created_01`. Preparation itself may involve implicit commits; do not share the experiment's transaction.

### 6.2. Running the Probe on One Connection

Java 17+ example using `DataSource`, `Connection`, and `PreparedStatement`. The probe intentionally places a DDL statement between DML and `rollback()` to **observe** actual behavior.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class DdlBoundaryProbe {
    public static void run(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Expected transactional DML.
                try (PreparedStatement ps = connection.prepareStatement(
                        "UPDATE jdbc_tx_probe SET marker = marker + 1 WHERE id = ?")) {
                    ps.setInt(1, 1);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Missing probe row id=1");
                    }
                }

                // INTENTIONAL DDL test: do not do this in business code.
                try (Statement ddl = connection.createStatement()) {
                    ddl.executeUpdate(
                        "CREATE TABLE jdbc_tx_probe_created_01 (id INTEGER)"
                    );
                }
            } finally {
                // Rollback after DML/DDL; may NOT undo implicitly committed DML.
                connection.rollback();
            }
        }
    }
}
```

**Limitations of the illustrative code:** This is an intentional probe in an isolated environment, **not a production transaction-handling template**. Calling `rollback()` in `finally` runs whether DML or DDL throws, yet it cannot reverse changes already implicitly committed. If `rollback()` itself throws, the rollback exception can mask the original exception; production systems must preserve both errors and verify transaction state separately.

With a DBMS where `CREATE TABLE` causes an implicit commit, the final `rollback()` may fail to undo the `marker` update. With a DBMS supporting transactional DDL for that statement, both the DML and the newly created table may roll back. Alternatively, the DDL command might be rejected inside the transaction.

### 6.3. Observing with a Fresh Connection

After `run(...)` finishes (or throws), acquire a **new connection** and check the value:

```java
String verifySql = "SELECT marker FROM jdbc_tx_probe WHERE id = ?";

try (Connection verify = dataSource.getConnection();
     PreparedStatement ps = verify.prepareStatement(verifySql)) {
    ps.setInt(1, 1);

    try (java.sql.ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            int marker = rs.getInt("marker");
            System.out.println("marker after rollback = " + marker);
        }
    }
}
```

If `marker` is still **0**, the DML was not committed during the experiment (assuming no other actor modified the row). If `marker` is **1**, a change survived `rollback()`; investigate implicit commits or other causes in the test environment. Check **whether the new DDL table exists** via metadata/system catalog queries for your DBMS to determine structural rollback capability.

| Observed result in isolated test environment | Initial interpretation |
| --- | --- |
| `marker = 0` and new table does not exist | Both DML and DDL rolled back in test scope |
| `marker = 1` and new table exists | Indicates DML was committed and DDL persisted |
| `marker = 1` yet DDL reported an error | An implicit commit may have occurred **before** DDL; check evidence |
| DDL rejected, `marker = 0` | Statement may be disallowed in a transaction; that differs from implicit commit |
| Table exists yet `marker = 0` | Check each effect separately: data rollback and schema rollback can differ |

For reliable observations, start with clean data, use a fresh DDL table name for **each run**, avoid concurrent actors, and ensure the verification query reads from an authoritative source (avoiding replica lag confusion).

### 6.4. Adding a Failing DDL Case

An important test is **intentionally failing DDL**, such as creating a table whose name already exists. On some DBMSs, preparing to run DDL may have already committed prior DML even when the DDL fails.

The test branch should record three independent facts:

1. The DDL's `SQLException`, `SQLState`, and vendor error code.
2. The DML value observed from a fresh verification connection.
3. Whether the current transaction remains usable per the DBMS or must be rolled back/discarded.

**Do not use `SQLException` alone as proof that the transaction rolled back.**

## 7. Writing JDBC Applications That Keep Schema Changes Separate from Business Transactions

In Java applications accessing relational databases, schema updates normally belong to a **migration workflow** (often using a schema versioning tool), whereas writing data belongs to business transactions. These two responsibilities should have a clean boundary.

### 7.1. Separating Migrations from Order Processing

A sound workflow:

1. Run migrations according to the DBMS's transactional DDL capabilities **before** serving the new application version, or under a controlled deployment strategy.
2. Verify that the migration genuinely succeeded, schema compatibility holds, and version state matches.
3. When handling requests, execute only necessary DML inside a business transaction on one connection.
4. If a migration fails mid-way, rely on the migration's recovery/roll-forward plan; **do not assume** calling `rollback()` restores the prior schema.

If a system must modify schemas while live, evaluate multi-phase migrations (e.g., adding compatible columns first, deploying code, backfilling data, then dropping old columns), lock hold durations, and recovery under partial rollout.

### 7.2. Example: A Transaction Containing Only Required DML

The simple inventory example below uses a single `Connection`. SQL is parameterized; there are no `CREATE`, `ALTER`, or `TRUNCATE` commands inside the reservation scope.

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

    public void reserve(long requestId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            // Establish boundary BEFORE the first DML statement.
            connection.setAutoCommit(false);

            try {
                String update = """
                    UPDATE inventory
                       SET available = available - ?
                     WHERE product_id = ? AND available >= ?
                    """;
                try (PreparedStatement ps =
                         connection.prepareStatement(update)) {
                    ps.setInt(1, quantity);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Product missing or out of stock"
                        );
                    }
                }

                String insert = """
                    INSERT INTO reservations(request_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement ps =
                         connection.prepareStatement(insert)) {
                    ps.setLong(1, requestId);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);
                    ps.executeUpdate();
                }
            } catch (SQLException | RuntimeException error) {
                // Only handle errors BEFORE starting the commit call.
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Single commit for both changes.
            connection.commit();
        }
    }
}
```

The code assumes `inventory` and `reservations` support transactions, `reservations.request_id` is a unique key, and isolation/constraints are appropriate. A production-ready version needs duplicate-request handling via `request_id` and reconciliation if `commit()` throws or drops the response. **An error right inside `commit()` can be an unknown outcome**; do not automatically assume everything rolled back.

### 7.3. Checking Transactions When Using a Connection Pool

Some pools reset `autoCommit` or roll back unfinished transactions upon connection return, yet **you must not assume** that behavior for every pool/driver. After an SQL-triggered implicit commit, `getAutoCommit()` still returning `false` does not prove earlier DML remains inside an uncommitted transaction.

When a DDL or special operation renders transaction/session state untrustworthy, avoid reusing the connection as if nothing happened. Check the pool's connection-scrubbing capabilities and how it evicts broken connections. In business flows, never manually call `setAutoCommit(true)` in `finally` when the transaction has not safely ended: toggling that mode can **commit** dangling changes.

## 8. Batches, Savepoints, and Nested Transactions: Limits to Remember

### 8.1. Mixing DDL and DML in a Batch

A JDBC batch can issue multiple commands. If a batch **mixes DDL and DML**, a mid-batch failure does not guarantee earlier commands can still roll back; an implicit-commit DDL command can break the assumption that "a batch is an atomic unit."

Even with DML alone, `BatchUpdateException` must be analyzed using update counts and driver behavior; when batch-wide atomicity is required, the application must use an appropriate transaction and verify tables support rollback. **A count of succeeded statements does not mean all changes committed.**

### 8.2. Savepoints Do Not Cross Commit Boundaries

`Connection.setSavepoint()` creates a rollbackable marker **inside an active transaction** (if supported by DBMS/driver). It does not replace `commit()` and cannot bring an implicitly committed transaction back to an earlier state.

```java
connection.setAutoCommit(false);
java.sql.Savepoint point = connection.setSavepoint("before_details");

// If a DDL statement executed here auto-commits the transaction,
// the savepoint may no longer be valid.
// connection.createStatement().execute("ALTER TABLE ...");

// Do not assume the following statement can always restore state:
// connection.rollback(point);
```

Throwing an error from `rollback(savepoint)` does not immediately tell you whether pre-DDL data committed or not; actual state verification is still needed.

### 8.3. Nested Transactions and Transaction Managers

Local JDBC transactions do not automatically provide independent nested transactions per repository call. When there are multiple call layers or a transaction manager framework, align on ownership and propagation; manual DDL/TCL operations inside can break the model the framework relies on.

## 9. Practice Scenarios: Choosing Appropriate Boundaries

### Scenario A — Adding a Column While Recording an Order

A service calls `setAutoCommit(false)`, inserts an order, runs `ALTER TABLE` to "add a column if missing," and then inserts order details. The final step fails and the service calls `rollback()`.

**Assessment:** this is a high-risk design. On DBMSs with implicit commit for `ALTER TABLE`, the order insert may already be confirmed; the final rollback cannot undo it. **Fix:** manage schema changes via independent migrations, then run business DML against the prepared schema.

### Scenario B — Using `TRUNCATE` to Clear a Temp Table Before Reporting

A statistics job runs `DELETE`, `INSERT`, and `TRUNCATE` between steps, assuming it can roll back if the report fails.

**Assessment:** look up the semantics of `TRUNCATE` and temporary table types in the DBMS. If implicit commits or unrollbackable session effects occur, change the approach: use per-job staging tables, conditional `DELETE` operations, or a suitable cleanup workflow without breaking business boundaries.

### Scenario C — Stored Procedure with Internal `COMMIT`

A service calls a stored procedure to update data and then runs another `UPDATE`, expecting both steps to form one transaction.

**Assessment:** if the procedure is allowed to commit internally, the service's boundary can be broken. Agree on a contract: either the procedure joins the service-owned transaction, or split into separate operations with synchronization/reconciliation.

### Scenario D — Creating a Concurrent Index in a Migration

A migration tool wants to wrap all statements in a single transaction, yet uses a concurrent/online index creation variant prohibited by the DBMS inside transaction blocks.

**Assessment:** the error does not prove the DDL rolled back or implicitly committed; statement executability needs a dedicated migration workflow. Clearly distinguish migrations that can be wrapped in a transaction from migrations that must run separately per DBMS rules.

## 10. Checklist Before Allowing an SQL Operation into a Transaction

To decide properly, answer these questions for **the exact statement on the DBMS/driver in use**:

1. Is the statement permitted to run inside a manual transaction?
2. Does it implicitly commit **before** or **after** running, even when it errors?
3. If `rollback()` succeeds, are **data effects** reversed?
4. If `rollback()` succeeds, are **schema, identity, session, or lock effects** reversed?
5. Does the statement invoke procedures/triggers/other objects capable of executing DDL, TCL, or out-of-transaction effects?
6. Does `Connection.getAutoCommit()` sufficiently reflect the desired state, or do you need to cross-check with another data source?
7. Is the connection returned to a pool afterward, and is session state thoroughly reset?
8. If `commit()` or a special statement throws `SQLException`, what is the verification and safe-retry plan?

**Do not decide based solely on** `executeUpdate()` returning an updated row count, whether the SQL threw an error or not, or the value `autoCommit=false`. Those signals cannot verify all commit boundaries and out-of-transaction effects.

## Conclusion

**JDBC controls transaction boundaries via `Connection`, yet the DBMS decides the transactional semantics of each SQL statement.** For DDL and special operations, the priority is spotting implicit commits, commands prohibited in transactions, and unrollbackable effects. Keep schema migrations separate from business transactions, use `PreparedStatement` and a single `Connection` for DML groups needing atomicity, test transactions against your exact DBMS/driver, and plan reconciliation when outcomes are uncertain. These steps prevent the most dangerous bug: the application believing `rollback()` canceled the entire business operation while part of the changes actually committed.
