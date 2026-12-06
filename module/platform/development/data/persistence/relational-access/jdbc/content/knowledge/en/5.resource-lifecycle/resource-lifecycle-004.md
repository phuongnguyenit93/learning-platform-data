# Distinguishing Method-Created Resources from Passed-In Resources in JDBC

When writing Java programs that access a relational database via **JDBC (Java Database Connectivity)**, each operation typically involves multiple resources: a connection (**Connection**), a statement (**Statement** or **PreparedStatement**), and a result set (**ResultSet**). These resources have their own lifecycles and must be closed at the proper time to avoid leaking connections, cursors, memory, and database-side resources.

A question more important than "whether to call close() or not" is **who is responsible for calling close()?** To answer this, you must clearly distinguish:

- **Resources created or acquired by a method for its own use:** The method is normally responsible for closing them before returning, unless it intentionally transfers ownership to the caller.
- **Resources passed in from outside:** The method normally only **borrows** them to perform work and then returns usage to the caller; it does not close those resources itself.

This is a **design convention regarding resource ownership**, not a JVM rule that can be automatically inferred from a Java method signature. If an API has a different ownership contract, you must follow the published contract.

## 1. Why Does Resource Origin Determine How It Is Closed?

Consider two methods that both execute a query:

~~~java
// A: Acquires a connection from DataSource itself.
public String findName(DataSource dataSource, long id) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Query using connection; this method owns this usage lease.
        return queryName(connection, id);
    }
}

// B: Receives a connection that the caller is managing.
public String queryName(Connection connection, long id) throws SQLException {
    // This method only borrows connection.
    // The PreparedStatement and ResultSet it creates must still be closed.
    // The concrete implementation is illustrated in section 4.
    return "...";
}
~~~

In example A, the method **acquired** the Connection from DataSource, so it must close that connection lease when finished. In example B, the Connection is **passed in** by the caller; the method may be participating in a transaction spanning multiple operations. If B closes the Connection itself, subsequent operations by the caller may fail, or the transaction may be terminated in the wrong place.

The key point is the **ownership boundary**, not merely the method name or calling `getConnection()` inside a library. With a connection pool, calling **Connection.close()** on a connection obtained from the pool typically **returns the connection to the pool**, rather than permanently closing the physical connection. Nevertheless, the party that acquired the connection still needs to call `close()` to release its borrow lease.

## 2. Table for Identifying Who Closes Each Resource

| Resource | Where does it come from? | Who is usually responsible for closing it? | Notes |
| --- | --- | --- | --- |
| **DataSource** | Passed via constructor or parameter | Application configuration/lifecycle component | A shared DataSource should not be shut down arbitrarily by a repository; some pools have their own shutdown API. |
| **Connection** | Method calls `DataSource.getConnection()` | The method that acquired the connection | Close when work finishes, including on errors. |
| **Connection** | Passed in via parameter | The caller that passed the connection | The receiving method only uses it; does not close it itself without a transfer agreement. |
| **PreparedStatement** | Method calls `connection.prepareStatement(sql)` | The method that created the statement | Usually uses `try-with-resources`. |
| **Statement** | Method calls `connection.createStatement()` | The method that created the statement | Close after finishing. |
| **ResultSet** | Method calls `statement.executeQuery()` | The method that receives and processes the ResultSet | Close before or at the same time as closing the statement; do not keep ResultSet after the statement closes. |
| **ResultSet** | Method calls `statement.getGeneratedKeys()` | The method that requested generated keys | Also a resource that must be released. |
| **PreparedStatement returned to caller** | Method creates it but **returns the object still open** | The recipient, if the contract specifies ownership transfer | The recipient must close it; the underlying connection must remain alive while used. |

**Origin and ownership may differ** if an API intentionally transfers ownership. For example, a method that creates a `PreparedStatement` and returns it to the caller for use cannot close the statement immediately inside the creating method. In that case, API documentation must state clearly: **the caller is responsible for closing the statement**.

## 3. Resources Created Inside the Method: Use and Close in Place

The example below illustrates a repository receiving an application-configured DataSource. On each call, the method acquires a Connection, creates a PreparedStatement, obtains a ResultSet, and closes all three in the proper order.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerLookup {
    private final DataSource dataSource;

    public CustomerLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findEmail(long customerId) throws SQLException {
        String sql = "SELECT email FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return Optional.empty();
                }
                return Optional.ofNullable(resultSet.getString("email"));
            }
        }
    }
}
~~~

In the example:

1. **DataSource** is a shared component provided from outside: the repository does not close it.
2. **Connection** is acquired by `findEmail()`: the method is responsible for closing it.
3. **PreparedStatement** is created by the method: the method is responsible for closing it.
4. **ResultSet** is returned by `executeQuery()`: it is read and closed immediately within the usage scope.
5. **`Optional<String>`** is ordinary Java data: it can be safely returned after the JDBC resources have closed.

The **`try-with-resources`** construct automatically calls `close()` both when returning from inside the `try` block and when an error occurs. Resources are closed in **reverse order of declaration**, so the statement closes before the connection; the `ResultSet` in the nested `try` block closes before both.

Without `try-with-resources`, developers must write `finally` manually and handle `close()` exceptions, which is more prone to omissions.

## 4. Passed-In Resources: Borrowed for Use Only

A repository sometimes needs to participate in a transaction managed by the service layer. In that case, the service layer passes a `Connection` into the repository method.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ProductRepository {
    // Connection is owned by the calling layer; do not close it here.
    public int updatePrice(
            Connection connection, long productId, BigDecimal newPrice)
            throws SQLException {

        String sql = "UPDATE products SET price = ? WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, newPrice);
            statement.setLong(2, productId);
            return statement.executeUpdate();
        }
    }
}
~~~

The **`updatePrice()`** method closes the `PreparedStatement` because it created the statement itself. The method does not close `Connection` because the connection was received as a parameter.

The caller decides how long the connection stays open:

~~~java
ProductRepository repository = new ProductRepository();

try (Connection connection = dataSource.getConnection()) {
    int count = repository.updatePrice(
            connection, 101L, new BigDecimal("125000.00"));
    System.out.println("Updated rows: " + count);
}
// Connection was acquired by the caller, so it is closed here.
~~~

What happens if the repository calls `connection.close()` itself at the end of `updatePrice()`? The caller might try to execute another statement on that same connection and encounter a **`SQLException`** because the connection was closed, or the connection was already returned to the pool. In a multi-step transaction, this behavior can also break the designed commit/rollback boundary.

Conversely, being "passed in" does not mean the method may skip **all** closing operations. It still owns the `PreparedStatement` and `ResultSet` **that it created itself** within the call scope.

## 5. Transaction Example: Connection Management Belongs to the Service Layer

Suppose transferring points between two accounts requires two update operations to both succeed or both roll back. The service layer acquires the `Connection` and coordinates the transaction; repository methods only receive `Connection` to execute SQL.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PointTransferService {
    private final DataSource dataSource;

    public PointTransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, int points)
            throws SQLException {
        if (fromId == toId || points <= 0) {
            throw new IllegalArgumentException("Invalid point transfer request");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            try {
                connection.setAutoCommit(false);
                int debitCount = debit(connection, fromId, points);
                int creditCount = credit(connection, toId, points);
                if (debitCount != 1 || creditCount != 1) {
                    throw new SQLException("Missing account or insufficient points");
                }
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Pool/application should ensure connection state is restored.
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }

    private static int debit(Connection connection, long id, int points)
            throws SQLException {
        String sql = "UPDATE point_accounts SET points = points - ? " +
                     "WHERE id = ? AND points >= ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, points);
            statement.setLong(2, id);
            statement.setInt(3, points);
            return statement.executeUpdate();
        }
    }

    private static int credit(Connection connection, long id, int points)
            throws SQLException {
        String sql = "UPDATE point_accounts SET points = points + ? WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, points);
            statement.setLong(2, id);
            return statement.executeUpdate();
        }
    }
}
~~~

Here, **`transfer()`** creates/acquires the `Connection`, so it is where the transaction is managed and the connection is closed. **`debit()`** and **`credit()`** borrow the `Connection`; each method closes only the `PreparedStatement` it created. If `debit()` closed the `Connection` itself, `credit()` could not use that connection to complete the transaction.

This is an example of resource boundaries, not a replacement for a complete point-transfer business design (for example, concurrency control, audit logging, locking rules). Rollback depends on transaction support of the DBMS and table engine. In real applications, errors when **restoring autoCommit** must also be handled so the original error information is not lost; transaction libraries or connection pools can provide appropriate connection state management mechanisms.

## 6. Do Not Return ResultSet If Statement or Connection Is About to Close

A common lifecycle bug is returning a `ResultSet` directly from a method that creates and closes the statement itself:

~~~java
// WRONG: ResultSet depends on statement, but statement is already closed
// before the caller uses the result.
public ResultSet findCustomers(Connection connection) throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id, name FROM customers")) {
        return statement.executeQuery();
    }
}
~~~

When `PreparedStatement` closes at the end of the `try` block, the `ResultSet` tied to it also becomes unusable. The caller may encounter a `SQLException` if it tries to call `next()` or `getString()`.

The solution that is usually easiest to manage is to **convert data from `ResultSet` into Java types before returning**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public List<String> findCustomerNames(Connection connection)
        throws SQLException {
    String sql = "SELECT name FROM customers";
    List<String> names = new ArrayList<>();

    try (PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            names.add(resultSet.getString("name"));
        }
    }
    return names; // List does not depend on closed JDBC resources.
}
~~~

For results too large to load completely into a `List`, you can process via a **callback while `ResultSet` is still open**, use pagination, or design a stream API with an explicit closing contract. Do not return a data-reading stream backed by `ResultSet` without specifying who closes `ResultSet`, `Statement`, and `Connection`.

## 7. Exception Case: Method Creates and Transfers Ownership

Resource origin does not always determine the final closer. A method can **create a `PreparedStatement` and return it to the caller**:

~~~java
// Contract: caller owns and must close the returned PreparedStatement.
public PreparedStatement prepareFindById(Connection connection)
        throws SQLException {
    return connection.prepareStatement(
            "SELECT id, email FROM customers WHERE id = ?");
}
~~~

The caller is responsible for closing the statement:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = prepareFindById(connection)) {

    statement.setLong(1, customerId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            System.out.println(resultSet.getString("email"));
        }
    }
}
~~~

This is **statement ownership transfer**: the creating method does not close the statement because the caller needs to use it after the method returns. `Connection` is still owned by the caller, and must remain open throughout the statement's usage. The contract can be documented in Javadoc: "Caller must close the returned PreparedStatement."

A similar principle applies to APIs returning **`InputStream`**, **`Reader`**, data streams, or wrappers holding JDBC resources. If a method transfers ownership outward, the caller must know about and manage the lifecycle of all dependent resources.

## 8. Common Confusing Cases in JDBC

### Obtaining another reference does not create new ownership

If you have a `ResultSet`, calling **`resultSet.getStatement()`** only retrieves a reference to the `Statement` that created the result. Similarly, **`statement.getConnection()`** returns the `Connection` associated with the statement. These methods do not mean the receiving method just "created" a new `Statement` or `Connection`.

Therefore, do not call `close()` on a `Connection` obtained from `statement.getConnection()` just because you are inside a method processing a `ResultSet`. The original owner of the `Connection` still manages it.

### Closing dependent resources in the right scope

JDBC specifies that closing a `Statement` also closes the current `ResultSet` it created. Even so, you should still **close `ResultSet` explicitly** with `try-with-resources` and close it before `Statement`, so the lifecycle is easy to understand and maintain.

If reusing the same `Statement` for the next query, the previous `ResultSet` typically becomes invalid per the rule for closing current results; finish reading/closing the result before executing another statement on the same `Statement`.

### Do not put a borrowed Connection into `try-with-resources`

The following snippet **also closes Connection**, even though `Connection` is a parameter owned by the caller:

~~~java
public void updateSomething(Connection connection) throws SQLException {
    try (connection) {  // Java 9+: will call connection.close()!
        // ...
    }
}
~~~

Similar code in Java 8 using `try-with-resources` with an alias variable can also accidentally close a borrowed `Connection`. The right approach is to put only the **`Statement`/`ResultSet` created by the method** into `try-with-resources` when the method does not own the `Connection`.

### Connection pools do not change release responsibility

When using a pool, `DataSource` typically lives for a long time, whereas each `getConnection()` call grants a single `Connection` lease. The method that acquired the `Connection` needs to call `close()` to return it to the pool. Failing to call `close()` can **exhaust the pool**, forcing other requests to wait or time out, even though physical connections are still working.

### Check who manages the transaction before closing Connection

When a `Connection` is inside a transaction managed by an outer layer, an inner repository must not arbitrarily `commit()`, `rollback()`, or `close()` it unless granted authority. Doing so can cause premature commits, unexpected rollbacks, or corrupt a sequence of business operations.

### Passing streams into JDBC also needs a clear contract

For example, a method receives an `InputStream` from the caller and passes it to `setBinaryStream(...)`. The JDBC driver may read the stream during execution. You should not close a stream passed in by the caller unless the API explicitly states so. If the method opens a `FileInputStream` itself, it normally closes it after the statement finishes consuming the data, keeping driver-specific characteristics in mind.

## 9. How to Design APIs with Controllable Lifecycles

A user-friendly JDBC API should clearly express ownership boundaries. You can choose one of three styles:

| API style | Illustration | Ownership |
| --- | --- | --- |
| Repository acquires its own connection | `findById(long id)` | Repository manages `Connection`, `Statement`, and `ResultSet`. |
| Repository borrows a connection | `findById(Connection connection, long id)` | Caller manages `Connection`; repository manages `Statement` and `ResultSet`. |
| API creates and returns a resource | `prepareFindById(Connection connection)` | Recipient closes returned `Statement`; `Connection` owner closes `Connection`. |

When designing:

1. **Specify the owner right in the signature or API documentation.** Use clear naming and Javadoc if the method returns an open resource.
2. **Keep lifetimes as short as possible.** Finish reading `ResultSet` within the processing scope and close early.
3. **Use `try-with-resources` for resources you own.** Closes both on the success path and when exceptions occur.
4. **Do not close objects passed in** without an ownership transfer contract.
5. **Manage transactions at the layer that owns `Connection`.** A multi-step transaction needs the same `Connection` until commit/rollback.
6. **Return data decoupled from resources when appropriate.** DTO, `List`, or `Optional` is usually more convenient than returning an open `ResultSet`.

### Rule to remember: who opens, who closes?

"**Whoever opens it, closes it**" is a useful starting rule, but it must be understood accurately: **whoever assumes responsibility for owning the resource must close it**, even when another method created the resource and intentionally transferred ownership to the caller.

~~~mermaid
flowchart TD
    A[Method needs to use JDBC resource] --> B{Who owns the resource?}
    B -->|Created or acquired for own use| C[Manage lifecycle itself]
    C --> D{Transfer ownership to caller?}
    D -->|No| E[Close with try-with-resources]
    D -->|Yes| F[Document contract clearly and return open resource]
    B -->|Passed in by caller to borrow| G[Use within allowed scope]
    G --> H[Do not close or end caller's transaction]
    H --> I[Close child resources created by itself]
~~~

## 10. Self-Check Questions

1. A repository receives a `DataSource` via constructor and calls `getConnection()` in each query. Who closes `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`?
2. Should a method that receives a `Connection` to execute one step in a transaction place `Connection` in `try-with-resources`? Why?
3. Why is returning a `ResultSet` from a `try-with-resources` block managing `PreparedStatement` usually a bug?
4. If a helper returns an open `PreparedStatement`, who is responsible for closing it and what must be noted in API documentation?
5. In an application using a connection pool, what consequences can occur from not calling `Connection.close()`?
6. Does calling `Statement.getConnection()` transfer closing responsibility of the `Connection` to the method that just received the reference?

**Takeaway:** In JDBC, identify the **ownership of each resource** before deciding where to call `close()`. A method normally closes the `Connection`, `Statement`, and `ResultSet` that it acquired or created for its own use; for a `Connection` passed in from outside, the method only borrows it and closes the `Statement`/`ResultSet` it created itself. When intentionally transferring ownership to the caller, clearly document the contract and keep dependent resources alive long enough.
