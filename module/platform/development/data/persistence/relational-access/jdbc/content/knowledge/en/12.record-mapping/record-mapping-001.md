# Separating `ResultSet` Reading Logic from SQL Execution Logic in JDBC

## 1. The problem: one method is doing too much

With **JDBC (Java Database Connectivity)**, a query typically goes through the following steps: acquiring a `Connection`, creating a `PreparedStatement`, binding parameters, calling `executeQuery()`, iterating over the `ResultSet`, converting each row into a Java object, and closing resources. JDBC is a relational database access API; it does not automatically decide which domain object type a data row should become.

If all these steps are placed in a single method, query logic becomes mixed with mapping logic:

```java
List<User> findActiveUsers(DataSource dataSource) throws SQLException {
    String sql = "SELECT id, full_name, email, active "
               + "FROM app_user WHERE active = ? ORDER BY id";
    List<User> users = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setBoolean(1, true);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                // Data conversion rules are tightly coupled to this SQL statement.
                users.add(new User(
                    rs.getLong("id"),
                    rs.getString("full_name"),
                    rs.getString("email"),
                    rs.getBoolean("active")
                ));
            }
        }
    }
    return users;
}
```

This code may run fine, but when adding `findById()`, `findByEmail()`, or reports using the same `User` structure, it is easy to copy the `new User(...)` snippet into multiple places. Renaming columns, changing data types, or modifying conversion rules then has to be done across many methods. Testing the mapping is also forced to go through the entire query flow if it is not separated.

The **goal** of this article is to place *SQL execution* and *reading a single row* into two components with clear responsibilities, while still using plain JDBC and managing resources properly.

## 2. Separation of responsibilities

| Component | Responsible for | Should not do |
| --- | --- | --- |
| Repository/DAO | Choosing the SQL query, binding parameters, retrieving results, deciding whether to return a list or a single record | Repeating object construction from individual columns across multiple methods |
| `ResultSet` iterator | Calling `rs.next()`, deciding when to stop, collecting results | Containing conversion rules specific to every object type |
| `RowMapper<T>` | Receiving the **current row** and creating a `T` object | Running SQL itself, calling `rs.next()`, closing `ResultSet`/`Connection` |
| `DataSource` | Providing a `Connection` according to application configuration | Deciding how data is converted into domain objects |

```mermaid
flowchart LR
    A[Repository: SQL and parameters] --> B[PreparedStatement.executeQuery]
    B --> C[ResultSet: rs.next]
    C --> D[RowMapper: current row to User]
    D --> E[Java object]
```

A `RowMapper` is designed around the principle **one call = one current row = one object**. It reads the `ResultSet` but does not own the lifecycle of the `ResultSet`. This is the most important boundary of this separation pattern.

## 3. Complete example using plain JDBC

Suppose the relational database has the following table (`BOOLEAN` syntax may vary across DBMSs):

```sql
CREATE TABLE app_user (
    id        BIGINT       PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email     VARCHAR(255) NOT NULL,
    active    BOOLEAN      NOT NULL
);
```

The Java snippets below can be placed into separate files in the same package; Java 17+ is used for `record`. `DataSource` belongs to `javax.sql`, while `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException` belong to `java.sql`.

### Step 1: define the target object

```java
// User.java
public record User(long id, String fullName, String email, boolean active) {
}
```

`User` holds only domain data. It does not need to know about JDBC, table names, or SQL statements.

### Step 2: define the single-row mapping contract

```java
// RowMapper.java
import java.sql.ResultSet;
import java.sql.SQLException;

@FunctionalInterface
public interface RowMapper<T> {
    T mapRow(ResultSet rs) throws SQLException;
}
```

`@FunctionalInterface` allows using both standalone classes and lambda expressions. `SQLException` is declared because column reading operations can fail, for example when a column name does not exist or the driver cannot convert a data type.

### Step 3: convert a row into a `User`

```java
// UserRowMapper.java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UserRowMapper implements RowMapper<User> {
    @Override
    public User mapRow(ResultSet rs) throws SQLException {
        return new User(
            rs.getLong("id"),
            rs.getString("full_name"),
            rs.getString("email"),
            rs.getBoolean("active")
        );
    }
}
```

The `getLong`, `getString`, and `getBoolean` calls read only **the row the cursor is currently pointing to**. `UserRowMapper` must never call `rs.next()`: the repository is responsible for advancing the cursor and deciding how many rows to read. The `active` column in this example has a `NOT NULL` constraint, so `getBoolean()` does not introduce ambiguity between `false` and SQL `NULL`.

### Step 4: the repository only coordinates the query

```java
// JdbcUserRepository.java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class JdbcUserRepository {
    private static final String USER_COLUMNS = "id, full_name, email, active";

    private final DataSource dataSource;
    private final RowMapper<User> userMapper;

    public JdbcUserRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.userMapper = new UserRowMapper();
    }

    public List<User> findByActive(boolean active) throws SQLException {
        String sql = "SELECT " + USER_COLUMNS
                   + " FROM app_user WHERE active = ? ORDER BY id";
        List<User> users = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBoolean(1, active); // SQL parameter, do not concatenate input into SQL.

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    users.add(userMapper.mapRow(rs));
                }
            }
        }
        return users;
    }

    public Optional<User> findById(long id) throws SQLException {
        String sql = "SELECT " + USER_COLUMNS + " FROM app_user WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                User user = userMapper.mapRow(rs);
                if (rs.next()) {
                    throw new SQLException("Expected at most one user for id=" + id);
                }
                return Optional.of(user);
            }
        }
    }
}
```

In `findByActive()`, the repository calls `rs.next()` multiple times to build a `List<User>`. In `findById()`, it checks the row count and returns an `Optional<User>`. **Both reuse the same `UserRowMapper`**; changing how many rows are read does not change the mapping rules.

`try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` upon exiting scope, even if `mapRow()` throws `SQLException`. Do not return `ResultSet` outside the `try` block: it depends on open JDBC resources.

> **Example assumptions:** `id` and `active` are `NOT NULL`; selected columns have the exact names used by `UserRowMapper`. `DataSource` is already configured to access a database supporting the sample table. How the driver/pool is configured depends on the application environment and lies outside the mapper's responsibility.

## 4. Why not call `rs.next()` inside the mapper?

Right after receiving `ResultSet` from `executeQuery()`, the cursor is positioned **before the first row**. Only after `rs.next()` returns `true` is there a valid row to read. Inside a `while (rs.next())` loop, the iterator has already moved the cursor for the mapper.

Putting another `rs.next()` inside `mapRow()` causes each mapping call to jump to the next row again, leading to skipped rows, mismatched data, or reading past the end of results. The following example is **wrong**:

```java
// WRONG: both the outer loop and the mapper control the cursor.
User mapRow(ResultSet rs) throws SQLException {
    rs.next();
    return new User(rs.getLong("id"), rs.getString("full_name"),
                    rs.getString("email"), rs.getBoolean("active"));
}
```

Consistent rule: **the caller controls the cursor; the mapper only reads the current row**. Do not store `ResultSet` in a field, do not spawn asynchronous tasks using it after the repository returns, and do not call `close()` inside the mapper.

## 5. Data type mapping and `NULL` handling

`ResultSet.getXxx()` methods must be compatible with both the SQL type and the Java type. Common cases:

| SQL | JDBC reading method | Recommended Java type | Notes |
| --- | --- | --- | --- |
| `VARCHAR`, `CHAR` | `getString("name")` | `String` | Returns `null` if SQL `NULL` |
| `BIGINT NOT NULL` | `getLong("id")` | `long` | `getLong()` returns `0` on SQL `NULL`; use `wasNull()` if nullable |
| `BOOLEAN NOT NULL` | `getBoolean("active")` | `boolean` | `getBoolean()` returns `false` on SQL `NULL`; distinguish with `wasNull()` |
| `DECIMAL` | `getBigDecimal("amount")` | `BigDecimal` | Avoid using `double` for monetary values |
| `DATE` | `getDate("birthday")` then `toLocalDate()` | `LocalDate` | Check for `null` before converting |
| `TIMESTAMP` | `getTimestamp("created_at")` | `Timestamp` or time type conversion | Requires an explicit timezone convention when converting to `Instant` |

Example of a nullable `manager_id BIGINT NULL` column:

```java
long managerIdValue = rs.getLong("manager_id");
Long managerId = rs.wasNull() ? null : managerIdValue;
```

`wasNull()` reflects **the most recently read column**, so it must be called immediately after `getLong()`. With a compatible driver, you can consider `rs.getObject("manager_id", Long.class)`, but you should verify driver support. For a nullable `DATE` column:

```java
java.sql.Date sqlDate = rs.getDate("birthday");
java.time.LocalDate birthday =
    sqlDate == null ? null : sqlDate.toLocalDate();
```

Conversion rules (such as `NULL` to `null`, `DATE` to `LocalDate`) belong to the mapper. Decisions about which date to filter by or which column to sort on belong to the repository/SQL.

## 6. Column names, aliases, and the contract between SQL and mapper

`rs.getString("full_name")` looks up the **column label** in the result. If the SQL query uses an alias, the mapper must use the label after `AS` rather than assuming the original column name:

```sql
SELECT u.id,
       u.full_name AS display_name,
       u.email,
       u.active
FROM app_user u
WHERE u.id = ?;
```

A mapper reading `full_name` will be incompatible with the query above; it must read `display_name` or keep the alias `AS full_name`. Choose a consistent column-label contract for queries sharing the same mapper. In `JOIN` queries, explicitly alias columns that share identical names (`user_id`, `department_id`, etc.) to avoid mis-mapping.

Using column names/labels is generally more maintainable than column indices (`getString(2)`), because adding or reordering columns in `SELECT` will not silently alter the meaning of the column being read. Avoid overusing `SELECT *` when the mapper requires a specific set of columns.

## 7. Extension: reusing the JDBC loop itself

If multiple repositories share the same `Connection → PreparedStatement → ResultSet → List<T>` pattern, you can extract a **query executor** that accepts a mapper and a parameter-binding function. This is an optional level of abstraction; apply it only when code duplication genuinely occurs:

```java
@FunctionalInterface
interface ParameterBinder {
    void bind(PreparedStatement statement) throws SQLException;
}

final class JdbcQueryExecutor {
    private final DataSource dataSource;

    JdbcQueryExecutor(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    <T> List<T> query(String sql, ParameterBinder binder,
                      RowMapper<T> mapper) throws SQLException {
        List<T> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            binder.bind(statement);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(mapper.mapRow(rs));
                }
            }
        }
        return result;
    }
}
```

This snippet uses the types introduced earlier along with imports `javax.sql.DataSource`, `java.sql.*`, and `java.util.*`. Example invocation:

```java
List<User> activeUsers = executor.query(
    "SELECT id, full_name, email, active FROM app_user WHERE active = ?",
    statement -> statement.setBoolean(1, true),
    new UserRowMapper()
);
```

At this point, `JdbcQueryExecutor` owns resource lifecycles and row iteration, the repository owns SQL/parameters, and `UserRowMapper` owns single-row conversion. Dynamic parameters still use `PreparedStatement`; never concatenate user input directly into SQL strings. Spring JDBC's `JdbcTemplate` API applies a similar idea of passing a mapper into an executor, though the example above has no Spring dependency.

Note: `query()` illustrates a list-returning query that manages its own `Connection`. In an application using a **transaction** spanning multiple SQL statements, the executor must use the exact `Connection` managed by the transaction; do not open a new connection for each statement and assume they belong to the same transaction.

## 8. When one row does not correspond to one object

`RowMapper<T>` suits simple mappings: one row of `ResultSet` becomes one `User`, `Product`, or DTO. With a one-to-many `JOIN` query, a single order spans multiple result rows because each row includes another line item. Calling `new Order(...)` for every row would create duplicate orders.

Example:

```sql
SELECT o.id AS order_id, i.id AS item_id, i.product_name
FROM orders o
LEFT JOIN order_item i ON i.order_id = o.id
ORDER BY o.id, i.id;
```

In this case, you should group rows by `order_id` (for instance, using `LinkedHashMap<Long, Order>`), or use a function that processes the **entire `ResultSet`**, such as a `ResultSetExtractor<T>`. One-to-many grouping logic needs cursor/group control at the result-iteration layer; a row-level mapper only converts the slice of data within the row it receives. With `LEFT JOIN`, remember to check `item_id IS NULL` before creating an item. This is a result-modeling decision, not a reason for `RowMapper` to execute additional queries per row (which can lead to the N+1 query problem).

## 9. Testing after separation

Separation makes it possible to test two kinds of behavior independently:

- **Mapper:** does it read the right column labels, data types, and `NULL` values and build the right object? Does it accidentally call `next()` or `close()`?
- **Repository:** does it use the right SQL/filters, bind parameters properly, distinguish 0/1/many rows, and close resources on failure?

Example of testing the mapper with **JUnit 5 and Mockito** (both libraries must be declared in test scope):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;
import java.sql.ResultSet;
import org.junit.jupiter.api.Test;

class UserRowMapperTest {
    @Test
    void mapsCurrentRowWithoutMovingCursor() throws Exception {
        ResultSet rs = mock(ResultSet.class);
        when(rs.getLong("id")).thenReturn(7L);
        when(rs.getString("full_name")).thenReturn("An Nguyen");
        when(rs.getString("email")).thenReturn("an@example.test");
        when(rs.getBoolean("active")).thenReturn(true);

        User actual = new UserRowMapper().mapRow(rs);

        assertEquals(new User(7L, "An Nguyen", "an@example.test", true), actual);
        verify(rs, never()).next();
        verify(rs, never()).close();
    }
}
```

Integration tests for the repository against a test database should cover: returning an empty list/`Optional.empty()` when no rows exist, preserving order for multiple rows, properly binding query parameters, and ensuring returned results include all columns required by the mapper contract. Unit tests using a mocked `ResultSet` do not replace integration tests for verifying SQL/driver type compatibility.

## 10. Common pitfalls and how to avoid them

| Symptom | Common cause | Solution |
| --- | --- | --- |
| Skipped records or `Invalid cursor state` | Mapper calls `rs.next()` itself | Only the outer iteration loop calls `next()` |
| `Column ... not found` | SQL does not select all needed columns or uses different aliases | Keep column labels synchronized between `SELECT` and mapper |
| Nullable values become `0`/`false` | Using primitive getters without checking SQL `NULL` | Call `wasNull()` right after the getter, or use an appropriate object getter |
| Closed connection error, reading data after query finishes | Returning `ResultSet` outside the resource scope | Map to Java objects before closing resources |
| `JOIN` results duplicate parent objects | Mechanically applying one row = one object | Use a multi-row aggregator keyed by parent ID |
| Multiple queries open separate connections in one operation | Executor opens its own connection, separate from the transaction | Pass or use the connection/transaction managed by the orchestration layer |
| SQL injection vulnerability | Concatenating input values directly into SQL | Bind values through `PreparedStatement` |

## 11. Takeaways and self-check

When designing a JDBC data-reading feature, ask yourself:

1. Where are the query's SQL and parameters owned? Does that component properly manage `Connection` and `PreparedStatement`?
2. What is the single place that calls `rs.next()`? Is the mapper always called when the cursor is on a valid row?
3. Do all shared mappers receive the right column labels, JDBC types, and `NULL` conventions?
4. Are the returned objects independent of `ResultSet` after JDBC resources have closed?
5. Does the query produce one object per row, or does it need to group multiple rows into one object structure?

**Practice exercise:** add a `findByEmail(String email)` method to `JdbcUserRepository`, returning `Optional<User>`, binding the parameter with `setString(1, email)`, and reusing `UserRowMapper` without duplicating `rs.getXxx()` calls. Next, add a `birthday DATE NULL` column to the schema and to `User`; update the mapper to handle `null`, and verify that every query using the mapper selects this new column.

Core mindset: **the repository decides what to query and how many rows to read; the mapper decides what Java object a single current row becomes**. With this boundary, JDBC code stays readable, testable, and easy to evolve as data structures grow.
