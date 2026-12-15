# JDBC: Distinguishing Resource Closing from Transaction Commit or Rollback

## 1. Three Operations Serving Three Distinct Purposes

In JDBC, **closing resources** releases the objects used to access the database; **committing** accepts the changes of a transaction; **rolling back** discards the uncommitted changes of that transaction. They are related within the lifecycle of a data operation, but **cannot be used interchangeably**.

- **Closing resources**: calling **ResultSet.close()**, **Statement.close()**, **PreparedStatement.close()**, or **Connection.close()** (usually automatically via **try-with-resources**) to release cursors, statements, connections, or return a connection to a pool.
- **Commit**: calling **Connection.commit()** when **autoCommit=false**, confirming that the transaction succeeded and making the changes in that transaction durable according to the database's guarantees.
- **Rollback**: calling **Connection.rollback()** when **autoCommit=false**, undoing uncommitted changes in the current transaction; it does not undo previously committed transactions.

| Operation | What Problem Does It Solve? | Does It End an Open Manual Transaction? | Are JDBC Resources Automatically Closed? |
| --- | --- | --- | --- |
| **ResultSet.close()** | Releases the result/cursor | Does not decide commit or rollback | Closes ResultSet; does not close Connection by default |
| **Statement.close()** / **PreparedStatement.close()** | Releases the statement and its current ResultSet | Does not decide commit or rollback | Closes statement; does not close Connection by default |
| **Connection.commit()** | Confirms the current transaction | Yes: commit | No; Connection remains usable |
| **Connection.rollback()** | Discards uncommitted changes | Yes: rollback | No; Connection remains usable |
| **Connection.close()** | Releases the logical connection and associated resources | **Does not guarantee a specific transaction outcome** if a transaction is still open | Yes, for the connection held by the application |

**Core rule:** In a manual transaction, **decide commit or rollback first; then close resources**, even when the code uses try-with-resources. Closing a connection while a transaction is still active has **implementation-defined** results per the JDBC specification, so never write logic assuming "close means rollback" or "close means commit".

## 2. Auto-Commit Determines When Explicit Commit/Rollback Is Needed

### Auto-commit enabled (default for a new JDBC connection)

- According to the JDBC interface, a new connection defaults to **autoCommit=true**; verify at runtime using **connection.getAutoCommit()**.
- Each SQL statement is treated as its own transaction and automatically commits **when the statement completes**. For typical INSERT/UPDATE/DELETE statements, that moment is usually when execution finishes.
- For **SELECT**, a statement is considered complete when its associated ResultSet is closed; a statement returning multiple results only completes after all associated results are consumed/closed. Therefore, closing a ResultSet **can indirectly allow auto-commit to occur**, but this **does not turn ResultSet.close() into a commit command**.
- **Connection.commit()** and **Connection.rollback()** are for manual mode; calling them while auto-commit is enabled may throw **SQLException** per the JDBC contract. Do not call them "just to be safe" after every auto-committed statement.
- If two or more SQL statements must succeed or fail together as a single unit, default auto-commit is usually insufficient.

### Auto-commit disabled (manual transactions)

Call **connection.setAutoCommit(false)** before the operations to be grouped. SQL statements on the same connection participate in the transaction until **commit()** or **rollback()** is called. After a commit/rollback, the connection remains open and usable; subsequent statements can participate in the next transaction. Closing ResultSet/Statement in between **does not decide the outcome** of the transaction.

~~~java
connection.setAutoCommit(false);
try {
    // Execute related SQL statements on THIS SAME connection.
    connection.commit();   // Only after all operations succeed.
} catch (SQLException | RuntimeException error) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
}
// Connection is not yet closed; outer try-with-resources is needed.
~~~

The snippet above is an **illustrative pattern inside a method that already has a connection variable**, not a standalone program. It shows the responsibility of making the transaction decision; a complete runnable example is in Section 5.

**Dangerous caveat:** When switching **autoCommit=false** to **true** while a transaction is active, the JDBC specification states that **changing the mode commits that transaction**. Therefore, do not use **setAutoCommit(true)** as a way to "safely end/revert". Explicitly commit/rollback before restoring the setting; if using a pool, follow how the pool or framework manages connection state.

## 3. Try-with-resources Closes Resources but Does Not Control Transactions

**Connection**, **Statement**, **PreparedStatement**, and **ResultSet** all work with **try-with-resources** because they implement **AutoCloseable**. When exiting the block (normally, via return, or due to an exception), Java calls **close()** on resources that opened successfully, in **reverse order of declaration**.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("SELECT id FROM account WHERE id = ?")) {
    statement.setInt(1, 1);
    try (ResultSet results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getInt("id"));
        }
    } // Closes ResultSet.
} // Closes PreparedStatement, then Connection.
~~~

This is an **illustrative snippet**, requiring **DataSource dataSource** and the corresponding table. It manages resources properly; if **connection.setAutoCommit(false)** has been called and data is updated, the code **expresses no commit/rollback decision at all**. A manual transaction design must add an explicit decision before the connection leaves the block.

When an error occurs in the block body and **close()** also fails, Java keeps the body error as the primary exception, while close errors normally appear in **Throwable.getSuppressed()**. Thus, try-with-resources prevents resource leaks, not transaction inconsistency. **Commit/rollback can fail separately** and must be monitored.

Closing a **Statement** normally closes the **current ResultSet** it created; closing a **Connection** releases the connection's resources. Objects that have been closed or returned to a pool should not continue to be used. Closing a cursor can affect database-held resources/locks, but it is still distinct from commit/rollback commands.

## 4. Reliable Transaction Processing Order

1. Obtain **one** suitable connection and set **autoCommit=false** before the statements belonging to the transaction.
2. Execute SQL using PreparedStatement; close each ResultSet/Statement when no longer needed.
3. If **all operations succeed**, call **commit()** once at the business boundary.
4. If an **SQLException** or business error forces the transaction to be canceled, call **rollback()** while the connection is still open; preserve the original error and attach any rollback error as a **suppressed exception** if needed.
5. Close the connection in **finally** or try-with-resources. For a connection borrowed from a pool, closing usually **returns the logical connection to the pool**, not necessarily closing the physical connection.

~~~text
Open connection
  └─ setAutoCommit(false)
       ├─ SQL #1 + close corresponding statement/resultset
       ├─ SQL #2 + close corresponding statement/resultset
       ├─ SUCCESS  → commit()
       └─ FAILURE  → rollback()
  └─ close() / try-with-resources
~~~

Calling **commit()** does not automatically close the connection; neither does **rollback()**. Both operations end a transaction unit and may release transaction locks depending on the database, but the application must still manage resource lifecycles. Conversely, simply closing a connection does not prove changes were committed.

**For connections owned by a caller or framework:** Respect the transaction owner. A helper that merely receives an external **Connection** generally must not arbitrarily commit, rollback, change auto-commit, or close it unless the contract allows; let the coordinating layer decide transaction boundaries.

## 5. Runnable Java 17+ Example: Seeing Commit and Rollback from Another Connection

The example uses **H2 JDBC** in in-memory database mode so no database server is required. All operations on `account` use standard **java.sql** APIs; H2 serves purely as the JDBC driver for running the demo. Two independent connections clearly show the difference between "data changed inside a transaction" and "data committed".

Save to file **JdbcResourceVsTransaction.java**:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public class JdbcResourceVsTransaction {
    private static final String URL =
            "jdbc:h2:mem:transaction_demo;DB_CLOSE_DELAY=-1";

    public static void main(String[] args) throws SQLException {
        // Create initial data in default auto-commit mode.
        try (Connection setup = DriverManager.getConnection(URL);
             Statement statement = setup.createStatement()) {
            statement.executeUpdate(
                    "CREATE TABLE account (id INT PRIMARY KEY, balance INT NOT NULL)");
            statement.executeUpdate(
                    "INSERT INTO account (id, balance) VALUES (1, 100)");
        }

        System.out.println("Initial: " + readFromNewConnection());

        try (Connection transaction = DriverManager.getConnection(URL)) {
            transaction.setAutoCommit(false);

            try {
                updateBalance(transaction, 150);
                System.out.println("In transaction: " + readBalance(transaction));
                System.out.println(
                        "Other connection before commit: " + readFromNewConnection());
                transaction.commit();
            } catch (SQLException | RuntimeException error) {
                rollbackWithSuppressed(transaction, error);
                throw error;
            }

            System.out.println(
                    "Other connection after commit: " + readFromNewConnection());

            try {
                updateBalance(transaction, 999);
                System.out.println(
                        "In transaction before rollback: " + readBalance(transaction));
                transaction.rollback();
            } catch (SQLException | RuntimeException error) {
                rollbackWithSuppressed(transaction, error);
                throw error;
            }

            System.out.println(
                    "Other connection after rollback: " + readFromNewConnection());
        } // Connection closes automatically after transaction has been decided.

        System.out.println("Connection closed");
    }

    private static void updateBalance(Connection connection, int value)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "UPDATE account SET balance = ? WHERE id = 1")) {
            statement.setInt(1, value);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Did not find exactly one account");
            }
        }
    }

    private static int readBalance(Connection connection) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "SELECT balance FROM account WHERE id = 1");
             ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Account not found");
            }
            return result.getInt(1);
        }
    }

    private static int readFromNewConnection() throws SQLException {
        try (Connection connection = DriverManager.getConnection(URL)) {
            return readBalance(connection);
        }
    }

    private static void rollbackWithSuppressed(
            Connection connection, Exception original) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            original.addSuppressed(rollbackError);
        }
    }
}
~~~

**Try running it:** Download a maintained **H2 JDBC JAR** from Maven Central and place it next to the Java file named **h2.jar**. On Java 17+:

~~~bash
javac JdbcResourceVsTransaction.java
java -cp ".;h2.jar" JdbcResourceVsTransaction
~~~

The **java -cp** line above is for **Windows**; on Linux/macOS replace **.;h2.jar** with **.:h2.jar**. The driver does not need to be on the classpath during compilation because the code only imports **java.sql**; H2 must be on the classpath at runtime so **DriverManager** can locate the driver.

**Standard output of the example when run with default H2:**

~~~text
Initial: 100
In transaction: 150
Other connection before commit: 100
Other connection after commit: 150
In transaction before rollback: 999
Other connection after rollback: 150
Connection closed
~~~

**Step-by-step explanation:**

- Initially, **100** was inserted and auto-committed via the setup connection.
- After the first UPDATE, its own **transaction** reads **150**, while a new connection still sees the committed value **100** (H2 defaults to READ COMMITTED isolation).
- After **transaction.commit()**, the other connection reads **150**. The UPDATE's PreparedStatement was closed **before** commit, showing that closing a statement does not mean committing.
- The second UPDATE changes **150** to **999** in a new transaction; **rollback()** cancels this change so the other connection still sees **150**.
- The last line only confirms control flow has exited try-with-resources; it is **not proof of commit/rollback**.

**Limitations of the example:** **DB_CLOSE_DELAY=-1** keeps the H2 in-memory database alive for the lifetime of the JVM so multiple connections see the same data; this is a testing setting. Isolation/locking and DDL behavior may differ from PostgreSQL, MySQL, or SQL Server. Do not rely on closing a connection with an unfinished transaction to test commit/rollback, as that outcome is not standardized by JDBC.

## 6. Common Pitfalls and How to Fix Them

| Misconception / Wrong Practice | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "Exiting try-with-resources commits" | try-with-resources only calls close() | Call commit() after success |
| "On error, close() definitely rolls back" | The outcome of an active transaction on close() is decided by the driver/database | Call rollback() explicitly while the connection is still open |
| "PreparedStatement was closed, so data is saved" | Closing a statement only releases resources; with autoCommit=false the transaction is still open | Commit at the business boundary |
| "After commit, no need to close the connection" | Commit ends the transaction, not the logical connection | Use try-with-resources/finally |
| "Rollback can undo the previous commit" | Rollback only affects the current transaction, or back to a savepoint with rollback(savepoint) | Define transaction boundaries before calling |
| "Disabling then enabling auto-commit is equivalent to rollback" | Switching from false to true during an active transaction may commit per the spec | Commit/rollback before changing mode |
| "Two SQL statements on two connections form one transaction" | JDBC transactions are bound to a connection, unless using separately managed distributed transaction infrastructure | Use the same connection for a local transaction |
| "Closing a pooled connection closes the socket/database session" | Many DataSources return the logical connection to the pool and reset state | Follow the pool/framework contract; finish the transaction explicitly before close |
| "SQLException on commit definitely means not committed" | Network/timeout errors can leave the server-side commit outcome unknown | Reconcile state and use idempotency before retrying side-effecting operations |
| "Rollback definitely undoes CREATE TABLE too" | Some databases auto-commit DDL or have different DDL transaction semantics | Check the DBMS's DDL semantics; do not extrapolate from DML |

### Savepoints, close errors, and framework-managed transactions

- **Savepoint**: with **autoCommit=false**, you can create a **Savepoint** and call **rollback(savepoint)** to undo **part** of a transaction. The remainder still needs a full commit or rollback; savepoint support depends on the driver/database.
- **Close errors**: **close()** can throw **SQLException**; Java places close errors in suppressed exceptions if the try block already threw an error. Inspect both the primary error and suppressed errors, without confusing a close error with the transaction outcome.
- **Connection pool**: typically resets auto-commit, isolation, or rolls back when a connection returns to the pool, yet **there is no single reset behavior applicable to every pool**. Applications must still decide the transaction before returning the connection.
- **Spring/JTA or transaction manager**: if transactions are managed by a framework, the framework is responsible for commit/rollback as configured. In Spring **@Transactional**, by default runtime exceptions and Errors usually trigger rollback, while checked exceptions do not automatically trigger rollback unless additionally configured. Avoid manually calling JDBC **commit()**, **rollback()**, or **close()** on a connection managed by the transaction manager unless the API/design permits it.
- **When SELECT completes in auto-commit** and DDL rules are points dependent on JDBC/database semantics; multi-step business operations should proactively use manual transactions.

## 7. Self-Check Questions

1. **UPDATE succeeded; PreparedStatement is closed; autoCommit=false; not yet committed. Is the data guaranteed to be saved?** No. The transaction is still awaiting a decision; other connections normally do not see uncommitted changes under common isolation levels.
2. **Is it wrong to call commit() and keep the Connection open?** No. Commit ends the transaction, not the resource; close the connection when it is no longer needed.
3. **An error occurs on the second SQL statement in a sequence of two UPDATEs — what should be done?** Attempt rollback on the same connection before closing, preserving the original error and recording any rollback error if it occurs.
4. **Can simply calling Connection.close() with an open transaction reliably predict a rollback?** No. JDBC recommends committing/rolling back before closing, because the outcome with an active transaction is implementation-defined.
5. **Does closing a ResultSet ever relate to auto-commit?** Yes: in auto-commit mode, a SELECT may be considered complete when the ResultSet closes, allowing the statement to auto-commit. This is not a manual commit command.
6. **If rollback() succeeds after an earlier commit(), is the previously committed data undone?** No; rollback only affects the current transaction.

**Remember:** **commit()/rollback() decides the fate of the transaction; close() manages the resource lifecycle**. With modern JDBC, use try-with-resources for safe closing and explicit transactions (or a transaction manager) to ensure data correctness.

**Authoritative reference documentation:** [Java SE API — java.sql.Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html), especially **setAutoCommit**, **commit**, **rollback**, and **close**.
