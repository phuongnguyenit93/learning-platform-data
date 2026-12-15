# Resource Dependency Order in a Single JDBC Query

## Goal

When executing a query with JDBC, the objects do not exist independently: `ResultSet` is created by `Statement`/`PreparedStatement`, and the statement is created from a `Connection`. Understanding this dependency helps you read results at the right time, release resources early, prevent connection leaks, and avoid returning an already-closed cursor.

Article scope: **a single synchronous SQL query execution via JDBC on Java 17+**, especially a `SELECT` returning multiple rows. These lifecycle principles remain valid in modern JDBC, even when the connection is provided by a pool or framework.

## 1. Dependency Chain and Ownership

~~~text
DataSource / connection pool  (managed at application level)
         |
         | getConnection()
         v
Connection                      (borrowed for a unit of work)
         |
         | prepareStatement(sql)
         v
PreparedStatement               (bound to Connection)
         |
         | setXxx(...) -> executeQuery()
         v
ResultSet                       (result bound to Statement)
         |
         | next(), getXxx(...)
         v
Java values / DTO / List        (data decoupled from JDBC)
~~~

- **`DataSource` or pool** provides `Connection`. With a pool, calling `Connection.close()` typically returns the connection to the pool. Do not create/close the entire pool for each query.
- **`Connection`** represents a JDBC session with the database; use it to create statements and manage transactions when the current scope owns the transaction.
- **`PreparedStatement`** extends `Statement` and is created by `Connection.prepareStatement(sql)`. It holds parameterized SQL, allows binding values, and executes the query.
- **`ResultSet`** is the traversal object for a result-producing execution. It depends on the statement that generated it; read rows using `next()` and `getXxx(...)` while the result set is still open.
- **DTO/record/List** created from the read data are ordinary Java objects. Once the required data is copied, they no longer depend on the connection, statement, or result set.

Distinguish between **creation/dependency relationships** and **resource closing ownership**: a method that calls `dataSource.getConnection()` itself usually must close the `Connection` it borrowed; if a method receives a `Connection` supplied by a caller or transaction manager, the caller/manager is the owner of the connection.

## 2. Open from Parent to Child; Close in Reverse Order

| Open Order | Action | Resource Available After This Step |
| --- | --- | --- |
| 1 | `dataSource.getConnection()` or `DriverManager.getConnection(...)` | `Connection` |
| 2 | `connection.prepareStatement(sql)` | `PreparedStatement` |
| 3 | `statement.setInt(...), setString(...), ...` | Parameters bound; no `ResultSet` yet |
| 4 | `statement.executeQuery()` | `ResultSet` |
| 5 | `resultSet.next()` and `getXxx(...)` | Data processed while all three resources remain valid |

Desired release sequence after finishing data processing:

~~~text
Close ResultSet
    -> close PreparedStatement
        -> close Connection (only if owned by this scope)
~~~

**Why close in reverse order?** Child objects may need their parent object while reading data or releasing resources. Closing `Connection` early can render the statement/result set unusable; closing the statement early closes its current result set. Even though JDBC has cascading close behavior, explicitly closing each opened resource makes scope and responsibility easy to verify.

Per JDBC, `Statement.close()` also closes its current `ResultSet` if present; re-executing a statement also automatically closes its current result set by default. Therefore, **do not keep a `ResultSet` to continue reading after closing or re-executing the statement that produced it**.

## 3. Recommended Rule: `try-with-resources`

`Connection`, `Statement`/`PreparedStatement`, and `ResultSet` all support `AutoCloseable`. Java's `try-with-resources` automatically calls `close()` upon exiting the scope, even on `return` or exceptions; resources declared together in the header are closed **from right to left**, i.e., in reverse opening order.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id, name FROM employee WHERE id >= ? ORDER BY id")) {

    statement.setInt(1, 2);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            int id = resultSet.getInt("id");
            String name = resultSet.getString("name");
            // Process id and name inside the resultSet scope.
        }
    } // 1. resultSet.close()
}     // 2. statement.close(); 3. connection.close()
~~~

This is an **illustrative snippet in an application that already has a `DataSource` and an `employee` table**, not a standalone runnable program. `ResultSet` is placed in a nested `try` block because parameters must be bound to `PreparedStatement` before calling `executeQuery()`. `PreparedStatement` and `Connection` are declared in the same header: the connection is created first, the statement second; Java automatically closes the statement first and then the connection.

If `prepareStatement` fails, the already-opened connection is still closed. If `executeQuery` or `resultSet.next()` fails, the already-opened resources in their respective scopes are still closed. If both the body and `close()` throw exceptions, the close exceptions normally appear in `Throwable.getSuppressed()` rather than replacing the primary exception; do not ignore them when diagnosing issues.

## 4. Complete Runnable Java 17+ Example

The example uses **H2 in-memory** to set up test data, then executes **a single SELECT** in `findEmployees`. H2 is only for illustration: the `Connection → PreparedStatement → ResultSet` relationship is standard JDBC and does not depend on H2. The JDK includes the JDBC API, but a database JDBC driver must be added.

Create the structure:

~~~text
jdbc-resource-order/
├── pom.xml
└── src/main/java/JdbcResourceDemo.java
~~~

`pom.xml` (Maven, Java 17; H2 driver 2.5.252):

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>jdbc-resource-order</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.5.252</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <mainClass>JdbcResourceDemo</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`src/main/java/JdbcResourceDemo.java`:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

public class JdbcResourceDemo {
    record Employee(int id, String name) {}

    static List<Employee> findEmployees(String url, int minimumId)
            throws SQLException {
        String sql = "SELECT id, name FROM employee "
                   + "WHERE id >= ? ORDER BY id";

        // Open parent -> child: Connection -> PreparedStatement.
        try (Connection connection = DriverManager.getConnection(url);
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setInt(1, minimumId);
            List<Employee> employees = new ArrayList<>();

            // ResultSet exists within the statement scope.
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    employees.add(new Employee(
                            rows.getInt("id"),
                            rows.getString("name")));
                }
            } // Close ResultSet first.

            return employees; // Data has been copied to records.
        } // Close PreparedStatement, then Connection.
    }

    public static void main(String[] args) throws SQLException {
        // Keep the in-memory DB across multiple connections just for the demo.
        String url = "jdbc:h2:mem:jdbc_order;DB_CLOSE_DELAY=-1";

        // Only prepares sample data; not part of the SELECT being studied.
        try (Connection connection = DriverManager.getConnection(url);
             Statement setup = connection.createStatement()) {
            setup.executeUpdate(
                    "CREATE TABLE employee "
                    + "(id INT PRIMARY KEY, name VARCHAR(40) NOT NULL)");
            setup.executeUpdate(
                    "INSERT INTO employee (id, name) VALUES "
                    + "(1, 'An'), (2, 'Binh'), (3, 'Chi')");
        }

        for (Employee employee : findEmployees(url, 2)) {
            System.out.println(employee.id() + ": " + employee.name());
        }
    }
}
~~~

From the `jdbc-resource-order` directory, run:

~~~bash
mvn -q compile exec:java
~~~

Program `stdout`:

~~~text
2: Binh
3: Chi
~~~

Trace of the **`SELECT` execution**: `findEmployees` opens a connection, creates a prepared statement, binds `minimumId = 2`, executes the SQL to obtain a `ResultSet`, reads each row into an `Employee`, closes the result set, and then automatically closes the statement and connection before returning `List<Employee>`. The application can still use the list after JDBC has closed because the `id` and `name` values have already been extracted from the cursor. `ORDER BY id` makes the output order deterministic; the `?` parameter is bound with `setInt` rather than concatenating input values directly into SQL.

In real applications, `DriverManager.getConnection(url)` is typically replaced by `dataSource.getConnection()` from a pool or a framework-managed JDBC mechanism. Keep the same lifecycle rules; do not close the application-wide `DataSource` after every query.

## 5. How Resource Dependencies Affect API Design

**Safe API:** return data that has been completely read within scope (`List<Employee>`, `Optional<Employee>`, record/DTO, or aggregated metrics), then close JDBC resources.

~~~java
// Idea for repository usage; the findEmployees method in the example above
// already follows this principle.
List<Employee> employees = findEmployees(url, 2);
// Here, ResultSet/Connection no longer need to remain open.
~~~

**Error-prone API:** create a `ResultSet` inside a method and return it to the caller while the connection or statement has already been closed:

~~~java
// WRONG: example of a method that should not be put into an application.
static ResultSet brokenQuery(Connection connection) throws SQLException {
    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT id, name FROM employee")) {
        return ps.executeQuery();
    } // ps closes here; the returned ResultSet is closed along with it.
}
~~~

In the broken snippet, even if the caller keeps the connection open, closing `PreparedStatement` when exiting `try` still renders the `ResultSet` unusable. If the connection is also inside `try-with-resources`, the dependency is severed at an even higher level. **Do not return a `ResultSet` outside the scope that owns the statement.**

If the result is very large, do not mechanically load everything into a `List`: process each row directly within the `ResultSet` scope or use a streaming API with an explicit closing contract ensuring the connection and statement remain open throughout consumption. `setFetchSize(...)` is only a hint to the driver and does not guarantee that all databases stream in the same way.

## 6. When the Connection Is Supplied Externally

A repository may receive a `Connection` already opened by the caller to participate in the same transaction. In that case, the method **only owns the statement and result set**, and does not close the connection:

~~~java
static int countEmployees(Connection connection, int minimumId)
        throws SQLException {
    String sql = "SELECT COUNT(*) FROM employee WHERE id >= ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setInt(1, minimumId);

        try (ResultSet rs = ps.executeQuery()) {
            rs.next();
            return rs.getInt(1);
        }
    } // Only closes ResultSet/PreparedStatement.
       // Caller decides commit/rollback and Connection close.
~~~

The snippet above is a method used in an application that already has a connection and table; it does not run standalone. Do not wrap `try (connection)` inside this method if the contract states that the caller manages the connection. If the transaction is managed by a framework (e.g., Spring), use the framework's integrated API and let the transaction manager coordinate the connection; avoid calling `commit`, `rollback`, or `close` manually on a connection it owns.

With manual transactions, call `commit()` only when all required operations have succeeded; errors must trigger `rollback()` per the transaction contract. In particular, do not rely on `Connection.close()` instead of `commit()` or `rollback()` while an active transaction remains open: the outcome can be driver-dependent. Resolve the transaction before returning the connection to the pool.

## 7. Common Lifecycle Pitfalls

| Situation | Consequence or Point to Remember | How to Handle |
| --- | --- | --- |
| Closing the connection before finishing reading the result set | Cursor/statement is no longer reliably usable | Read within the scope of the connection and statement |
| Returning `ResultSet` outside the statement's `try-with-resources` | Result set is already closed before the caller uses it | Return DTO/record/List or a callback with a clear scope |
| Calling `executeQuery()` a second time on the same statement while still reading the old result set | JDBC closes the statement's current result set by default | Finish reading the first result or use a separate statement for two simultaneous cursors |
| Forgetting to close statement/result set on error | May hold cursors, handles, and DB resources longer than needed | `try-with-resources` for each owned resource |
| Closing a connection supplied by the caller/transaction manager | Breaks a larger transaction scope | Document ownership clearly; only close resources opened by yourself |
| Building SQL input parameters by string concatenation | Escaping bugs and SQL injection risk | Use `PreparedStatement` with `?` placeholders and `setXxx` |
| Holding a result set open across slow processing/other I/O | Ties up connection/cursor, reducing pool capacity | Read or transform data promptly, then release |
| Holding `Blob`/`Clob` or column streams after closing scope | Some data depends on DB/transaction resources | Consume within scope, close streams, and call `free()` on LOBs when appropriate |

Note: a standalone `SELECT` usually does not need an explicit `commit()` in simple examples, but if the connection is in a manual transaction, the caller's transaction rules still apply. A `ResultSet` is not an in-memory snapshot of data that can be used arbitrarily after the connection closes.

## 8. Checklist for a JDBC Query

1. Identify who owns the `Connection`: the current method or the caller/framework.
2. Open `Connection` before creating `PreparedStatement`; bind all parameters before `executeQuery()`.
3. Keep `ResultSet` inside the statement's scope and read/map all required data there.
4. Use `try-with-resources` to close resources owned by the current scope in the order `ResultSet → PreparedStatement → Connection`.
5. Never return a closed JDBC cursor; return Java data or define a streaming API with explicit scope management.
6. If there is a transaction, handle `commit/rollback` according to ownership before finishing with the connection.
7. In pooled applications, close borrowed connections promptly to return them; do not close the entire pool at the end of a query.

**Remember:** `DataSource` provides `Connection`; `Connection` creates `PreparedStatement`; `PreparedStatement` creates `ResultSet`. **Open from outside in, read while the entire chain is alive, close from inside out.**

## Current References

- [Java SE 17 — `Statement`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): relationship between statement and result set, and result set closing mechanics.
- [Java SE 17 — `ResultSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): closing timing and cursor reading.
- [Java SE 17 — `AutoCloseable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): resources in `try-with-resources`.
- [H2 Database](https://github.com/h2database/h2database): H2 driver used specifically for the standalone example.
