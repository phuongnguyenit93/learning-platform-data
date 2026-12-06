# Dirty Reads, Non-Repeatable Reads, and Phantom Reads in JDBC

## 1. Why Is Transaction Isolation Needed?

A Java application using **JDBC (Java Database Connectivity)** to access a relational database typically serves many users concurrently. For example, employee A updates an account balance while employee B generates a report; or one process inserts orders while another counts eligible orders for a promotion. If transactions interleave, the data a transaction reads can change between SQL statements.

**Isolation** is one of the four ACID properties. It defines how changes and results of concurrent transactions are observed, balancing consistency and concurrency. Three classic phenomena must be distinguished:

1. **Dirty read:** reading a change that another transaction has *not yet committed*.
2. **Non-repeatable read:** re-reading the same row and receiving a different value because another transaction *committed* a change to that row.
3. **Phantom read:** re-running a query with a *filter condition* and seeing the set of matching rows change because another transaction *committed* an insert, delete, or modification of rows matching the condition.

These phenomena can arise even when the SQL is valid and every individual read/write operation is correct. Therefore, JDBC developers need to understand them in order to set transaction boundaries and choose an appropriate isolation level, rather than merely checking whether `SELECT` or `UPDATE` executed successfully.

## 2. Sample Data and How to Read the Scenarios

Suppose there are two tables in a test database:

```sql
CREATE TABLE demo_accounts (
    id BIGINT PRIMARY KEY,
    balance INTEGER NOT NULL
);

CREATE TABLE demo_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL
);

INSERT INTO demo_accounts (id, balance) VALUES (1, 100);
INSERT INTO demo_orders (id, customer_id, amount) VALUES
    (1001, 42, 1500.00),
    (1002, 42, 2000.00);
```

`balance` is an illustrative integer value; in real monetary domains, appropriate data types and storage units should be designed. The scenarios below start from the initial sample data and are **independent of one another**; the data must be restored between test runs. They use two database connections, denoted `T1` and `T2`, each operating a transaction. Statements on the two connections execute in the chronological order described in the table.

```mermaid
flowchart LR
    A[Java Application] --> B[JDBC Connection T1]
    A --> C[JDBC Connection T2]
    B --> D[(Database)]
    C --> D
```

Two `Connection` instances are required to reproduce two independent transactions. Two `Statement` objects created from the *same* `Connection` share that connection's transaction state, so they are not equivalent to two concurrent transactions.

## 3. Dirty Read — Reading Uncommitted Data

A **dirty read** occurs when `T2` sees a value written by `T1` **before `T1` commits**. If `T1` rolls back, the value `T2` saw never became a confirmed state of the database.

Suppose account `id = 1` has `balance = 100`:

| Order | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | `BEGIN` | |
| 2 | `UPDATE demo_accounts SET balance = 50 WHERE id = 1;` | |
| 3 | *Uncommitted* | `BEGIN` at `READ UNCOMMITTED` |
| 4 | | `SELECT balance FROM demo_accounts WHERE id = 1;` → **may receive `50`** |
| 5 | `ROLLBACK` | |
| 6 | Confirmed value remains `100` | T2 used a value that no longer exists |

This is a dangerous situation if T2 uses `50` to calculate a bonus, check a credit limit, or make a business decision that cannot be automatically reversed. **T1 rolling back** makes `50` a *dirty* value for T2.

Key point: `T2` sees an **uncommitted change**, not merely newer data. Under the standard model, the `READ COMMITTED` isolation level and above do not allow dirty reads.

> **DBMS-dependent note:** The table only illustrates a situation that *can happen* at `READ UNCOMMITTED`. For instance, PostgreSQL accepts a `READ UNCOMMITTED` request but executes it with `READ COMMITTED` behavior, so a dirty read cannot be reproduced this way. Some other DBMSs may allow it. JDBC defines isolation level names, while specific behavior depends on what the DBMS and driver support.

## 4. Non-Repeatable Read — Reading the Same Row Twice Yields Two Values

A **non-repeatable read** occurs when a transaction `T1` reads a row, then another transaction `T2` **commits** a change to that row, and `T1` reads that row again and receives a different value.

Example at `READ COMMITTED` in many DBMSs:

| Order | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | `BEGIN` | |
| 2 | `SELECT balance FROM demo_accounts WHERE id = 1;` → **`100`** | |
| 3 | | `BEGIN` |
| 4 | | `UPDATE demo_accounts SET balance = 80 WHERE id = 1;` |
| 5 | | `COMMIT` |
| 6 | `SELECT balance FROM demo_accounts WHERE id = 1;` → **`80`** | |
| 7 | `COMMIT` or `ROLLBACK` the read transaction | |

Here `80` is a **committed** value, so this is **not a dirty read**. The problem is that two reads of the same row within the *same transaction T1* no longer produce the same result.

A report that checks the opening balance, performs some calculations, and then reads the closing balance could be based on two different data states. If the business logic needs a stable view throughout the transaction, an appropriate isolation or locking strategy must be chosen.

Note that if `T1` commits after the first read and opens a new transaction for the second read, receiving two different values is **not** a non-repeatable read under the definition above: the two reads already belong to two separate transactions.

## 5. Phantom Read — Phantom Rows Changing the Result Set

A **phantom read** occurs when `T1` executes a query selecting a set of rows matching a condition, `T2` commits a change that causes one or more rows to appear in or disappear from that set, and then `T1` re-runs the **same query within the same transaction** and receives a different result set.

Suppose T1 counts orders for customer `42` with `amount >= 1000`:

```sql
SELECT id
FROM demo_orders
WHERE customer_id = 42 AND amount >= 1000
ORDER BY id;
```

The first time, T1 sees `1001`, `1002`. A scenario at `READ COMMITTED` may unfold as follows:

| Order | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | `BEGIN` | |
| 2 | Run the query above → **`[1001, 1002]`** | |
| 3 | | `BEGIN` |
| 4 | | `INSERT INTO demo_orders (id, customer_id, amount) VALUES (1003, 42, 1200.00);` |
| 5 | | `COMMIT` |
| 6 | Re-run the same query → **`[1001, 1002, 1003]`** | |
| 7 | Result now includes row `1003` | |

The new row appearing in the second result is called a **phantom**. It does not necessarily have to be a newly created record: if `T2` deletes a row that satisfied the condition, or updates values so that a row starts or stops satisfying the condition, the result set can also change.

Unlike a non-repeatable read, the focus here is the **set of rows matching a predicate**, such as `WHERE amount >= 1000`, rather than just tracking the value of a specific row. Common situations include counting records, pagination, checking price ranges, calculating group totals, or issuing promotions based on a filtered set of records.

## 6. Quick Comparison of the Three Phenomena

| Phenomenon | What does transaction T2 do? | What does T1/T2 observe? | Distinguishing characteristic |
| --- | --- | --- | --- |
| **Dirty read** | T1 writes but **has not committed**, T2 reads that change. | T2 may see a value that is later rolled back by T1. | Reading **uncommitted data**. |
| **Non-repeatable read** | T2 updates or deletes a row and then **commits**. | T1 re-reads the same row within one transaction and gets a different result. | **Same row**, different value/state between two reads. |
| **Phantom read** | T2 inserts, deletes, or modifies rows and then **commits**. | T1 re-runs a conditional query and sees the set of rows change. | **Same filter condition**, different set of matching rows. |

```mermaid
flowchart TD
    A{Is the value T2 read from an uncommitted UPDATE?}
    A -->|Yes| B[Dirty read]
    A -->|No| C{Does one transaction re-read data after another transaction commits?}
    C -->|Same row changed value| D[Non-repeatable read]
    C -->|Set of rows matching WHERE changed| E[Phantom read]
    C -->|No| F[Insufficient evidence to conclude any of the three phenomena]
```

In practice, the same execution schedule can exhibit multiple forms of change, especially when a query selects many rows. When analyzing, ask **whether the read value has been committed**, **whether the object being compared is a single row or a set of rows**, and **whether both reads are in the same transaction**.

## 7. What Do Isolation Levels in JDBC Mean?

JDBC defines isolation level constants in `java.sql.Connection`. The following table describes the **standard classification commonly used for learning**, where "Possible" means the level is not required to prevent the corresponding phenomenon, not that it will occur on every run.

| JDBC Isolation Level | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | **Possible** | **Possible** | **Possible** |
| `TRANSACTION_READ_COMMITTED` | No | **Possible** | **Possible** |
| `TRANSACTION_REPEATABLE_READ` | No | No | **Possible** per standard classification |
| `TRANSACTION_SERIALIZABLE` | No | No | No |

Each level strengthens data observation guarantees; however, the table **does not replace the documentation of the actual DBMS**:

- **PostgreSQL** implements `READ UNCOMMITTED` with behavior equivalent to `READ COMMITTED`. PostgreSQL's `REPEATABLE READ` is snapshot-based and therefore also prevents phantom reads in appropriate queries, stronger than the minimum in the standard classification. `SERIALIZABLE` may report a serialization failure, requiring a retry of the entire transaction.
- **MySQL InnoDB** uses MVCC and different lock types for consistent reads and locking reads. Under `REPEATABLE READ`, normal snapshot read queries generally do not see phantoms from inserts committed after the snapshot, but observed behavior can differ for locking queries or update statements. Refer to the documentation on consistent reads, next-key locks, and isolation by version.
- **SQL Server** has locking and row versioning options, including `SNAPSHOT` or `READ_COMMITTED_SNAPSHOT` mode depending on configuration. Actual results depend on the isolation level and database options.

`TRANSACTION_NONE` is also a JDBC constant, indicating that transactions are not supported; **it is not one of the four isolation levels used to address the phenomena above**. Before choosing a level, check whether the driver/DBMS supports it via `DatabaseMetaData.supportsTransactionIsolationLevel(...)` or handle `SQLException` when setting it.

### A High Isolation Level Does Not Automatically Make All Business Logic Correct

Even when a DBMS prevents these three read phenomena, the program must still consider **lost updates** (overwriting another transaction's changes), **write skew** (transactions reading a condition together and then writing different rows, violating an invariant), lock contention, deadlocks, and data constraints. One cannot conclude that "no dirty/non-repeatable/phantom reads" means the system is immune to all concurrency bugs.

The `SERIALIZABLE` level aims to ensure that the result of accepted transactions is equivalent to some serial execution order. Depending on the DBMS, the system may block using locks or abort a conflicting transaction for the application to retry. Therefore, this level usually requires an appropriate error-handling strategy rather than merely changing a Java constant.

## 8. Setting the Isolation Level via JDBC

In JDBC, **the isolation level is a property of `Connection`**. To control a transaction, an application typically disables auto-commit and only commits or rolls back after completing the business logic:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public class IsolationConfiguration {
    public static void process(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            int target = Connection.TRANSACTION_REPEATABLE_READ;
            if (!connection.getMetaData()
                    .supportsTransactionIsolationLevel(target)) {
                throw new SQLException("Muc co lap khong duoc database ho tro");
            }

            // Select isolation before the transaction starts.
            connection.setTransactionIsolation(target);
            connection.setAutoCommit(false);

            try {
                // Execute the SQL statements of the same business operation here.
                // All statements must use this same connection.
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

In the example above, `DataSource` provides the connection, `setTransactionIsolation` selects the isolation level, and `setAutoCommit(false)` allows grouping multiple SQL statements into one transaction. `commit()` confirms changes, and `rollback()` discards uncommitted work when an error occurs. `try-with-resources` ensures `close()` is called; when using a pool, this usually returns the connection to the pool.

With a connection pool, changing the isolation configuration per business operation requires **rules to restore the connection state** before returning it to the pool, or letting the pool/framework manage restoration. A subsequent transaction may reuse the same physical connection. Do not arbitrarily change isolation while a transaction is active; configure it beforehand, according to the DBMS/driver contract and behavior.

An easily overlooked detail: `autoCommit=true` mode (usually the default) causes individual SQL statements to be committed separately under JDBC rules. If you need to compare **two reads within the same transaction**, you must first ensure they fall within the same transaction boundary. Calling `setTransactionIsolation(...)` alone while leaving the two reads as two separate transactions does not accurately reproduce a non-repeatable read within a single transaction.

## 9. Java Example: Reproducing Non-Repeatable Read with Two Connections

The following snippet illustrates using two connections from the same `DataSource`. Assume the `demo_accounts` table already exists, row `id = 1` has `balance = 100`, and the DBMS allows a read transaction at `READ COMMITTED` to see new commits from other transactions. Run on test data because the program **actually changes the balance from `100` to `80`**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class NonRepeatableReadDemo {

    public static void run(DataSource dataSource) throws SQLException {
        try (Connection t1 = dataSource.getConnection();
             Connection t2 = dataSource.getConnection()) {

            // Configure before disabling auto-commit and sending SQL.
            t1.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            t2.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            t1.setAutoCommit(false);
            t2.setAutoCommit(false);

            try {
                int first = readBalance(t1, 1L);
                System.out.println("T1 lan 1: " + first); // 100

                String sql = "UPDATE demo_accounts SET balance = ? WHERE id = ?";
                try (PreparedStatement update = t2.prepareStatement(sql)) {
                    update.setInt(1, 80);
                    update.setLong(2, 1L);
                    if (update.executeUpdate() != 1) {
                        throw new SQLException("Khong tim thay tai khoan mau");
                    }
                }
                t2.commit();

                // Still the same transaction T1, but T2 has committed.
                int second = readBalance(t1, 1L);
                System.out.println("T1 lan 2: " + second); // 80

                t1.rollback(); // Read-only transaction T1, ending the experiment.
            } catch (SQLException | RuntimeException error) {
                try {
                    t2.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                try {
                    t1.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    private static int readBalance(Connection connection, long id)
            throws SQLException {
        String sql = "SELECT balance FROM demo_accounts WHERE id = ?";
        try (PreparedStatement query = connection.prepareStatement(sql)) {
            query.setLong(1, id);
            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Khong tim thay tai khoan " + id);
                }
                return rows.getInt("balance");
            }
        }
    }
}
```

If the DBMS allows the execution schedule above at `READ COMMITTED`, the output is:

```text
T1 lan 1: 100
T1 lan 2: 80
```

**Notable detail:** `T1` does not commit between the two `SELECT` statements; `T2` is the transaction that commits the update. If you switch `T1` to `REPEATABLE READ`, many DBMSs will keep the read result stable, but **you cannot use this exact sequential two-connection schedule to draw conclusions across all DBMSs**: a DBMS using read locks may cause `T2`'s `UPDATE` to wait until `T1` finishes. When testing at this level, use two sessions or threads with appropriate synchronization and timeouts, and consult the DBMS documentation.

The `DataSource` example is passed in from the application's environment configuration or framework; how it is initialized depends on the driver and connection pool library, not a built-in feature of JDBC.

## 10. How Locking and MVCC Affect the Three Phenomena

Two common groups of mechanisms are **locking** and **multi-version concurrency control (MVCC)**. They can be combined within the same DBMS.

**Locking:** the DBMS places read/write locks on rows, lock ranges, or other objects to control concurrent access. For example, if an appropriate read lock is held on a row until the end of the transaction, another transaction may have to wait before modifying that row. Locks on individual rows do not necessarily block inserting new rows that match a `WHERE` condition; depending on the DBMS and isolation level, range/predicate protection or an equivalent control mechanism is needed.

**MVCC:** the DBMS maintains data versions so that read transactions can observe an appropriate snapshot without necessarily blocking ongoing updates. In some systems, `READ COMMITTED` creates a new view for each statement, while `REPEATABLE READ` keeps a stable snapshot across multiple statements in a transaction. However, a stable snapshot **does not by itself prove that every business constraint under contention is protected**.

Statements such as `SELECT ... FOR UPDATE` typically request locks on the selected rows in DBMSs that support that syntax; exact semantics, ability to block phantoms, and interaction with snapshots still vary. Choose locks based on **business invariants**, queries, and the specific DBMS mechanism.

## 11. Choosing Isolation by Business Logic and Handling Errors

There is no single optimal isolation level for all operations:

| Scenario | Question to ask | Commonly considered approach |
| --- | --- | --- |
| Displaying a standard list | Is it acceptable for results to differ between two loads? | `READ COMMITTED` may be suitable if the requirement is simply reading committed data. |
| Generating a multi-query report | Must all calculations see the exact same data snapshot? | Consider a consistent snapshot or `REPEATABLE READ` depending on the DBMS. |
| Checking stock quantity before deducting inventory | Could another transaction deduct stock simultaneously? | Use conditional updates, constraints, and/or locks; check affected row count. |
| Ensuring an invariant across multiple rows | Could two transactions concurrently read a condition and modify different rows? | Consider `SERIALIZABLE`, appropriate locks, or a write model designed to protect the invariant. |

An inventory update pattern often helps avoid overwriting results caused by multiple requests reading first:

```sql
UPDATE inventory
SET quantity = quantity - ?
WHERE product_id = ? AND quantity >= ?;
```

The application must check the updated row count: `0` typically means the row was not found or stock was insufficient; `1` means the statement updated one row. This still needs to be coordinated with transactions, `CHECK` constraints, other business steps, and DBMS behavior. `PreparedStatement` is used to bind the three parameters, avoiding concatenating input values directly into SQL.

When using strong isolation or locks, anticipate operational issues such as **lock wait timeout**, **deadlock**, and **serialization failure**. For retryable errors, you must retry the **entire transaction from the start**, including the reads and condition checks that led to the write decision. Do not blindly retry individual `UPDATE` statements of a failed transaction. Design operations outside the DB (such as sending notifications or calling a payment system) so that retries do not inadvertently execute side effects multiple times.

With `SQLException`, `getSQLState()` and vendor error codes help distinguish conflict errors, connection errors, and data errors. Specific error codes, retryability, and when a transaction is aborted depend on the driver/DBMS. Do not infer from a single SQLState that every DBMS handles it identically.

## 12. Practicing with Two SQL Windows or Two JDBC Connections

To observe the phenomena yourself, open two sessions to the **same test database**, disable auto-commit, run the steps in the scenario tables in order, and record the results. Each run should reset the sample data and end/roll back any open transactions. When a statement is blocked, check locks, timeouts, or deadlocks according to the guide for the DBMS in use.

1. **Dirty read:** have T1 update without committing, set T2 to `READ UNCOMMITTED`, attempt a read, and then roll back T1. Record whether T2 sees uncommitted data. If not, check whether the DBMS actually supports dirty reads.
2. **Non-repeatable read:** have T1 read row `id = 1` twice within the *same transaction*. Between the two reads, have T2 update and commit; compare results under `READ COMMITTED` and `REPEATABLE READ`.
3. **Phantom read:** have T1 run the query `WHERE customer_id = 42 AND amount >= 1000` twice. In between, have T2 insert a matching record and commit; record the list of `id`s each time and retry under different isolation levels.
4. **Analyze results that differ from documentation:** check whether the transaction actually remained open across both reads, whether the record was committed, whether a statement is waiting on a lock, and whether the DBMS uses locking or MVCC at that isolation level.

### Self-Check Questions

**Question 1.** T1 updates a balance to `40` without committing. T2 reads `40`. T1 rolls back. Which phenomenon is this? **Answer:** dirty read, because T2 saw an uncommitted value.

**Question 2.** T1 reads a balance of `100`, T2 updates it to `80` and commits, and T1 re-reads the exact same row and sees `80`. Which phenomenon is this? **Answer:** non-repeatable read, provided both reads belong to the same transaction T1.

**Question 3.** T1 counts 10 orders matching `WHERE amount > 500`, T2 inserts an order matching the condition and commits, and T1 counts again and sees 11. Which phenomenon is this? **Answer:** phantom read, because the set of rows matching the condition changed.

**Question 4.** Does `READ COMMITTED` guarantee that two `SELECT` queries in one transaction return the same result? **Answer:** no under the standard classification; data committed by another transaction can appear in the later read.

**Question 5.** Can we assert that `REPEATABLE READ` in every DBMS exhibits phantom reads? **Answer:** no. The standard classification permits phantoms, but some MVCC implementations prevent this phenomenon in standard snapshot queries.

When working with JDBC, what matters is understanding **which transaction reads, which transaction writes, whether changes have been committed, whether the same row or a conditional row set is being compared**, and the actual isolation level of the connection. From these indicators, you can choose the right isolation, locking, and error-handling mechanisms for your business logic.
