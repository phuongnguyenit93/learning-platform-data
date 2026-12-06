# Reading Message, SQLState, and Vendor-Specific Error Codes

## 1. Why Read JDBC Error Information Properly?

In **JDBC (Java Database Connectivity)**, the Java API for accessing relational databases, operations such as opening a connection, executing `INSERT`, `UPDATE`, `SELECT`, or reading a `ResultSet` can fail. JDBC represents most database access errors using `java.sql.SQLException`.

The error message displayed to a reader is only part of the diagnostic information. An `SQLException` has three particularly useful properties:

1. **Message** from `getMessage()`: textual description of the error.
2. **SQLState** from `getSQLState()`: string error classification code, usually five characters long.
3. **Vendor error code** from `getErrorCode()`: integer defined by the database management system or JDBC driver.

These three properties answer three different questions: *what was reported to have happened*, *which group the error belongs to*, and *how the specific database system identifies the error*. You should not rely solely on the message to make business handling decisions, because the wording can change between versions and drivers, or contain sensitive information.

For example, an application inserts a customer with an `id` that already exists. PostgreSQL may return SQLState `23505` (unique constraint violation), whereas MySQL commonly returns SQLState `23000` and vendor error code `1062` for a duplicate key situation. These are **DBMS/driver-specific examples**, not a code set that can be applied verbatim to every database.

## 2. Reading the Three Properties Directly from `SQLException`

```java
import java.sql.SQLException;

public class JdbcErrorInfo {
    public static void print(SQLException exception) {
        System.err.println("Message     : " + exception.getMessage());
        System.err.println("SQLState    : " + exception.getSQLState());
        System.err.println("Vendor code : " + exception.getErrorCode());
    }
}
```

| Method | Data Type | What Is It Used For? | Limitations to Remember |
|---|---|---|---|
| `getMessage()` | `String` | Displays the description provided by the driver/database to aid diagnostics | May be `null`; text can change and may contain information that needs protection |
| `getSQLState()` | `String` | Classifies the error according to the SQLState convention | May be `null`; specific codes and level of compliance depend on the driver |
| `getErrorCode()` | `int` | Looks up the error code in the documentation of the DBMS/driver in use | No consistent meaning across vendors; `0` may mean no specific code is set |

Suppose the driver returns the following information:

```text
Message     : Duplicate entry '101' for key 'PRIMARY'
SQLState    : 23000
Vendor code : 1062
```

We can interpret this as: the database reports a duplicate value; SQLState belongs to **class `23` (integrity constraint violation)**; code `1062` helps look up the exact error in a **MySQL** context. The message line is illustrative only, because actual content depends on version, locale, and driver.

The key point is that **error code `1062` does not have a universal meaning on PostgreSQL, Oracle, or SQL Server**. Nor can you assume every error in SQLState class `23` is a duplicate key error: this class also includes violations of foreign keys, `NOT NULL`, `CHECK`, and many other constraints.

## 3. SQLState Structure: Reading from Error Class to Specific Code

An SQLState following the SQL standard convention has five characters, typically divided into:

```text
   23 505
   │  └── Last 3 characters: specific classification within the class
   └───── First 2 characters: error class
```

Some common classes when working with JDBC:

| First Two Characters | SQLState Class | Example Situation | Initial Investigation Direction |
|---|---|---|---|
| `08` | Connection exception | Connection dropped, unable to establish connection | Check network, server, connection pool; check how far the transaction executed |
| `22` | Data exception | Data out of range or cannot convert type | Check input values and column types/limits |
| `23` | Integrity constraint violation | Duplicate key, foreign key or constraint violation | Check integrity rules and related data |
| `28` | Invalid authorization specification | Invalid authentication credentials/access permissions | Check connection credentials and authentication configuration |
| `40` | Transaction rollback | Deadlock or error forcing transaction rollback | Check rollback cause and feasibility of retrying the entire transaction |
| `42` | Syntax error or access rule violation | SQL syntax error or access rule violation | Check SQL, object/schema, and access permissions |

The full code can provide more detail. For example, **`23505`** is the code commonly used in PostgreSQL to represent a uniqueness violation. However, a similar error on another DBMS may use a different five-character SQLState code, even though it still belongs to class `23`.

Some drivers also return SQLStates belonging to extended conventions, such as `HY000` (general error in the ODBC-style code system). Therefore, do not implicitly assume that every SQLState conforms to standard detailed codes or always contains enough information to determine the cause.

When you need to read the error group by code:

```java
String state = exception.getSQLState();

if (state != null && state.length() >= 2) {
    String errorClass = state.substring(0, 2);

    switch (errorClass) {
        case "08":
            System.err.println("Connection error group");
            break;
        case "23":
            System.err.println("Data constraint violation group");
            break;
        case "40":
            System.err.println("Transaction rollback error group");
            break;
        default:
            System.err.println("SQLState group: " + errorClass);
    }
} else {
    System.err.println("Driver did not provide a classifiable SQLState.");
}
```

In the snippet above, `exception` is an `SQLException` that was just caught. Classifying by the **first two characters** helps guide investigation; specific actions still need to rely on the detailed code, statement context, transaction, and vendor documentation.

## 4. Complete Example: Catching Errors When Executing an SQL Statement

Suppose there is a `customers` table with `id` as the primary key and a `full_name` column. The program below uses an externally configured `DataSource` to insert a customer and print diagnostic data when JDBC throws an error:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, String fullName) throws SQLException {
        String sql = "INSERT INTO customers (id, full_name) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);
            statement.setString(2, fullName);
            statement.executeUpdate();

        } catch (SQLException exception) {
            logSqlExceptionChain(exception);
            throw exception; // Preserve the error for the calling layer to handle.
        }
    }

    private static void logSqlExceptionChain(SQLException exception) {
        int index = 1;

        for (SQLException current = exception;
             current != null;
             current = current.getNextException()) {

            System.err.printf(
                "JDBC error #%d: message=%s, SQLState=%s, vendorCode=%d%n",
                index++,
                current.getMessage(),
                current.getSQLState(),
                current.getErrorCode()
            );
        }
    }
}
```

The important control flow here is: `executeUpdate()` can throw `SQLException`; the `catch` block reads the error information; then `throw exception` propagates the original exception up to the application layer to decide whether to return a message, roll back, or report an error. The `try-with-resources` block still closes `PreparedStatement` and `Connection` on exit.

In this learning example, errors are printed using `System.err`. In a real application, you should use a structured logging system and **control message logging**: database messages may contain table names, SQL statements, or input data. Do not push sensitive information directly into logs or HTTP responses to end users.

If `getSQLState()` returns `null` or `getErrorCode()` returns `0`, **still preserve the message, the original exception, and the operation context**. Do not assign a fake SQLState or vendor code just for classification.

## 5. A Single Failure Can Contain Multiple `SQLException`s

`SQLException` provides `getNextException()` to chain subsequent SQL exceptions. A driver may use this chain when it needs to report multiple details, especially in operations like batches or when receiving multiple errors from the database.

```text
Initial SQLException
  ├── getMessage() / getSQLState() / getErrorCode()
  │
  └── getNextException()
          ├── Next SQLException
          │      └── getNextException()
          └── ...
```

Reading only the first exception may miss important details attached by the driver. You can traverse the chain:

```java
try {
    statement.executeUpdate();
} catch (SQLException exception) {
    for (SQLException current = exception;
         current != null;
         current = current.getNextException()) {

        System.err.println("SQLState: " + current.getSQLState());
        System.err.println("Vendor code: " + current.getErrorCode());
        System.err.println("Message: " + current.getMessage());
    }
    throw exception;
}
```

`getNextException()` is **different** from `getCause()`:

| Mechanism | Purpose |
|---|---|
| `getNextException()` | Advances to the next SQL exception chained by the driver |
| `getCause()` | Finds the general Java exception *cause*, such as a network error or I/O error |
| `getSuppressed()` | Reads secondary suppressed exceptions, such as errors arising when closing resources with `try-with-resources` |

When investigating complex incidents, preserve the original exception object or stack trace so these relationships are not lost. Do not treat the `nextException` chain and the `cause` chain as the same.

## 6. `SQLWarning`: Also Has Message, SQLState, and Vendor Code

In addition to errors that cause operations to fail, JDBC has **`java.sql.SQLWarning`**, a subclass of `SQLException`, used to provide warnings about the database or JDBC operation. Warnings **are usually not thrown like regular exceptions**; the program retrieves them via `getWarnings()` on `Connection`, `Statement`/`PreparedStatement`, or `ResultSet` as appropriate.

Example of reading a statement's warning chain after a command executes successfully:

```java
import java.sql.PreparedStatement;
import java.sql.SQLWarning;

try (PreparedStatement statement = connection.prepareStatement(
        "UPDATE customers SET full_name = ? WHERE id = ?")) {

    statement.setString(1, "Minh");
    statement.setLong(2, 101L);
    statement.executeUpdate();

    SQLWarning warning = statement.getWarnings();
    while (warning != null) {
        System.out.println("Warning message: " + warning.getMessage());
        System.out.println("Warning SQLState: " + warning.getSQLState());
        System.out.println("Warning vendor code: " + warning.getErrorCode());
        warning = warning.getNextWarning();
    }
}
```

`getNextWarning()` traverses the corresponding warning chain, unlike catching `SQLException` with `catch`. When you need to read warnings from a `ResultSet` or `Connection`, also call `getWarnings()` on **the exact object that generated the warning**.

Operational notes:

- Warnings can exist even when a statement returns a successful result; do not assume "no exception thrown" means "no issues reported."
- Warnings may be cleared when the object performs a new operation under the JDBC contract. Therefore, read them as soon as needed, before continuing to use the object.
- You can call `clearWarnings()` on the appropriate object if you want to clear recorded warnings; clearing them does not fix the cause of the warning.
- Not every operation or driver generates warnings. `getWarnings()` returns `null` when no warnings are recorded.

## 7. Using Diagnostic Information to Decide Handling Direction

The following examples illustrate how to analyze common cases without hardcoding the entire decision on message wording:

| Observation | Possible Interpretation | What to Verify Next |
|---|---|---|
| SQLState starts with `08` | Connection trouble | Network, database server, transaction state, and whether the statement may have executed |
| SQLState starts with `23` | Integrity violation | Unique key, foreign key, `NOT NULL`, `CHECK`; look up the driver's detailed code |
| SQLState starts with `40` | Transaction was rolled back / needs rollback | Contention type, isolation level, feasibility of retrying the entire transaction |
| SQLState starts with `42` | SQL syntax error or invalid access rule | SQL statement, schema, table/column names, and access permissions |
| SQLState is `null`, vendor code is `0` | Insufficient machine-readable codes for classification | Safely sanitized message, original exception, logs, and driver documentation |

SQLState classification is only an **orientation step**. For example, a class `23` error is not enough to conclude "customer already exists"; you must check the detailed code and actual constraint. Similarly, a class `08` error does not mean it is always safe to immediately resend a write statement, because you may not know how far the server processed the transaction.

Likewise, if a class `40` error occurs in a multi-statement transaction, only consider retrying **the entire transaction** after identifying the cause and ensuring the operation is safe to repeat. Do not perform infinite retries or retry a single statement when transaction state is unclear.

JDBC also defines several exception classes with classification semantics, such as `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, `SQLTimeoutException`, or `SQLIntegrityConstraintViolationException`. These types can assist handling, but not every driver maps all situations the same way. When building error handling mechanisms, consider **exception type, SQLState, vendor code, and transaction context** together.

## 8. Common Mistakes When Reading Error Information

| Error-Prone Practice | Why Is It Wrong? | Appropriate Practice |
|---|---|---|
| Parsing the message with `contains("duplicate")` to decide business errors | Wording depends on driver/locale/version | Classify using SQLState, vendor code, and the constraints of the DB in use |
| Treating `getErrorCode()` as a universal error code across all DBMSs | The same number can mean different things in different DBMSs | Identify the DBMS/driver name and version before looking up the code |
| Treating every `23xxx` SQLState as a duplicate key | Class `23` covers many different violations | Check the detailed code and related constraint |
| Assuming SQLState is always five non-null characters | A driver may lack error-coding information | Check for `null` and length before extracting the prefix |
| Printing only the first exception | May miss the `getNextException()` chain | Traverse the chain when full diagnostics are needed |
| Catching an error, logging only, and not rethrowing | The calling layer may think the operation succeeded | Actively decide how to respond; rethrow or convert to a business error preserving cause |
| Logging raw messages and SQL parameters to public logs | Can expose database structure or sensitive data | Apply access control, data filtering, and structured logging |

## 9. Exercise in Reading and Interpreting Errors

Suppose the application receives the following information:

```text
Message     : duplicate key value violates unique constraint "customers_pkey"
SQLState    : 23505
Vendor code : 0
```

Determine what can be concluded and what cannot yet be concluded:

1. **Can be concluded:** SQLState starts with `23`, relating to an integrity constraint violation; the detailed code `23505` along with the message indicates a uniqueness violation in a PostgreSQL context.
2. **Cannot be concluded:** vendor code `0` can be used to identify the same error across all DBMSs. Here, `0` provides no specific vendor code usable to distinguish the error type.
3. **Next steps:** confirm the affected table/constraint, inspect business data, and decide to return a clear response; do not let raw database error messages appear to the user.

If the error above is replaced with SQLState `40001`, shift the investigation toward rollback/serialization conflict; this **does not automatically permit a retry**. The decision to retry must consider the transaction scope and idempotent impact.

**Remember:** For JDBC errors and warnings, read `getMessage()` to understand the description, `getSQLState()` to identify the group, and `getErrorCode()` to look up in the **right** DBMS/driver. Check the `getNextException()` or `getNextWarning()` chain as needed; preserve the original exception and handle log information carefully so you can investigate while still protecting data.
