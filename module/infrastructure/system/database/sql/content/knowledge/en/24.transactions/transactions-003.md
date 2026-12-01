# Autocommit and Transaction Ownership in Tools or Applications

You run an `UPDATE`, see the tool report "1 row affected", then click `ROLLBACK` to cancel—yet the data does not revert. In another case, a Java application calls `executeUpdate()` successfully, yet an error in a later step makes all changes disappear. In yet another scenario, SQL statements inside the same service method run on **two different connections**, so the service's rollback cannot undo the earlier write.

These situations rarely stem from syntax errors in `UPDATE` or `ROLLBACK`. The root issue is **who owns and manages the transaction**, **which connection participates**, and **how autocommit is configured**.

This lesson belongs to the **SQL Transactions** chapter of the **Database SQL** module. Its focus is:

- Understanding **autocommit**, implicit transactions, and explicit transactions.
- Distinguishing **atomicity of a single SQL statement** from **atomicity of a whole business workflow**.
- Identifying **who holds authority over `COMMIT`/`ROLLBACK`**: the SQL client, JDBC code, connection pool, or framework transaction manager.
- Recognizing common pitfalls when multiple SQL statements, multiple connections, or multiple application layers all attempt to control transactions.
- Verifying behavior in PostgreSQL with test examples before applying it to real systems.

Primary SQL examples use **PostgreSQL**, and application examples use **JDBC** and **Spring** to illustrate common models. Differences across DBMSs and tools are stated explicitly rather than assuming they all behave identically.

> **Core takeaway:** A transaction does not automatically belong to an `.sql` file, a screen, a Java method, or an HTTP request. It executes within a **database connection/session context**, and a coordinating component must hold **clear responsibility** for starting, ending, and handling errors.

## 1. What Is a Transaction and Why Is It Needed?

A **transaction** is a unit of work processed by the database under the DBMS's transactional guarantees. In transactional relational models, these properties are commonly summarized as **ACID**:

| Property | Intuitive Meaning |
|---|---|
| **Atomicity** | Transactional data changes of a unit of work are accepted together or undone when that unit fails |
| **Consistency** | Data constraints and invariants are preserved per designed rules; the database does not know all business rules automatically |
| **Isolation** | Restricts how concurrent transactions observe and affect one another, depending on isolation level |
| **Durability** | After a successful commit, changes are persisted according to the database's durability guarantee |

Suppose you transfer **100 currency units** from account A to account B. The workflow has two steps:

```text
Account A: 1000 ── deduct 100 ──> 900
Account B:  500 ── add 100    ──> 600

Total before = 1500
Total after  = 1500
```

If the debit succeeds yet the credit fails, the total drops to 1400—violating the business goal. Both steps must belong to **the same transaction**, and the application must **roll back the entire transaction** if any mandatory step fails.

### 1.1. Statement Atomicity vs. Workflow Atomicity

An `UPDATE accounts SET ... WHERE ...` statement in PostgreSQL is atomic with respect to transactional data changes made by **that statement**. However, a workflow consisting of:

```sql
UPDATE accounts SET balance = balance - 100 WHERE account_id = 1;
UPDATE accounts SET balance = balance + 100 WHERE account_id = 2;
```

consists of **two separate SQL statements**. If each statement commits independently, the database does not automatically know they must succeed together or fail together because that is the application's money-transfer rule.

### 1.2. `COMMIT` and `ROLLBACK`

- `COMMIT`: ends the transaction by accepting its changes per database rules.
- `ROLLBACK`: ends the transaction by undoing uncommitted transactional data changes.
- `SAVEPOINT`: creates a marker allowing a **partial** rollback within the current transaction, if supported by the DBMS.

A transaction **cannot be rolled back after it has successfully committed**. Correcting mistakes after commit requires a compensating transaction, restoring from historical/backup data, or a separate business process.

## 2. Autocommit: Exact Definition

**Autocommit** is the mode in which each SQL statement is executed as an independent transactional unit and **automatically committed upon success**, unless an explicit transaction already governs it.

Visualize when autocommit is enabled for standard DML statements:

```text
Application / SQL client sends:

UPDATE A ...
       │
       ▼
  Transaction #1
       │
       ├─ Success → Automatic COMMIT
       └─ Failure → statement discarded

UPDATE B ...
       │
       ▼
  Transaction #2
       │
       ├─ Success → Automatic COMMIT
       └─ Failure → statement discarded
```

The danger is that **transaction #2 failing does not automatically undo already-committed transaction #1**.

### 2.1. Autocommit Does Not Mean "No Transactions"

When autocommit is on, the database still executes each statement with appropriate transactional guarantees. What differs is that **the commit boundary is placed around each individual statement** rather than around a group of statements you choose.

Do not think:

```text
Autocommit ON = SQL skips ACID
```

Instead, understand:

```text
Autocommit ON = each successful statement usually has its own commit boundary
```

### 2.2. When Is Autocommit Useful?

Autocommit suits many standalone operations:

- A self-contained `INSERT` with no mandatory follow-up business steps.
- An `UPDATE` that already contains complete conditions and requires no post-check before committing.
- Simple `SELECT` queries that do not need a shared snapshot spanning multiple statements.
- Interactive query tools where the user wants valid statements saved immediately.

It is **insufficient** when you need to "run three DML statements, verify the results, and only then decide to save."

### 2.3. Where Is Autocommit Enabled or Disabled?

This depends on the **driver and tool**:

- In **JDBC**, `Connection.setAutoCommit(boolean)` controls the autocommit mode of a JDBC `Connection` object; a new JDBC connection defaults to autocommit **`true`** per the JDBC specification unless a DataSource/driver/pool or framework configures and manages it differently.
- In an **SQL editor**, there may be an "Auto-commit" or "Manual commit" toggle; it applies to how the tool manages **connections/sessions**. Never assume two editor tabs share the same connection.
- In **`psql`**, the client operates with autocommit on by default; client commands such as `\set AUTOCOMMIT off` can be used, though that is a **psql** client feature, not portable SQL sent to every database.
- In a **framework with a transaction manager**, the framework may control connection autocommit or use other mechanisms to bind connections to an active transaction.

There is no single portable `SET AUTOCOMMIT` SQL command identical across PostgreSQL, SQL Server, MySQL, Oracle, and every tool.

## 3. "Who Owns the Transaction?" Is a Question of Responsibility

The word **own** in this lesson refers to **which component is responsible for establishing the transaction boundary and deciding commit/rollback**. It does not mean a transaction is an independent object that can be passed arbitrarily from connection to connection.

### 3.1. Table of Common Ownership Models

| Environment | Typical Transaction Coordinator | What Must Be Checked |
|---|---|---|
| SQL editor with autocommit on | Tool/driver auto-commits each statement | Is it really on? Running one statement or a whole script? |
| SQL editor in manual mode | User via Commit/Rollback buttons; tool holds connection | Is a transaction open? Does the tab use the expected connection? |
| `psql` with explicit `BEGIN` | User running script / `psql` session | Was `COMMIT` or `ROLLBACK` issued yet? |
| JDBC `autoCommit=true` | Driver/database per statement | Is a group of statements getting split into separate commits? |
| JDBC calling `setAutoCommit(false)` manually | Caller code responsible for `commit`/`rollback` | Do all statements run on **the same Connection**? |
| Spring `@Transactional` | Configured transaction manager | Do calls pass through the transaction management mechanism? |
| ORMs such as JPA/Hibernate | Transaction manager / EntityManager and associated connection | Is `flush()` being confused with `commit()`? |
| Multi-step ETL jobs | Job/framework or custom orchestration code | Is each batch, statement, or the whole job one transaction? |

### 3.2. A Transaction Does Not Automatically Follow a "Java Method"

Suppose:

```text
transferMoney()
    ├── connectionA: debit
    └── connectionB: credit
```

If both connections run with autocommit, each step commits separately even though both sit inside one `transferMoney()` method. If you want a shared local database transaction, both steps must share the **same transaction context** managed properly; in raw JDBC, that usually means **the exact same Connection**.

### 3.3. The Single-Coordinator Rule

For a unit of work, define clearly who is **allowed** to:

- Start the transaction.
- Set isolation/read-only/timeouts when appropriate.
- Choose `COMMIT`.
- Choose `ROLLBACK`.
- Close or return the connection to the pool.

When a framework owns the transaction, a repository calling `commit()` on that connection on its own can break business boundaries. Conversely, when managing JDBC manually, if nobody calls `commit()` after `setAutoCommit(false)`, changes may be rolled back on close/pool return or remain stuck in an open transaction.

## 4. Creating PostgreSQL Practice Data

We will use **temporary tables** to ensure account-update examples never touch real application data. Table names start with `txn_lab_`.

```sql
CREATE TEMP TABLE txn_lab_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14, 2) NOT NULL
        CHECK (balance >= 0),
    version_no INTEGER NOT NULL DEFAULT 1
        CHECK (version_no >= 1)
);

CREATE TEMP TABLE txn_lab_transfer_log (
    transfer_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    from_account_id INTEGER NOT NULL
        REFERENCES txn_lab_accounts(account_id),
    to_account_id INTEGER NOT NULL
        REFERENCES txn_lab_accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO txn_lab_accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 1000.00),
    (2, 'Binh', 500.00);

SELECT account_id, owner_name, balance, version_no
FROM txn_lab_accounts
ORDER BY account_id;
```

Initial state:

| account_id | owner_name | balance | version_no |
|---:|---|---:|---:|
| 1 | An | 1000.00 | 1 |
| 2 | Binh | 500.00 | 1 |

Total is `1500.00`.

### 4.1. Practice Notes

1. Open a **PostgreSQL session dedicated to this lesson** and run the table creation script.
2. If you recreate tables in the same session without cleanup, PostgreSQL may report the table already exists; use a fresh session for independent scenarios.
3. Queries marked **DANGEROUS** are for analysis only—never run them on production data.
4. `TEMP` tables exist only in **the connection session that created them**. Another connection **cannot see that same temporary table**. Therefore, the two-session observations below are **theoretical models or require shared regular tables created separately in a test environment**—you cannot simply open two tabs/connections and expect them to see the same `TEMP` table.
5. Once changes are committed in a test session, start a **new session** or explicitly restore the baseline data if you want to repeat from the start. `ROLLBACK` after `COMMIT` **does not undo** the earlier commit.

### 4.2. An `UPDATE` Statement and Returned Result

```sql
UPDATE txn_lab_accounts
SET balance = balance - 100,
    version_no = version_no + 1
WHERE account_id = 1
  AND balance >= 100
RETURNING account_id, balance, version_no;
```

Run on the baseline data, this returns one row with `balance = 900.00`, `version_no = 2`. Under autocommit, this statement's change is committed as soon as it succeeds. Discovering a bug in the next step **does not automatically reverse** the 100 already deducted.

In the following sections, we wrap similar commands in **`BEGIN ... ROLLBACK`** so we can cancel experiments in a controlled way.

## 5. Experiment 1: Two Statements Under Autocommit

Suppose your PostgreSQL client is in default **autocommit** mode without opening `BEGIN`.

```sql
-- Statement 1: deduct 100 from account 1.
UPDATE txn_lab_accounts
SET balance = balance - 100
WHERE account_id = 1 AND balance >= 100
RETURNING account_id, balance;
-- 1 row, balance=900; under autocommit, this is already committed.

-- Statement 2: application intends to credit 100 to account 2,
-- but mistakenly passes nonexistent ID 999.
UPDATE txn_lab_accounts
SET balance = balance + 100
WHERE account_id = 999
RETURNING account_id, balance;
-- 0 rows; the SQL command does not raise an error!
```

State after both statements (starting from baseline data):

```text
A = 900
B = 500
Total = 1400
```

Not only did step 1 already commit, step 2 **did not even raise an SQL error** because `UPDATE ... WHERE` matching 0 rows is syntactically and operationally valid.

### 5.1. "0 rows affected" Is Also a Business Signal

If the transfer workflow requires updating exactly one source account and one destination account, it must check:

```text
debit_row_count  == 1
credit_row_count == 1
```

Checking only that "neither SQL command threw an exception" is not enough. In the example, the credit step affected **0 rows**, so the application must treat it as **unmet**, yet by that point it is too late to roll back the separately committed debit.

### 5.2. Failing in the Second Statement Does Not Rescue the First

Replace step 2 with a statement intentionally violating `CHECK(balance >= 0)`:

```sql
-- Only test on TEMP tables in a practice session.
UPDATE txn_lab_accounts
SET balance = -1
WHERE account_id = 2;
-- SQLSTATE 23514: CHECK violation.
```

Under autocommit, this statement fails; changes from **statement 2 alone** are not saved. Yet statement 1 already committed and leaves `balance=900` on account 1.

### 5.3. After Autocommit, `ROLLBACK` Cannot Revert Before Statement 1

If no transaction is open, `ROLLBACK` cannot undo an already autocommitted transaction. In PostgreSQL, issuing `ROLLBACK` outside a transaction merely emits a warning that there is no transaction in progress.

**Never do this on a real system hoping "if I mess up, I can just roll back."**

## 6. Experiment 2: One Explicit Transaction

To make both transfer steps **a single unit**, a transaction must contain both statements:

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 100,
    version_no = version_no + 1
WHERE account_id = 1
  AND balance >= 100
RETURNING account_id, balance, version_no;
-- Must return exactly 1 row.

UPDATE txn_lab_accounts
SET balance = balance + 100,
    version_no = version_no + 1
WHERE account_id = 2
RETURNING account_id, balance, version_no;
-- Must return exactly 1 row.

SELECT account_id, balance, version_no
FROM txn_lab_accounts
ORDER BY account_id;
-- Inside the transaction, A=900; B=600.

SELECT SUM(balance) AS total_balance
FROM txn_lab_accounts;
-- 1500.

ROLLBACK;
```

Because it ends with `ROLLBACK`, both balances return to `1000` and `500` (assuming baseline data was not modified/committed earlier).

### 6.1. When Do You Replace `ROLLBACK` with `COMMIT`?

In a real program, after:

- Debit returns exactly one row.
- Credit returns exactly one row.
- Amount is positive and balance is sufficient.
- No business invariant is violated.
- The request log record is also written successfully.

the application can issue `COMMIT`. In this hands-on lesson, use `ROLLBACK` to illustrate without persisting edits.

### 6.2. When One Step Fails to Meet Conditions, Who Decides to Roll Back?

If the credit step returns **0 rows**, PostgreSQL may allow the transaction to keep going because that **is not an SQL error**. The **application/tool itself** must detect the unmet row count and **choose rollback**.

```text
BEGIN
    │
    ├── debit  → 1 row
    │
    ├── credit → 0 rows
    │                 │
    │                 ▼
    │          Application detects
    │          missing target record
    │                 │
    └─────────────────┴── ROLLBACK
```

A transaction guarantees **the ability to roll back multiple steps together**; it does not decide by itself that two steps must each affect one row.

### 6.3. Transactions Do Not Automatically Make Business Logic Right

If a developer transfers money from A to a **different existing account instead of B**, both `UPDATE`s can return one row and the transaction can commit. The database enforces atomicity of the commands written; it does not guess the customer's intended recipient.

Hence you still need checks for **identifiers, authorization, statuses, row counts, and business rules**.

## 7. The Connection Is the Core Boundary

For ordinary local SQL transactions, transaction state is maintained inside the **database connection/session**. Two independent connections do not automatically share a transaction.

```text
Application
 ├── Connection #A
 │       ├── BEGIN
 │       ├── UPDATE source account
 │       └── ROLLBACK
 │
 └── Connection #B
         └── UPDATE target account  (autocommit)

Result: ROLLBACK on A does not undo the committed change on B.
```

### 7.1. Sharing the `Connection` Object Matters in Raw JDBC

Dangerous pseudocode:

```java
Connection a = dataSource.getConnection();
Connection b = dataSource.getConnection();

a.setAutoCommit(false);
// debitAccount uses a
// creditAccount uses b, which may still have autoCommit=true
a.rollback();
```

A method named `creditAccount` does not automatically join `a`'s transaction if it uses `b`. Even if both connections point to the same database, `a`'s local transaction does not cover operations on `b`.

### 7.2. Same Thread Does Not Guarantee Same Transaction

In applications using a connection pool, calling `dataSource.getConnection()` twice can return two distinct connections. A framework transaction manager can bind a connection to a transaction context so API-compliant operations reuse it, yet that is a **framework mechanism**, not an automatic property of running on the same thread or inside the same method.

Do not assume:

```text
"Every SQL query in this HTTP request is surely in the same transaction."
```

Verify how your services, repositories, drivers, and transaction manager actually acquire connections.

### 7.3. Temp Tables Cannot Test Cross-Connection Reads

Because `txn_lab_accounts` is a PostgreSQL `TEMP` table, another connection cannot see that table. If you want to test whether A reads uncommitted data from B, you must use **shared regular tables in a test schema**, grant appropriate permissions, and use dedicated test data. Never create shared test tables in production just for learning.

This is a key distinction between "same transaction" and "same table": two connections observing the same data must reference a **shared relation**.

## 8. SQL Editors: Who Clicks `Commit`?

An SQL editor can operate in two modes:

### 8.1. Auto-commit Enabled

UI example:

```text
[ Auto-commit: ON ]

Run: UPDATE accounts ...;
Tool reports: 1 row affected.
→ Successful command is usually committed automatically.
```

Clicking `Rollback` afterward cannot undo a statement that has already been committed.

### 8.2. Manual Commit

```text
[ Auto-commit: OFF ]

Run: UPDATE accounts ...;
Tool reports: 1 row affected.
→ Change is pending a decision in the current transaction.

Run: SELECT ...;   → can see the new value on the same connection.
Click Commit       → saves.
or Click Rollback  → discards.
```

Manual mode also depends on how the SQL editor opens transactions, handles errors, and assigns connections. Some tools preserve a transaction across multiple statements, some wrap each script execution in its own transaction, and some auto-commit when switching off manual mode or closing/switching connections per configuration policy.

### 8.3. Mandatory Questions When Using an SQL Client

Before modifying or deleting important data, verify:

1. Is Auto-commit currently **ON or OFF**?
2. Which **connection** is this tab using?
3. Does "Run statement" execute only the selected query or does "Run script" execute multiple statements?
4. When a statement in a script errors, does the tool **stop**, **continue**, or **roll back** prior statements?
5. When multiple statements run, are they wrapped in **one transaction**?
6. Does closing a tab or connection with an open transaction prompt for confirmation/rollback?
7. Does the tool surface **row counts, `RETURNING` results, and warnings for missing `WHERE` clauses**?

**Do not guess tool behavior solely from a lightning icon or Run button.** Single-statement mode and whole-script mode can behave differently.

### 8.4. Avoid Unknowingly Mixing Two Control Mechanisms

When an SQL editor is already in manual mode with an active transaction, a user might still type:

```sql
BEGIN;
UPDATE ...;
COMMIT;
```

However, if the tool itself opens/manages transactions, an extra `BEGIN` can cause warnings or confusing behavior, while an explicit `COMMIT` can end the transaction **before the user clicks the UI Commit button**.

Practical advice: pick **one clear transaction management mechanism** for your session, understand your SQL editor's exact policy, and observe the actual state.

## 9. `psql`: Client Autocommit vs. SQL `BEGIN`

For PostgreSQL, `psql` is the command-line client. By default, when a user sends individual SQL statements outside an explicit `BEGIN`, each statement executes under the client's autocommit behavior.

### 9.1. `BEGIN` Works Even When Client Defaults to Autocommit

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 50
WHERE account_id = 1;

SELECT balance
FROM txn_lab_accounts
WHERE account_id = 1;

ROLLBACK;
```

`BEGIN` starts an explicit transaction on the **active PostgreSQL session**. The `UPDATE` is not individually autocommitted inside that transaction; `ROLLBACK` cancels the change.

### 9.2. `\set AUTOCOMMIT off` Is a `psql` Command

Inside `psql`, you can run:

```text
\echo :AUTOCOMMIT
\set AUTOCOMMIT off
```

`\set` is a **psql meta-command**, not portable SQL to send verbatim over JDBC.

When autocommit is turned off in psql, the client can automatically begin a transaction before eligible commands, and the user must issue `COMMIT` or `ROLLBACK` to end it. Certain PostgreSQL commands must execute **outside a transaction block**, so disabling client autocommit can interfere with them.

### 9.3. Running Script Files: Mid-File Errors Do Not Imply Whole-File Rollback

Imagine `batch.sql` contains:

```sql
UPDATE txn_lab_accounts SET balance = balance - 10
WHERE account_id = 1;

UPDATE txn_lab_accounts SET balance = -1
WHERE account_id = 2;  -- CHECK failure.

UPDATE txn_lab_accounts SET version_no = version_no + 1
WHERE account_id = 1;
```

If you run a file in autocommit mode **without a wrapping transaction**, the first statement commits even though the second fails. The tool might even proceed to the third statement depending on execution options. **An `.sql` file is not automatically a transaction.**

With `psql`, common options for controlled migrations/scripts include:

```text
psql -X -v ON_ERROR_STOP=1 -1 -f batch.sql
```

Meaning:

- `-X`: ignore personal psql startup configuration files.
- `-v ON_ERROR_STOP=1`: stop on script error rather than continuing blindly.
- `-1` / `--single-transaction`: wrap the script in a single transaction where applicable.
- `-f batch.sql`: execute the specified script file.

**Limitations:** not all statements are permitted inside a PostgreSQL transaction block (such as `CREATE INDEX CONCURRENTLY` or `VACUUM` under normal rules); scripts with their own transaction control must also be written to avoid conflicting with `-1`. Do not apply `-1` blindly to every script.

### 9.4. `ON_ERROR_ROLLBACK` Is Not `ON_ERROR_STOP`

`psql` has an `ON_ERROR_ROLLBACK` variable that uses savepoints to keep a transaction going in interactive cases. Its purpose is **continuing after an error**, unlike `ON_ERROR_STOP` which **halts the script**.

Do not enable "continue" mode for an all-or-nothing batch merely to avoid aborted transaction states. Business specifications must decide whether skipping steps is allowed.

## 10. JDBC: Autocommit Is a Property of `Connection`

In Java JDBC, key API methods are:

```java
Connection connection = dataSource.getConnection();
boolean enabled = connection.getAutoCommit();
connection.setAutoCommit(false);
connection.commit();
connection.rollback();
```

By the JDBC spec, a new `Connection` usually starts with autocommit enabled. However, the actual value returned from a **pool/framework** may reflect pool or transaction manager configuration. Inspect `getAutoCommit()` in context rather than relying solely on spec defaults.

### 10.1. When Autocommit Is On

```java
try (Connection connection = dataSource.getConnection()) {
    System.out.println(connection.getAutoCommit());

    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE accounts SET status = ? WHERE account_id = ?")) {
        ps.setString(1, "SUSPENDED");
        ps.setLong(2, 103L);
        int rows = ps.executeUpdate();
        System.out.println("Affected: " + rows);
    }
}
```

If the connection is in autocommit mode, `UPDATE` is automatically committed upon successful completion per JDBC/driver rules. Exiting `try-with-resources` and closing `Connection` afterward does not uncommit an already committed statement.

### 10.2. When Autocommit Is Off, Caller Code Must Decide Completion

```java
connection.setAutoCommit(false);
// ... statements ...
connection.commit();   // Only if all business conditions pass.
// or:
connection.rollback(); // If any step fails.
```

**Important:** `commit()`/`rollback()` operates on that **specific Connection**. It does not affect another Connection currently used by a different repository or service.

### 10.3. Easy-to-Miss JDBC Behaviors

- When **autocommit is on**, calling `commit()` or `rollback()` directly on the JDBC connection is invalid for reversing a committed statement and typically throws `SQLException` per API contract.
- Calling `setAutoCommit(true)` while the connection is `false` **may commit the active transaction** per JDBC contract; never use mode switching as a "cleanup" substitute for `rollback()`.
- When closing/returning a connection with an unfinished transaction, exact behavior depends on the driver/pool; never rely on `close()` as an implicit rollback strategy.
- Statement completion under autocommit has subtleties for multi-result-set or cursor-streaming APIs. For simple DML commands, it typically commits once the statement completes; do not generalize that all streaming queries end at the exact same moment.

**Operational conclusion:** code managing transactions manually must **commit on success**, **roll back on failure**, and then **return the connection cleanly**.

## 11. Complete JDBC Example: Money Transfer in One Transaction

Below is Java code illustrating how a component **truly owns a local JDBC transaction**. Suppose the application has a shared table `bank_accounts(account_id BIGINT PRIMARY KEY, balance NUMERIC(14,2) NOT NULL)` and a DataSource managing connections. This is an **application illustrative schema**, not the `txn_lab_accounts` TEMP table from the earlier SQL session.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferRepository {
    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        // This example owns the transaction on the acquired connection.
        // Do not use this pattern inside a Spring-managed transaction.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int debited;
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE bank_accounts " +
                        "SET balance = balance - ? " +
                        "WHERE account_id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    debited = debit.executeUpdate();
                }

                if (debited != 1) {
                    throw new IllegalStateException(
                            "Source missing or insufficient funds");
                }

                int credited;
                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE bank_accounts " +
                        "SET balance = balance + ? " +
                        "WHERE account_id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    credited = credit.executeUpdate();
                }

                if (credited != 1) {
                    throw new IllegalStateException("Destination missing");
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

### 11.1. Why Must Both `PreparedStatement`s Use the Same `Connection`?

They are created from **the same `connection` on which `setAutoCommit(false)` was called**. As a result, both `UPDATE`s join **one local transaction**. If the credit step fails or returns 0 rows, `rollback()` on that same connection cancels the uncommitted debit too.

### 11.2. Why Check `executeUpdate()`?

A conditional `UPDATE ... WHERE account_id=?` that matches nothing can still succeed with `0` affected rows. The application must treat `0` as a business failure before committing.

### 11.3. Why Catch Runtime Exceptions Too?

Business validation can throw `IllegalStateException`, not just `SQLException`. If `RuntimeException` were ignored, a failure during verification could skip explicit rollback.

The code also uses `addSuppressed()` to preserve any rollback failure alongside the original exception.

### 11.4. Limitations of This Example

- This is a **self-managed connection pattern**, assuming this component owns the commit decision and uses an appropriate local data source.
- With connection pools, connection return, state reset, and broken-connection eviction must be configured reliably. Never borrow a connection belonging to a framework transaction and manually call `setAutoCommit(false)`.
- The snippet **omits** financial ledger entries, idempotency keys, audit trails, outbox, isolation/lock ordering, and distributed coordination—all of which may be required in real transfer systems.
- If a connection failure happens **right at commit time**, the commit outcome is uncertain from the application's perspective. Retries need an idempotency key and reconciliation workflow rather than blind re-execution.
- In production code, connection acquisition/return errors, transaction timeouts, and commit/rollback failures must follow pool/framework policy.

The central lesson is that **mandatory steps must share a transaction, and commit/rollback authority must belong to one clear place**.

## 12. Do Not Manually `commit()` When a Framework Manages the Transaction

In a Spring application, a service can be annotated:

```java
@Transactional
public void transfer(...) {
    // Repository operations.
}
```

With a configured transaction manager and calls routed through the proxy/interceptor mechanism, the **framework** will:

1. Open or join a transaction per propagation rules.
2. Provide the transaction-bound connection to compliant data-access operations.
3. Commit if the method exits according to success rules.
4. Roll back on exceptions matching configured rollback rules.

### 12.1. Spring Example with `JdbcTemplate`

Example inside a Spring project with a configured DataSource, `JdbcTemplate`, and transaction manager:

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        int debited = jdbc.update(
            "UPDATE bank_accounts " +
            "SET balance = balance - ? " +
            "WHERE account_id = ? AND balance >= ?",
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException(
                "Source missing or insufficient funds");
        }

        int credited = jdbc.update(
            "UPDATE bank_accounts " +
            "SET balance = balance + ? " +
            "WHERE account_id = ?",
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException("Destination missing");
        }
    }
}
```

Here there are **no calls** to `connection.commit()` or `connection.rollback()` in the service. The transaction manager handles them. `IllegalStateException` is a runtime exception, so under Spring's familiar default declarative policy it triggers rollback if the invocation is actually framework-managed.

### 12.2. Annotations Do Not Replace Configuration and Call Paths

`@Transactional` **is not magic that works merely by being written in source code**. It must actually be applied by the runtime, meaning:

- The bean is Spring-managed.
- Transaction management is enabled and properly configured.
- The call passes through the corresponding proxy/interceptor.
- Data access uses the DataSource/EntityManager bound to that transaction manager.

An object instantiated directly via `new TransferService(...)` outside the container, or a method not intercepted by the proxy, does not automatically gain a transaction just because the annotation appears in source code.

### 12.3. Why Shouldn't Repositories Decide Commit on Their Own?

If a service needs:

```text
Create order
  → Insert order lines
  → Deduct inventory
  → Write outbox event
```

then the **service / transaction manager** is the right place to define **one shared business unit**. If the order repository commits on its own and inventory deduction fails afterward, the service cannot roll back the already committed order creation.

A sound design principle:

> **The business orchestration layer defines transaction boundaries; the data access layer executes SQL within those boundaries.**

This is not an absolute law for every architecture, yet it is a strong default to prevent multiple layers from competing over commit authority.

## 13. Common `@Transactional` Pitfalls

### 13.1. Self-Invocation on the Same Object

In the common Spring proxy model:

```java
@Service
class PaymentService {
    public void handle() {
        this.saveWithTransaction();
    }

    @Transactional
    public void saveWithTransaction() {
        // database operations
    }
}
```

Calling `this.saveWithTransaction()` **bypasses the proxy** in typical proxy-based transaction setups. Consequently, the annotation on `saveWithTransaction` may **fail to start a transaction as expected**.

The fix is placing the transaction boundary on the service method invoked **through the Spring proxy**, or using `TransactionTemplate`/an appropriate programmatic mechanism when internal calls are needed. Do not "fix" it by calling `commit()` manually inside a repository.

### 13.2. Checked Exceptions and Rollback Rules

Under Spring's common default policy, declarative transactions roll back on `RuntimeException` and `Error`, whereas **checked exceptions** do not automatically roll back unless explicitly configured.

```java
@Transactional(rollbackFor = Exception.class)
public void processFile() throws Exception {
    // ...
}
```

Set `rollbackFor` based on **actual business rules**, not as a blind copy-paste trick. If the application catches and swallows an exception inside the method, the transaction manager sees a normal return and may **commit** even though steps were incomplete.

### 13.3. Swallowing Exceptions Can Commit a Partial Business Operation

Logic example:

```java
@Transactional
public void placeOrder() {
    createOrder();
    try {
        decreaseInventory();
    } catch (InventoryException error) {
        log.warn("Inventory unavailable", error);
        // Does not rethrow and does not mark rollback-only.
    }
}
```

If `decreaseInventory()` fails a business rule yet code only logs it and returns normally, the framework may **commit the earlier steps**, depending on transaction state and which layer raised the exception.

When an operation must be all-or-nothing, **propagate the failure to the transaction boundary** or mark the transaction rollback-only using the framework's supported API. Never assume "because an error was caught, the transaction rolls back automatically."

### 13.4. `@Transactional(readOnly = true)` Is Not Always a Safety Lock

`readOnly=true` is often a hint or configuration to the transaction manager/driver/ORM. How strictly writes are blocked depends on the database and integration. It **does not replace database permissions** and should not be used as the sole shield against accidental `UPDATE`s.

### 13.5. Offloading Work to Another Thread

With standard thread-bound Spring transaction managers, spawning a new thread or submitting work to an executor can cause that task to **not join** the calling thread's active transaction.

```text
Thread A: @Transactional service
    ├── UPDATE 1
    └── submit task → Thread B
                         └── UPDATE 2 on another connection
```

If Thread B's task autocommits, rolling back Thread A will not undo that work. Asynchronous flows must explicitly design transaction boundaries, idempotency, and data coordination.

## 14. Connection Pools: Who Owns the Connection and Its State?

Applications typically use a pool such as HikariCP instead of opening a physical connection per request. Calling:

```java
Connection connection = dataSource.getConnection();
```

may return a **wrapper** around a pooled physical connection. Calling `close()`, depending on the pool, usually **returns the connection to the pool** rather than immediately closing the underlying TCP socket.

### 14.1. Why Must Connection State Be Restored?

A connection carries attributes and session context such as:

- Autocommit.
- Isolation level.
- Read-only flag.
- Session-level settings.
- Open transactions, held locks, temporary objects.

If code uses a connection and returns it to the pool with an unfinished transaction or altered session settings without restoring them, the next request may encounter unexpected connection state. Common pools include reset/cleanup safeguards, yet **you must not blindly depend on them**; understand your pool's exact contract.

### 14.2. Never Manually Change Autocommit on a Spring-Managed Connection

A dangerous practice:

```java
@Transactional
public void doWork() {
    Connection c = dataSource.getConnection();
    c.setAutoCommit(true);
    // ...
}
```

Depending on how connections are obtained and framework wiring, this can:

- Acquire a **different connection**, writing outside the intended transaction.
- Mutate the state of the **connection currently used by the transaction manager**, breaking coordination assumptions.
- Cause errors or commit data at unintended times.

Use `JdbcTemplate` or repositories/EntityManager properly wired to the transaction manager. When low-level JDBC access is truly required inside Spring, fetch the connection via the framework's transaction-aware API and **never manually drive commits** while the transaction manager owns it.

### 14.3. Anti-Pattern: A Repository Opening and Closing Its Own Connection

```text
Service @Transactional
    |
    +-- Repository A → new connection → autocommits
    |
    +-- Repository B → transaction-managed connection → rolls back
```

Two repositories inside the same service are not guaranteed to share a transaction if Repository A bypasses the DataSource/transaction manager integration. Verify actual connection wiring rather than trusting annotations at face value.

### 14.4. Long Transactions Hurt the Pool

Transactions kept open while:

- Users fill out forms.
- The app waits on external APIs.
- A program reads large files before continuing.
- An SQL editor sits idle between `BEGIN` and `COMMIT`.

hold connections and locks, forcing other requests to wait. A finite pool can exhaust connections, causing timeouts even when individual SQL statements are fast.

**Keep transactions short, perform non-database work outside the transaction boundary whenever possible**, and configure proper timeouts.

## 15. Commits in ORMs: `flush()` Is Not `commit()`

With JPA/Hibernate, developers may call:

```java
entityManager.persist(entity);
entityManager.flush();
```

`flush()` normally tells the ORM to synchronize pending changes as SQL statements sent to the database within the current transaction. It can surface constraint violations earlier, yet **does not mean the transaction has committed**.

```text
persist() → schedules change in persistence context
flush()   → sends needed SQL to database
commit()  → ends the transaction successfully
```

Exact sequencing depends on ID generation strategy, flush mode, queries, and framework. Not every `persist()` waits in memory until `flush()`, yet **having been sent to the database** still does not mean **durably committed**.

### 15.1. Errors Can Surface at Either Flush or Commit Time

For example:

- `UNIQUE` violations may be detected when the ORM executes `INSERT`.
- Deferred constraints may be checked at `COMMIT`.
- Concurrency/isolation conflicts can cause commit itself to fail.

Applications must not return HTTP "created successfully" merely because `persist()` did not throw if the transaction has not completed according to success rules.

### 15.2. Do Not Call `entityManager.getTransaction()` in Every Environment

In self-managed resource-local JPA transactions, `EntityTransaction.begin()/commit()` is valid. However, in Spring/JTA-managed transaction environments, commit authority belongs to the transaction manager; applications should not arbitrarily call `getTransaction().commit()` on a container-managed EntityManager.

## 16. Propagation: Joining vs. Creating a New Transaction

In Spring, `@Transactional` has a **propagation** attribute deciding whether a method should **join an existing transaction** or **start a new transaction** per configured rules.

### 16.1. `REQUIRED` — Use Existing, or Open New

This is the familiar default propagation:

```text
Service A (@Transactional REQUIRED)
   ├── Repository A
   └── Service B (@Transactional REQUIRED)

→ Normally joins the same transaction within the managed context.
```

If a mandatory operation fails and the transaction is marked rollback-only, the whole unit cannot commit, even if an outer layer believes it caught the exception.

### 16.2. `REQUIRES_NEW` — Independent Transaction

```text
Outer transaction
   ├── UPDATE order
   ├── Inner service (@Transactional REQUIRES_NEW)
   │       └── INSERT audit → independent COMMIT
   └── Outer transaction → ROLLBACK
```

In this setup, the inner transaction can **commit even when the outer transaction rolls back**. This is sometimes chosen deliberately for independent logging, yet it is a bug if business rules require the audit record and the order to **exist together or vanish together**.

`REQUIRES_NEW` can require an extra connection and increase pool pressure. Never use it simply to "suppress rollback errors" without understanding data independence.

### 16.3. `NESTED` — Uses Savepoints When Supported

With supporting transaction managers/drivers, `NESTED` can use a **savepoint** inside the outer transaction. Rolling back the nested portion reverts to the savepoint; final commit still rests with the outer transaction.

Do not equate `NESTED` with `REQUIRES_NEW`:

| Characteristic | `REQUIRES_NEW` | `NESTED` using savepoint |
|---|---|---|
| Commit boundary | Separate transaction | Final commit still follows outer transaction |
| Outer rollback after inner "finishes" | Does not roll back already committed inner transaction | Can roll back inner steps still inside outer transaction |
| Infrastructure requirements | New transaction support and additional connection resources | Savepoint support and compatible transaction manager |

Never guess exact propagation behavior without checking your actual transaction manager setup.

## 17. PostgreSQL Errors Inside a Transaction: The Aborted State

An important PostgreSQL characteristic: if a statement throws an error inside an explicit transaction, the transaction usually enters a **failed/aborted state**. Subsequent ordinary SQL statements are rejected until the transaction is recovered or rolled back.

### 17.1. `CHECK` Failure Example

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 50
WHERE account_id = 1;
-- Succeeds, not yet committed.

UPDATE txn_lab_accounts
SET balance = -1
WHERE account_id = 2;
-- SQLSTATE 23514: violates CHECK(balance >= 0).

SELECT balance FROM txn_lab_accounts;
-- SQLSTATE 25P02: current transaction is aborted ...

ROLLBACK;
-- The -50 change is also discarded.
```

Notably, an error in statement 2 does not "skip statement 2 and continue to statement 3" inside the same PostgreSQL transaction. The transaction must roll back or revert to a savepoint.

### 17.2. Why `25P02` Is Not the Root Cause

`25P02` says **the transaction is already in an error state**, not what caused it initially. The root error in the example is `23514`.

When debugging, look for the **first failing statement** and its initial SQLSTATE. Fixing the later `SELECT` will not resolve `25P02`.

### 17.3. How Post-Error State Differs Under Autocommit

Outside an explicit transaction, a single failing DML statement makes **that statement fail**, and the session can proceed to run new statements in subsequent transactions. Inside an explicit transaction, the error affects the **current transaction's state** until rollback or savepoint recovery.

This is a major difference between "a failing statement" and "a multi-statement transaction in an aborted state."

## 18. `SAVEPOINT`: Who Can Handle Local Errors?

`SAVEPOINT` lets you mark a point in a transaction and undo changes after that marker rather than always aborting the entire transaction.

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 20
WHERE account_id = 1;

SAVEPOINT before_optional_step;

UPDATE txn_lab_accounts
SET balance = -1
WHERE account_id = 2;
-- CHECK error.

ROLLBACK TO SAVEPOINT before_optional_step;

-- The transaction can continue after successful recovery.
SELECT account_id, balance
FROM txn_lab_accounts
ORDER BY account_id;

ROLLBACK;
```

After `ROLLBACK TO SAVEPOINT`, changes **before the savepoint** remain in the transaction (A is 980 in the example), while the failing subsequent change is discarded. Finally, full `ROLLBACK` returns A to 1000.

### 18.1. Savepoints Do Not Turn Multi-Row Statements into Row-by-Row Inserts

A multi-row `INSERT` that violates a constraint still fails **as one statement**. `SAVEPOINT` lets the transaction recover to before the failed statement; it does not keep valid rows from inside the failed statement.

### 18.2. Savepoints Still Require Transaction Owner Coordination

When a framework manages the transaction, use savepoints through the framework/JDBC transaction API allowed in that context. Never inject manual `COMMIT`s mid-framework-transaction to "close a savepoint."

### 18.3. Do Not Mask Mandatory Business Failures

If a transfer workflow has two **mandatory** steps, rolling back to a savepoint before the credit step and then **committing the debit step** is business-incorrect. Savepoints fit **optional steps** or partial-acceptance policies, not a way to make every transaction "succeed" while missing mandatory steps.

## 19. Multiple SQL Windows and Uncommitted Data

Suppose two independent sessions connect to **the same shared table**:

```text
Session A:
BEGIN;
UPDATE bank_accounts SET balance = 900 WHERE account_id=1;
-- Uncommitted.

Session B:
SELECT balance FROM bank_accounts WHERE account_id=1;
```

In PostgreSQL's standard `READ COMMITTED` isolation level, Session B **does not read Session A's uncommitted value**; it typically sees the previously committed version, e.g. `1000` (assuming no other committed update).

After A runs `COMMIT`, a **new** `SELECT` from B under `READ COMMITTED` will generally see the new version. If B uses `REPEATABLE READ` with an already established snapshot, its result remains fixed until B's transaction ends.

### 19.1. Seeing Changes in Your Own Session Does Not Mean Committed

Session A normally **sees its own uncommitted changes**:

```text
A UPDATE balance=900
A SELECT balance → 900
```

Yet B still sees 1000 while A has not committed. Running `SELECT` again on **the same connection** only proves the state **inside the transaction**, not that it has been committed.

### 19.2. Two Tabs May Use the Same or Different Connections

An IDE may:

- Share one connection across multiple tabs.
- Allocate a separate connection per tab.
- Allocate a separate connection for running scripts.

Never infer commit status solely because two windows display different numbers. To inspect your editor's PostgreSQL backend connection:

```sql
SELECT pg_backend_pid() AS backend_pid;
```

The PID helps tell whether two queries ran on the same **backend session at the time observed**. It does not replace checking transaction/autocommit state and can change if the tool reconnects.

## 20. Transaction Isolation Is Not Autocommit

The two concepts solve two different problems:

- **Autocommit**: is a single statement or a group of statements committed at the commit boundary?
- **Isolation level**: how are concurrent transactions allowed to observe and interact with each other?

PostgreSQL example:

```sql
SHOW transaction_isolation;
SHOW default_transaction_isolation;
```

You can set isolation for a single transaction:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
-- Appropriate SELECT/UPDATE statements.
ROLLBACK;
```

Levels such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have distinct snapshot, contention, and retry rules. However, **changing isolation does not merge two independent connections into one transaction**.

### 20.1. Shared Snapshot Across Multi-Step Reads

For reports needing to read multiple tables at one logically consistent point in time, a transaction with an appropriate isolation level prevents shifting data between SELECTs.

Yet if autocommit is on and each `SELECT` runs in its own transaction, two queries can read two different snapshots even when issued back-to-back. If the business requires a shared snapshot, pick the proper transaction boundary and isolation level.

### 20.2. Higher Isolation Can Require Retries

At `SERIALIZABLE`, the database may abort a transaction due to concurrency conflicts with codes like PostgreSQL `40001`. Applications generally must **retry the entire unit of work** from the beginning per policy, not just re-run the last SQL statement.

Retries need limits and idempotency whenever external side effects are involved; never retry infinitely or send duplicate emails.

## 21. Long Transactions and `idle in transaction`

In an SQL editor, someone might run:

```sql
BEGIN;
SELECT * FROM some_table FOR UPDATE;
-- Leaves desk without COMMIT/ROLLBACK.
```

This is a dangerous operational situation. The connection keeps holding the transaction and locks while the user does nothing.

### 21.1. Possible Consequences

- Other transactions must **wait for locks**.
- Pool connections stay occupied.
- Retained old snapshots impede PostgreSQL's MVCC cleanup of obsolete row versions.
- Long-abandoned sessions create timeouts, task disruptions, and hard-to-diagnose outages.

### 21.2. Inspecting from PostgreSQL

Users with appropriate monitoring privileges can run:

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

`state='idle in transaction'` indicates a session sitting idle with an open transaction. Visibility into other sessions' details is governed by PostgreSQL monitoring privileges.

### 21.3. Using Timeouts Intentionally

In PostgreSQL:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';
-- Run required SQL commands.
ROLLBACK;
```

`SET LOCAL` applies to the current transaction. Timeouts protect against hanging operations or excessive waits, though **they do not prove SQL is business-safe**.

PostgreSQL also offers `idle_in_transaction_session_timeout` to terminate sessions that open a transaction and sit idle too long. Settings and thresholds should be chosen with operations teams, as overly aggressive timeouts can interrupt valid work.

### 21.4. Timeouts Are Not "Automatic Commit"

When a session is terminated by timeout or disconnect while a transaction is uncommitted, its uncommitted changes are not saved as a successful commit. Still, never rely on disconnection as a deliberate rollback strategy; close transactions explicitly and diagnose disconnects occurring around commit time.

## 22. DDL, Autocommit, and Differences Across DBMSs

Not all DBMSs handle DDL commands (`CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`) the same way.

### 22.1. PostgreSQL Has Many Transactional DDL Operations

In PostgreSQL, you can test with a temporary table:

```sql
BEGIN;

CREATE TEMP TABLE txn_lab_rollback_ddl (
    id INTEGER PRIMARY KEY
);

INSERT INTO txn_lab_rollback_ddl (id) VALUES (1);

ROLLBACK;
```

When the transaction rolls back, both creating the temp table and inserting the row inside the transaction are undone per PostgreSQL mechanics in this example.

However, certain PostgreSQL commands **are disallowed inside a transaction block**, such as `VACUUM` or `CREATE INDEX CONCURRENTLY` per their rules.

### 22.2. MySQL Has Implicit Commits on Many DDLs

In MySQL, many DDL statements trigger an **implicit commit** before/after execution per DBMS rules, differing from PostgreSQL's typical transactional DDL model.

Therefore, never take the fact:

```text
"CREATE TABLE rolls back in PostgreSQL"
```

and extrapolate:

```text
"Every CREATE/ALTER/DROP on every database rolls back."
```

When writing migrations or cross-DBMS scripts, know the exact DBMS, engine, version, commands, and supported transaction boundaries.

### 22.3. Autocommit Varies by Tool and System

| System or Environment | What to Remember |
|---|---|
| PostgreSQL via `psql` | `psql` defaults to autocommit; `BEGIN` opens an explicit transaction; `\set AUTOCOMMIT` is a client command |
| PostgreSQL via JDBC | JDBC mode controlled via `Connection`; frameworks/pools may manage it |
| MySQL | Has session/server `autocommit` variable; DDL and storage engines have specific rules |
| SQL Server | Has autocommit plus implicit/explicit transactions with settings like `IMPLICIT_TRANSACTIONS` |
| Oracle Database | DML commits per session boundary; many DDLs trigger implicit commit; tools may offer client-side autocommit |
| GUI clients | UI "Auto-commit" and "Run script" modes are tool behaviors and must be verified individually |

Only when you know the exact environment can you state **with certainty** when an operation committed.

## 23. Signals for Verifying How Transactions Are Managed

Useful diagnostic checks:

### 23.1. In JDBC

```java
System.out.println(connection.getAutoCommit());
System.out.println(connection.getTransactionIsolation());
```

These two values describe **that specific Connection** at the moment called. They do not prove every repository in the application uses that same connection.

For real-world troubleshooting, add controlled logging:

```text
requestId=...
transactionBoundary=TransferService.transfer
connectionIdentifier=...  (do not log secrets)
autocommitAtEntry=...
rowsDebited=1
rowsCredited=1
commitOutcome=SUCCESS
```

Never log passwords, sensitive connection strings, personal data, or unmasked statement parameters where restricted.

### 23.2. In a PostgreSQL Session

```sql
SELECT pg_backend_pid();
SHOW transaction_isolation;
```

`pg_backend_pid()` helps observe the backend session. `SHOW transaction_isolation` reports the isolation level, **not directly who clicks commit**. Avoid using `txid_current()` as an autocommit probe because calling it can allocate/assign a transaction ID and does not reveal application-layer transaction ownership.

### 23.3. Commit/Rollback Button State in SQL Editors

Watching the UI helps, yet is insufficient if:

- The tool uses a separate connection to run parts of a script.
- The script contains an explicit `COMMIT`.
- Auto-commit is toggled mid-execution.
- Reconnection occurs after a timeout.

A safe test is to **create/modify one row in a test table**, read on the same session, roll back, and read again; then test the equivalent flow in the exact tool mode you plan to use. Never test using production data.

## 24. When an Operation Spans Multiple Databases or Services

A local transaction on one PostgreSQL connection **does not automatically cover**:

- Another PostgreSQL database over a separate connection.
- A MySQL database.
- An external payment API.
- Emails, files, or HTTP callbacks.
- A message published to a broker.

Example:

```text
Money Transfer Service
    ├── UPDATE ledger in PostgreSQL   → uncommitted
    ├── Call partner API              → succeeds outside DB
    └── ROLLBACK PostgreSQL           → partner API does not auto-cancel
```

### 24.1. Why Use an Outbox?

If an event must be published after updating an order, a common pattern is:

```text
PostgreSQL Transaction
    ├── UPDATE orders
    └── INSERT outbox_events
    └── COMMIT

Separate worker reads committed outbox
    └── sends message to external system
```

Within the database transaction, the order update and the **intent to emit an event** commit together. Post-commit, the worker sends the event and handles retries and idempotency.

An outbox does not make the message broker part of the local transaction; it avoids scenarios where an order is saved without a reliable record to emit the event.

### 24.2. Sagas and Compensating Actions

For workflows spanning multiple independent services, another model is a **saga**: each step runs its own transaction, paired with **compensating actions** when a subsequent step fails.

```text
Reserve Seat → Process Payment → Issue Ticket
                   │
                   └── Failure → may require canceling reservation / refunding
```

Compensation is not an SQL rollback of one transaction. It is a **new business action** with its own failures, concurrency, and idempotency requirements.

### 24.3. Distributed Transactions Are a Separate Problem

Some systems support distributed transactions / two-phase commit within specific limits. Never assume a local Spring/JDBC transaction automatically spans multiple databases and external APIs. That requires specialized coordination infrastructure with distinct operational trade-offs.

## 25. One Command Succeeding Does Not Mean the Whole Job Succeeded

In an SQL editor or Java, you might see several "green" signals:

```text
UPDATE 1
INSERT 1
executeUpdate() returned 1
persist() returned
flush() returned
RETURNING yielded one row
```

Each signal confirms only **part** of the process.

### 25.1. Distinguishing Milestones

| Milestone | What Is Proven | What Is Not Yet Proven |
|---|---|---|
| Statement runs without error | SQL raised no runtime error | Right target, right row count, durable commit |
| `UPDATE 1` | One row counted as affected | That it was the right ID or value actually changed |
| `RETURNING` one row | Row directly affected by the statement | Transaction committed; cascaded tables unaffected |
| ORM `flush()` | SQL may have been sent to DB | Commit finished |
| `commit()` returns success | Database confirmed commit per protocol | External systems finished, or replicas synced |
| Reading back from replica | Replica sees some state | That it is the latest state on primary |

### 25.2. When Connection Drops Right at Commit Time

Suppose:

```text
Application sends COMMIT
       ↓
Connection drops before response arrives
```

The application cannot know whether the database received and finished the commit. Never conclude **success** or **failure** with certainty purely from a network error.

If the operation can be retried, use an **idempotency key** or unique request identifier along with status reconciliation by that key. This is critical for money transfers, order placement, payments, and notifications.

## 26. Common Mistakes About Transaction Ownership

| Misconception or Practice | Risk | Proper Approach |
|---|---|---|
| "There's a `ROLLBACK` at the end of the file, so earlier commands cancel" | Earlier commands may have autocommitted | Open transaction before running; verify tool mode |
| "One SQL file = one transaction" | Script may run and commit statement by statement | Use `BEGIN` or a suitable single-transaction option |
| "All SQL in one Java method shares one transaction" | Repositories may borrow different connections | Share one JDBC Connection or properly use a transaction manager |
| "One HTTP request is one transaction" | HTTP and DB transactions have different scopes | Set boundaries at the service/data layer |
| "`setAutoCommit(false)` puts other connections in the same transaction" | State belongs to that specific Connection | Ensure operations use the same transaction context |
| "Disabling autocommit means no need to commit/rollback" | Hanging transactions, held locks, discarded changes on close | End every path with commit/rollback |
| "`setAutoCommit(true)` just cleans up the connection" | Can commit an active open transaction | Commit/rollback first, then restore config per contract |
| "`@Transactional` always works on `this.method()`" | Bypasses proxy in standard proxy setups | Place boundary on proxied calls or use `TransactionTemplate` |
| "`@Transactional` rolls back all checked exceptions" | Common default does not do this | Configure appropriate rollback rules |
| "Catching an error and returning normally still rolls back" | Framework may commit unless marked rollback-only | Rethrow or mark rollback-only per policy |
| "Let each repository commit to be safe" | Breaks the service's overarching transaction | One component owns commit authority |
| "`REQUIRES_NEW` is just like `NESTED`" | Inner commit is independent of outer transaction | Pick propagation by exact semantics |
| "`flush()` means data is committed" | ORM only sends SQL; transaction remains open | Wait for transaction manager confirmation |
| "`RETURNING` means data is durably saved" | Transaction can still roll back or fail commit | Verify commit |
| "`UPDATE ... WHERE` returning 0 rows is an SQL error" | 0 rows is usually valid SQL | Check row counts per business rules |
| "Error inside `BEGIN` allows continuing normally" | PostgreSQL transaction aborted, `25P02` errors | `ROLLBACK` or `ROLLBACK TO SAVEPOINT` |
| "Two SQL editor tabs always share one transaction" | Tabs may use separate connections | Check session and mode |
| "Temp tables test cross-connection reads" | PostgreSQL TEMP exists only per session | Use shared test tables when needed |
| "Higher isolation merges all connections into one transaction" | Isolation and transaction boundaries are distinct | Design connection/context properly |
| "Closing a connection is a guaranteed rollback" | Driver/pool behaviors vary | Call rollback explicitly before close |
| "SQL transactions automatically roll back sent emails" | External effects are outside local transactions | Outbox, idempotency, sagas |
| "DDL rolls back on every DB" | Many DBs implicitly commit DDLs | Check exact DBMS and command |
| "Green result means all business steps succeeded" | Steps may be missing, wrong target, or uncommitted | Verify invariants, row counts, and commit outcome |

## 27. Guided Hands-On Practice

The examples below run on `txn_lab_accounts` in **one PostgreSQL session**. Because several scenarios intentionally commit or trigger errors, open a **fresh practice session** and recreate the tables whenever you want the clean baseline state.

### 27.1. Experiment A — Seeing New Values Before Commit

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 70
WHERE account_id = 1
RETURNING account_id, balance;
-- 930.

SELECT balance
FROM txn_lab_accounts
WHERE account_id = 1;
-- 930 within the same transaction.

ROLLBACK;

SELECT balance
FROM txn_lab_accounts
WHERE account_id = 1;
-- 1000, if starting from baseline data.
```

Observation: reading `930` inside the transaction **is not proof of commit**.

### 27.2. Experiment B — Commit First, Then Rollback

In the **practice TEMP table**:

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 70
WHERE account_id = 1;

COMMIT;

ROLLBACK;  -- Does not undo the committed transaction.

SELECT balance
FROM txn_lab_accounts
WHERE account_id = 1;
-- 930.
```

Key point: `ROLLBACK` applies only to the **currently open transaction**; the earlier commit already ended that transaction.

### 27.3. Experiment C — SQL Error Inside a Transaction

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 30
WHERE account_id = 1;

UPDATE txn_lab_accounts
SET balance = -1
WHERE account_id = 2;
-- Violates CHECK.

SELECT * FROM txn_lab_accounts;
-- PostgreSQL may report 25P02 because transaction is aborted.

ROLLBACK;
```

The first error is a **constraint violation**; `25P02` is merely a symptom of the transaction already being in a failed state.

### 27.4. Experiment D — Savepoint and an Optional Step

```sql
BEGIN;

UPDATE txn_lab_accounts
SET version_no = version_no + 1
WHERE account_id = 1;

SAVEPOINT optional_job;

UPDATE txn_lab_accounts
SET balance = -1
WHERE account_id = 2;
-- CHECK failure.

ROLLBACK TO SAVEPOINT optional_job;

SELECT account_id, balance, version_no
FROM txn_lab_accounts
ORDER BY account_id;

ROLLBACK;
```

`SAVEPOINT` lets the transaction recover to continue after an error, yet **does not give the transaction an independent commit**.

### 27.5. Experiment E — `UPDATE 0` Without SQL Error

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance + 100
WHERE account_id = 999
RETURNING account_id, balance;
-- 0 rows.

ROLLBACK;
```

A transfer application must treat **target account not found** as a business failure and abort the entire transaction even though SQL raised no exception.

## 28. Self-Practice Exercises

For each exercise, identify: **who owns the transaction**, **how many transactions are created**, **when commit happens**, **which changes can be rolled back**, and **what signals must be checked**. Questions referencing the practice tables assume initial state A=1000, B=500.

### Exercise 1 — Does Autocommit Mean Skipping Transactions?

An SQL client has autocommit enabled. The user runs:

```sql
UPDATE txn_lab_accounts
SET balance = balance - 100
WHERE account_id = 1;
```

Does the SQL statement still guarantee statement-level atomicity? When is the statement committed?

### Exercise 2 — Two Independent Statements

Autocommit is on. Statement 1 deducts 100 from A successfully; statement 2 tries to credit nonexistent account 999, returning 0 rows. What is the final total? Why can't a `ROLLBACK` issued afterward fix it automatically?

### Exercise 3 — One Transaction

Write `BEGIN` with two `UPDATE`s transferring 100 from A to B; verify each statement returns exactly one row and the resulting total is 1500. End with `ROLLBACK` to restore the original state.

### Exercise 4 — Difference Between 0 Rows and an SQL Exception

Compare:

```sql
UPDATE txn_lab_accounts SET balance = balance + 10
WHERE account_id = 999;
```

and:

```sql
UPDATE txn_lab_accounts SET balance = -1
WHERE account_id = 2;
```

On the baseline data, which normally returns 0 rows without error? Which violates a constraint?

### Exercise 5 — Transaction Ownership

A Java service obtains connection A to debit, while another repository obtains connection B to credit. Only A calls `setAutoCommit(false)`. If B autocommitted, does rolling back A undo B's write?

### Exercise 6 — `setAutoCommit(true)`

A JDBC snippet calls `setAutoCommit(false)`, updates data, and then calls `setAutoCommit(true)` without calling `commit()`/`rollback()` first. Why is this not a safe "cleanup" pattern?

### Exercise 7 — Editor in Manual Mode

An SQL editor has auto-commit disabled. A user runs `UPDATE` and sees 1 row affected. What must the user confirm before clicking Commit? What should they do if they do not want to keep the change?

### Exercise 8 — An SQL File Is Not a Transaction

A file contains three `UPDATE` statements, and the second errors. Why does merely clicking "Run script" not prove the entire file rolled back? Explain how to run `psql` so it stops on error and wraps the file in one transaction when commands permit.

### Exercise 9 — `25P02`

In PostgreSQL:

```sql
BEGIN;
UPDATE txn_lab_accounts SET balance = -1 WHERE account_id = 2;
SELECT * FROM txn_lab_accounts;
```

Why does the `SELECT` also error? Which command must run next if there is no savepoint?

### Exercise 10 — Savepoint

An optional step inside a transaction errors. Write SQL using `SAVEPOINT` and `ROLLBACK TO SAVEPOINT` to continue, then `ROLLBACK` the whole transaction at the end. Were changes before the savepoint committed independently?

### Exercise 11 — JDBC Row Count

In Java, the destination account update's `executeUpdate()` returns `0`. If the workflow requires exactly one destination account, what must the application do before `commit()`?

### Exercise 12 — Internal `@Transactional` Calls

In Spring, `handle()` calls `this.saveWithTransaction()` on the same object; `saveWithTransaction()` has `@Transactional`. Why might the transaction not activate as expected under proxy-based management?

### Exercise 13 — Checked Exceptions

A Spring `@Transactional` service throws a checked exception after inserting a record. Can you assume by default that the transaction rolls back? Give one way to configure rollback when business rules demand all-or-nothing.

### Exercise 14 — Catch and Swallow

A `@Transactional` service creates an order successfully; deducting inventory throws a business error, yet the exception is caught and only logged. What can happen if the method returns normally?

### Exercise 15 — `REQUIRES_NEW`

A parent service opens a transaction, calls a `REQUIRES_NEW` child service to write an audit log and commit, and then the parent rolls back. Must the audit record roll back with the parent? Why must this be treated as a deliberate business policy?

### Exercise 16 — `NESTED` vs. `REQUIRES_NEW`

In an environment supporting savepoint-based nested transactions, describe one critical difference between `NESTED` and `REQUIRES_NEW`.

### Exercise 17 — `flush` in an ORM

`EntityManager.flush()` succeeds inside an uncommitted transaction. Can you say the data is durably persisted? What happens if the transaction rolls back later?

### Exercise 18 — Reading from Another Session

Session A updates a shared table inside an uncommitted transaction. Session B under `READ COMMITTED` reads the same row. Can B see the new uncommitted value? Why can't Section 4's `TEMP` table be used directly across two connections for this experiment?

### Exercise 19 — Long Transactions

An employee runs `BEGIN; SELECT ... FOR UPDATE;` in an SQL editor and leaves their desk for 30 minutes. List three potential impacts and mitigation measures.

### Exercise 20 — Uncertain Commit

An application sends `COMMIT` and loses connectivity before receiving a response. Can it conclude for certain that the transaction was not saved? How should retries be designed for a transfer request?

### Exercise 21 — Autocommit and DDL

Why should you not infer from "DDL can roll back in PostgreSQL" that `CREATE/ALTER/DROP` always rolls back in MySQL or other DBMSs?

### Exercise 22 — Side Effects Outside the Database

A service updates an order in a transaction and sends an email before committing. Later the transaction rolls back. Is the email automatically recalled? Describe a design pattern that improves reliability.

### Exercise 23 — Who Coordinates Repositories?

A Spring service creates an order, inserts lines, deducts stock, and writes an outbox record. If each repository commits on its own, what problem occurs when step three fails? Propose where the transaction boundary belongs.

### Exercise 24 — Verifying Multiple Statements

Build a minimum checklist for a JDBC transfer: validating amount, source/destination, affected row counts, commit outcome, connection closing, and logging/reconciliation. Why is checking `executeUpdate() returned 1` on **just one statement** insufficient?

<details>
<summary>Answer Key and Hints</summary>

**Exercise 1:** Yes. The statement still has atomicity over transactional data modifications. When autocommit is on and no explicit transaction governs it, a successfully completed statement is autocommitted per JDBC/client/database mechanics.

**Exercise 2:** A=900, B=500, total=1400. Statement 1 committed separately; statement 2 returned 0 rows without an SQL error. `ROLLBACK` after commit cannot undo an already finished transaction.

**Exercise 3:**

```sql
BEGIN;

UPDATE txn_lab_accounts
SET balance = balance - 100
WHERE account_id = 1 AND balance >= 100
RETURNING account_id, balance;

UPDATE txn_lab_accounts
SET balance = balance + 100
WHERE account_id = 2
RETURNING account_id, balance;

SELECT SUM(balance) AS total_balance
FROM txn_lab_accounts;
-- 1500 if both UPDATEs affected one row.

ROLLBACK;
```

If either `UPDATE` returns 0 rows, you must roll back the entire transaction instead of committing.

**Exercise 4:** `UPDATE ... account_id=999` returns 0 rows and is not an SQL error. `UPDATE balance=-1` violates `CHECK(balance>=0)`, typically raising SQLSTATE `23514` in PostgreSQL.

**Exercise 5:** No. Because B committed on connection B, rolling back connection A does not undo B's write. Two local connections do not share a transaction automatically.

**Exercise 6:** Per the JDBC contract, switching autocommit from false to true can **commit the current transaction**. To cancel, call `rollback()` explicitly before changing modes or returning the connection per management rules.

**Exercise 7:** Verify the connection, target IDs, row counts, new values, related tables, transaction state, and business intent. If invalid, click `Rollback` on the right connection; never click Commit purely because 1 row was affected.

**Exercise 8:** The tool may run statements individually with autocommit or continue past errors. With `psql`, use `psql -X -v ON_ERROR_STOP=1 -1 -f batch.sql` provided commands are transaction-safe and the script has no conflicting transaction control.

**Exercise 9:** The `UPDATE` violating CHECK puts the PostgreSQL transaction into an aborted state. The next `SELECT` reports `25P02`. Without a savepoint, run `ROLLBACK` to exit and discard the transaction.

**Exercise 10:**

```sql
BEGIN;
UPDATE txn_lab_accounts SET version_no = version_no + 1
WHERE account_id = 1;
SAVEPOINT optional_step;
UPDATE txn_lab_accounts SET balance = -1
WHERE account_id = 2;
-- CHECK failure.
ROLLBACK TO SAVEPOINT optional_step;
ROLLBACK;
```

Changes before the savepoint **were not committed independently**; rolling back the entire transaction still discards them.

**Exercise 11:** Detect the missing target account, throw a business error or explicitly roll back the transaction **before commit**. Never equate "SQL did not throw" with business success.

**Exercise 12:** Calling `this.method()` on the same object typically bypasses the Spring proxy in proxy-managed setups. The annotation is not intercepted along that call path; invoke through a managed bean or use an appropriate transaction mechanism.

**Exercise 13:** No. Spring's common default policy rolls back only on runtime exceptions/Errors, not checked exceptions. Use `@Transactional(rollbackFor = Exception.class)` if business-appropriate, or a more specific rollback rule.

**Exercise 14:** If the framework sees the method exit normally and the transaction was not otherwise marked rollback-only, it may commit order creation even though stock was not deducted. Propagate the error or mark rollback per policy.

**Exercise 15:** Not necessarily. `REQUIRES_NEW` runs in its own transaction; the audit step may already have committed independently when the parent rolls back. Choose this only when an audit record existing independently of the order is acceptable.

**Exercise 16:** `NESTED` uses a savepoint inside the outer transaction when supported; outer rollback cancels nested work too. `REQUIRES_NEW` is an independent transaction that can commit first regardless of outer rollback.

**Exercise 17:** No. Flush pushes SQL to the DB without ending the transaction. If rollback happens afterward, uncommitted transactional data changes are undone.

**Exercise 18:** Under PostgreSQL `READ COMMITTED`, B does not read A's uncommitted changes; it sees the previously committed version. `TEMP` tables belong solely to the creating session so B cannot see them; use a shared regular table in a test environment.

**Exercise 19:** Holds locks, occupies a pool connection, retains old snapshots blocking MVCC cleanup, and causes timeouts. Mitigations: keep transactions short, finish with commit/rollback, configure timeouts and monitor `idle in transaction`, and enforce disciplined operations.

**Exercise 20:** No. The commit may have finished while the response was lost. Use an idempotency key, look up status by operation ID, and perform bounded retries of the whole unit to avoid a second transfer.

**Exercise 21:** DBMSs and DDL commands differ in transactional rules; MySQL implicitly commits many DDLs, whereas PostgreSQL supports transactional DDL for many—though not all—commands. Check docs for the exact DBMS, version, and command.

**Exercise 22:** No. Email is an external side effect outside the DB transaction. Write an outbox event inside the order-update transaction, and let a worker send the email after commit with retries and idempotency.

**Exercise 23:** Repositories committing on their own leave order/lines saved when stock fails, leaving partial data. Place the transaction boundary at the order-orchestrating service and let repositories participate in that transaction manager.

**Exercise 24:** Validate positive amount and distinct source/destination; share one Connection/transaction; debit with balance guard and assert 1 row; credit and assert 1 row; verify invariants; write log/outbox as required; commit cleanly; roll back on all errors; return clean connection to pool; support idempotency/reconciliation on disconnect. `executeUpdate()==1` on **one** statement says nothing about the remaining statements or commit.

</details>

## 29. Checklist When Designing or Operating a Transaction

Before changing SQL or transaction settings, ask yourself:

1. **Which steps form one business unit?** A single SQL command, multiple DMLs, multiple repositories, or multiple services?
2. **Who owns the transaction boundary?** SQL editor operator, JDBC caller, Spring transaction manager, JTA, or job framework?
3. **Which connections participate?** Are all statements bound to **the same transaction context**?
4. **What is the actual autocommit state?** Read it from the active connection/client rather than assuming theory defaults.
5. **When does the transaction start?** Via `BEGIN`, `setAutoCommit(false)`, proxied `@Transactional`, or another mechanism?
6. **What counts as failure?** SQL exceptions, `UPDATE 0`, missing business steps, commit-time constraint errors?
7. **Who performs rollback?** Are all exceptions, timeouts, and 0-row outcomes handled?
8. **Is anyone committing too early?** Could a repository, ORM, or helper commit before the service finishes?
9. **Are there side effects outside the DB?** Do emails/APIs/brokers need an outbox, saga, or compensation?
10. **Are isolation and locking appropriate?** Do you need a shared snapshot, lost-update prevention, or retry handling?
11. **Is the transaction too long?** Is it waiting on UI/HTTP/files and leaving sessions `idle in transaction`?
12. **Was the commit outcome confirmed?** If connectivity drops at commit, is there an operation ID and reconciliation path?

### 29.1. Short Decision Diagram

```text
Do multiple SQL statements need to succeed together?
                │
        ┌───────┴────────┐
        │                │
       NO               YES
        │                │
  Autocommit may     Pick transaction owner
  suffice for one        │
  standalone command     ▼
                  Same local DB?
                         │
                ┌────────┴─────────┐
                │                  │
               YES                 NO
                │                  │
        JDBC connection or      Outbox / saga /
        framework transaction   distributed coordination
        manager                 per design
                │
                ▼
       Check row counts, invariants
                │
      ┌─────────┴─────────┐
      │                   │
    VALID              WRONG/ERROR
      │                   │
   COMMIT              ROLLBACK
      │                   │
      ▼                   ▼
  Confirm commit      Report error, handle retry
  and audit           based on root cause
```

## 30. Summary

**Autocommit** is not about "whether SQL has transactions"; it is about whether the **commit boundary** is automatically placed around each statement or managed by a coordinator across a group of statements.

**Transaction ownership** is the single most critical question when moving from standalone SQL to real applications:

- In **SQL editors**, statement/script execution mode and Commit/Rollback controls determine operation scope.
- In **raw JDBC**, the specific `Connection` and caller code own `setAutoCommit`, `commit`, and `rollback`.
- In **Spring/ORMs**, the configured transaction manager is normally the owner; repositories must not commit prematurely against service boundaries.
- Across **multiple connections or external services**, one local transaction does not automatically cover everything.

**Three rules to remember:**

1. **A file, a Java method, or an HTTP request is not automatically a transaction.** Identify the real boundaries and connections.
2. **Only one component should decide commit/rollback for a unit of work**, handling both SQL errors and business failures such as `UPDATE 0`.
3. **Never declare success merely because a statement finished running.** Verify mandatory steps, row counts, transaction state, and commit outcome.

Mastering these three rules helps prevent "thought I rolled back yet the data is still there," "thought I committed yet the data vanished," and "a multi-SQL service saved only half the work"—while enabling clean, verifiable, and recoverable SQL transactions.
