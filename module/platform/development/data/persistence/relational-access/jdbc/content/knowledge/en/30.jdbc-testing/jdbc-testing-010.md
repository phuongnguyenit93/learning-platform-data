# Testing Resource Leaks When Operations Fail

A **JDBC** operation does not fail only when SQL syntax is wrong. Failures can happen right at `DataSource.getConnection()`, while creating a `PreparedStatement`, binding parameters, calling `executeQuery()`, reading `ResultSet.next()`, mapping rows into Java objects, `commit()`, `rollback()`, or inside `close()` itself. If code closes connections only along the happy path, even a small burst of failing requests can **exhaust the connection pool**, keep cursors/statements open too long, and cause unrelated requests to time out.

This lesson belongs to the **JDBC Testing** chapter of the **JDBC** module. Its goal is to systematically verify that `Connection`, `PreparedStatement`, and `ResultSet` are released **along every path**, including nested failures. We will write a DAO with clear resource ownership, build a fault-injection matrix, use **JUnit 5 + Mockito** to verify close ordering, test transactions and suppressed exceptions, and run against a **real JDBC driver + connection pool + database** to catch leaks that mocks cannot prove.

Keep in mind: a unit test verifying `Connection.close()` was called **does not prove** the pool reclaimed/evicted the physical connection or that the DB freed server cursors. Thorough tests combine **cleanup calls, resource state, release timing, and final DB data**.

## 1. What Is a JDBC Resource Leak?

A resource leaks when the application **fails to end its usage lifecycle on time**, leaving it held even when no valid work remains. JDBC has multiple layers:

| Resource | Who Creates It? | Normal End of Lifecycle | If Forgotten or Failing |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` / `DriverManager` | `Connection.close()` | Pool keeps connection marked borrowed; socket/session may linger |
| `PreparedStatement` / `Statement` | `Connection.prepareStatement()` / `createStatement()` | `Statement.close()` | Server-side cursor/statement, memory, or handles stay uncollected |
| `ResultSet` | `executeQuery()` / `getGeneratedKeys()` | `ResultSet.close()` | Cursors, buffers, and driver resources remain held |
| `InputStream` / `Reader` from BLOB/CLOB | `ResultSet.getBinaryStream()` / `getCharacterStream()` | Close stream in proper scope before closing `ResultSet` | Large reads can stall or keep buffers/streams open |
| Open transaction | `setAutoCommit(false)` followed by SQL | `commit()` or `rollback()` per outcome | Holds locks/snapshots; ambiguous state when returned to pool |
| Managed pool / `DataSource` | Application/container lifecycle | **Pool provider** shutdown API when app stops | Pool threads/sockets can outlive application lifecycle |

With a pooled `Connection`, `close()` normally returns the **logical connection** to the pool rather than closing the physical socket. Therefore, do not assert "socket count equals 0" after **each request**; verify **no connections remain improperly borrowed**. Only the lifecycle owner shuts down the whole pool at application shutdown using the implementation's API.

Related issues that are distinct from leaks:

- **Resource leak:** an execution path skips closing or fails to return a resource on time.
- **Long-running legitimate work:** a connection is still performing valid work; exceeding a short threshold does not automatically mean a leak.
- **Broken connection:** code called `close()`, yet the pool/driver failed to recover cleanly; verify physical connection eviction.
- **Transaction leak:** a connection returns without explicitly ending its transaction; `close()` is no guarantee `rollback()` succeeded.
- **DB-side resource retention:** even after client `close()`, drivers/networks can delay server cursor cleanup; observe the DB directly when needed.

## 2. Resource Ownership Rules and Close Order

A typical query forms an ownership chain:

```text
DataSource
  └─ Connection                    borrowed from pool
       └─ PreparedStatement        created from connection
            └─ ResultSet           created from executeQuery()
                 └─ BLOB stream    when streaming large values

Closing order:
BLOB stream → ResultSet → PreparedStatement → Connection
```

`try-with-resources` calls `close()` in **reverse** declaration order. If one resource fails to initialize, Java closes **only the resources already created**. This property matters when injecting faults into `prepareStatement()` or `executeQuery()`.

```java
try (Connection con = source.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read and process rows.
        }
    }
}
```

With this structure:

1. `getConnection()` fails → no valid `Connection` exists to close.
2. `prepareStatement()` fails → the acquired `Connection` **still closes**.
3. `setLong()` or `executeQuery()` fails → `PreparedStatement` and `Connection` close.
4. `rs.next()`, `rs.getXxx()`, or mapper fails → `ResultSet`, `PreparedStatement`, and `Connection` close.
5. Exiting the loop via `break` or `return` → cleanup still runs.
6. One resource's `close()` also fails → Java **still attempts to close remaining resources**, preserving error structure via suppressed exceptions.

`try-with-resources` guarantees **invoking** `close()` per Java rules; it does not guarantee every driver cleanup call succeeds. Tests must separate those two facts.

## 3. Sample Repository as the Subject Under Test

Suppose a relational table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL
);
```

A DAO using `DataSource` and `PreparedStatement` to read an account by primary key without leaking `ResultSet` outside its ownership scope:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class AccountReader {
    private static final String SQL = """
            SELECT id, owner_name, balance
            FROM accounts WHERE id = ?
            """;

    private final DataSource source;

    public record Account(long id, String ownerName, BigDecimal balance) {}

    public AccountReader(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public Optional<Account> findById(long id) throws SQLException {
        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(SQL)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                long accountId = rs.getLong("id");
                String ownerName = rs.getString("owner_name");
                BigDecimal balance = rs.getBigDecimal("balance");
                if (ownerName == null || balance == null) {
                    throw new SQLException(
                            "accounts data violates NOT NULL constraint");
                }
                return Optional.of(
                        new Account(accountId, ownerName, balance));
            }
        }
    }
}
```

Testable properties of this pattern:

- Uses parameterized SQL with `?`, never concatenating `id` into SQL strings.
- Borrows one `Connection` for **one** call and closes it after all statements and result sets close.
- **No row found** returns `Optional.empty()`, distinct from SQL or mapping failures, which throw exceptions.
- Returns a Java record decoupled from JDBC resources.
- Statement creation, execution, column reads, and mapping failures all pass through `try-with-resources`.

**Note:** `findById()` is a read-only query and does not alter `autoCommit`. Multi-step transactions are tested separately in Section 9.

## 4. Fault-Injection Matrix: Triggering Errors Along Every Path

Do not test only "query succeeds and returns a row." Different failure points decide **which resources were created** and therefore which must close:

| Fault Injection Point | Resources Already Created | Expected Cleanup | Data / Exception |
| --- | --- | --- | --- |
| `DataSource.getConnection()` | No connection yet | Never call close on a nonexistent connection | Propagates exact `SQLException` |
| `Connection.prepareStatement()` | `Connection` | Close connection | Never call close on an unreturned statement |
| `PreparedStatement.setLong()` | Connection + statement | Close statement then connection | Preserves bind failure |
| `PreparedStatement.executeQuery()` | Connection + statement | Close statement then connection | Preserves execute failure |
| `ResultSet.next()` | All three | Close result set, statement, connection | Preserves fetch failure |
| `ResultSet.getString()/getBigDecimal()` | All three | Close all three | Preserves column-read failure |
| Mapper throws `RuntimeException` | All three | Close all three | Never swallows mapper exception |
| `ResultSet.close()` | All three | Still close statement and connection | Close error surfaces if no prior error; otherwise suppressed |
| `PreparedStatement.close()` | Connection + statement | Still close connection | Close error reported/attached |
| `Connection.close()` | Connection | No remaining resources to close | Close error reported/attached; do not assume pool received it |
| `Statement.executeBatch()` | Connection + statement | Close statement, connection, roll back if transactional | Read `BatchUpdateException` when relevant |
| `Connection.commit()` | Connection/transaction | Handle exception and close/evict connection per policy | **Commit may have succeeded** even though client threw |
| `Connection.rollback()` | Connection/transaction | Preserve primary error, attempt safe close | Never report "rollback succeeded" when it throws |

This matrix is an **observable contract**. Tests must verify exact close call counts and order, while also ensuring business results never turn into false "successes" when cleanup fails.

## 5. Unit Testing with JUnit 5 and Mockito

To inject faults deterministically at each method, mock `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. These tests need no real database and can assert `close()` ordering.

The example below uses **JUnit Jupiter 5** and **Mockito**. The project must include matching test dependencies. Static imports are shown in full so it can be placed directly in `AccountReaderTest.java`.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class AccountReaderTest {
    DataSource source;
    Connection con;
    PreparedStatement ps;
    ResultSet rs;
    AccountReader reader;

    @BeforeEach
    void setUp() throws SQLException {
        source = mock(DataSource.class);
        con = mock(Connection.class);
        ps = mock(PreparedStatement.class);
        rs = mock(ResultSet.class);

        when(source.getConnection()).thenReturn(con);
        when(con.prepareStatement(anyString())).thenReturn(ps);
        when(ps.executeQuery()).thenReturn(rs);
        reader = new AccountReader(source);
    }

    @Test
    void closesAllOnSuccessfulRead() throws SQLException {
        when(rs.next()).thenReturn(true);
        when(rs.getLong("id")).thenReturn(42L);
        when(rs.getString("owner_name")).thenReturn("A");
        when(rs.getBigDecimal("balance"))
                .thenReturn(new BigDecimal("125.50"));

        Optional<AccountReader.Account> found = reader.findById(42L);

        assertTrue(found.isPresent());
        assertEquals(42L, found.orElseThrow().id());

        InOrder order = inOrder(rs, ps, con);
        order.verify(rs).close();
        order.verify(ps).close();
        order.verify(con).close();
    }

    @Test
    void closesAllWhenNoRow() throws SQLException {
        when(rs.next()).thenReturn(false);

        assertEquals(Optional.empty(), reader.findById(42L));
        InOrder order = inOrder(rs, ps, con);
        order.verify(rs).close();
        order.verify(ps).close();
        order.verify(con).close();
    }

    @Test
    void closesAllWhenFetchingThrows() throws SQLException {
        SQLException fetchFailure =
                new SQLException("fetch failed", "08006");
        when(rs.next()).thenThrow(fetchFailure);

        SQLException received = assertThrows(
                SQLException.class, () -> reader.findById(42L));

        assertSame(fetchFailure, received);
        InOrder order = inOrder(rs, ps, con);
        order.verify(rs).close();
        order.verify(ps).close();
        order.verify(con).close();
    }

    @Test
    void closesAllWhenMapperThrows() throws SQLException {
        when(rs.next()).thenReturn(true);
        when(rs.getLong("id")).thenReturn(42L);
        IllegalStateException mappingFailure =
                new IllegalStateException("mapping failed");
        when(rs.getString("owner_name"))
                .thenThrow(mappingFailure);

        IllegalStateException received = assertThrows(
                IllegalStateException.class,
                () -> reader.findById(42L));

        assertSame(mappingFailure, received);
        verify(rs).close();
        verify(ps).close();
        verify(con).close();
    }
}
```

Key assertions:

- `assertSame(original, received)` verifies the DAO **did not replace the original exception with a synthetic one**.
- `InOrder` verifies close ordering `ResultSet → PreparedStatement → Connection`.
- `verify(...).close()` proves the method was called, **not** that the pool reclaimed the physical connection.
- The "no row found" test is just as critical as error tests: early `return` paths must still close resources.

With any other mocking framework, the idea stays identical: inject a controlled fault, invoke the real repository method, and assert every created resource closed and the original failure remained intact.

## 6. Initialization Failures: Never Close Uncreated Resources

With `try-with-resources`, Java closes only values that were successfully initialized. Test these cases explicitly:

```java
@Test
void connectionAcquisitionFailureHasNoResourcesToClose()
        throws SQLException {
    SQLException openFailure = new SQLException("no connection", "08001");
    when(source.getConnection()).thenThrow(openFailure);

    SQLException received = assertThrows(
            SQLException.class, () -> reader.findById(42L));

    assertSame(openFailure, received);
    verifyNoInteractions(con, ps, rs);
}

@Test
void prepareStatementFailureStillClosesConnection()
        throws SQLException {
    SQLException prepareFailure =
            new SQLException("prepare failed", "42000");
    when(con.prepareStatement(anyString())).thenThrow(prepareFailure);

    SQLException received = assertThrows(
            SQLException.class, () -> reader.findById(42L));

    assertSame(prepareFailure, received);
    verify(con).close();
    verify(ps, never()).close();
    verify(rs, never()).close();
}

@Test
void parameterBindingFailureClosesStatementAndConnection()
        throws SQLException {
    SQLException bindFailure = new SQLException("invalid bind", "22000");
    doThrow(bindFailure).when(ps).setLong(1, 42L);

    assertSame(bindFailure, assertThrows(
            SQLException.class, () -> reader.findById(42L)));

    verify(ps).close();
    verify(con).close();
    verify(rs, never()).close();
}

@Test
void executeFailureClosesStatementAndConnection()
        throws SQLException {
    SQLException executeFailure =
            new SQLException("execute failed", "42000");
    when(ps.executeQuery()).thenThrow(executeFailure);

    assertSame(executeFailure, assertThrows(
            SQLException.class, () -> reader.findById(42L)));

    verify(ps).close();
    verify(con).close();
    verify(rs, never()).close();
}
```

These are **additional test methods** placed inside `AccountReaderTest` from Section 5, where fields, `@BeforeEach`, and static imports are already declared. Never place code outside a Java class directly.

A `getConnection()` failure differs from "the pool issued a connection and statement creation failed." When no connection was obtained, nothing exists for `Connection.close()`. Once a connection is acquired, even if statement preparation fails, **the caller still owns returning the connection**. These tests catch accidental refactors that pull `prepareStatement()` outside the resource-management block.

## 7. Suppressed Exceptions When `close()` Itself Fails

One JDBC failure can trigger cascading failures. For example, `ResultSet.next()` throws `SQLException A`; then `rs.close()` throws B, `ps.close()` throws C, and `con.close()` throws D.

```text
rs.next()      → A, primary failure
rs.close()     → B
ps.close()     → C
con.close()    → D

throw A
  ├─ suppressed: B
  ├─ suppressed: C
  └─ suppressed: D
```

Java's `try-with-resources` does not skip remaining cleanup just because one `close()` threw. The primary failure stays on top, while close failures attach via `Throwable.addSuppressed()`.

### Testing Three Simultaneous Close Failures

```java
@Test
void keepsMainFailureAndAllCloseFailures() throws SQLException {
    SQLException readFailure = new SQLException("read", "08006");
    SQLException rsCloseFailure = new SQLException("rs close");
    SQLException psCloseFailure = new SQLException("ps close");
    SQLException conCloseFailure = new SQLException("con close");

    when(rs.next()).thenThrow(readFailure);
    doThrow(rsCloseFailure).when(rs).close();
    doThrow(psCloseFailure).when(ps).close();
    doThrow(conCloseFailure).when(con).close();

    SQLException received = assertThrows(
            SQLException.class, () -> reader.findById(42L));

    assertSame(readFailure, received);
    assertArrayEquals(
            new Throwable[] {
                rsCloseFailure, psCloseFailure, conCloseFailure
            },
            received.getSuppressed());
    verify(rs).close();
    verify(ps).close();
    verify(con).close();
}
```

Because `readFailure` happened before closing began, it is the primary exception. If *no read error occurred* and `rs.close()` fails, the first close failure becomes the primary exception and subsequent close failures become suppressed. Test both scenarios.

```java
@Test
void closeFailureAfterSuccessIsReported() throws SQLException {
    when(rs.next()).thenReturn(false);
    SQLException closeFailure = new SQLException("rs close failed");
    doThrow(closeFailure).when(rs).close();

    SQLException received = assertThrows(
            SQLException.class, () -> reader.findById(42L));

    assertSame(closeFailure, received);
    verify(ps).close();
    verify(con).close();
}
```

These tests belong in `AccountReaderTest` from Section 5. **Never assume a failed close guarantees the resource stayed open**, nor assume the opposite—that release completed. With real drivers and pools, inspect session state and verify new borrows succeed.

## 8. Avoiding the `finally`-Masks-Original-Exception Anti-Pattern

Code shaped like this loses root failure details:

```java
Connection con = source.getConnection();
try {
    // SQL may throw original SQLException.
    runSql(con);
} finally {
    con.close();  // If this throws, it can overwrite the original SQLException.
}
```

Another mistake:

```java
try {
    runSql(con);
} catch (SQLException e) {
    logger.warning(e.getMessage());
    return false; // Swallows the SQL error and may hide an open transaction.
}
```

A better approach is **declaring resources directly in `try-with-resources`**, using `catch` only when translating into a domain exception with cause or deciding rollback/retry per policy. Avoid deeply nested manual `finally` blocks when Java syntax handles it cleanly.

When wrapping exceptions intentionally:

```java
public final class DataAccessFailure extends RuntimeException {
    public DataAccessFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

// At a repository/service boundary with an exception-wrapping policy:
try {
    performJdbcOperation();
} catch (SQLException sqlFailure) {
    throw new DataAccessFailure(
            "Unable to complete data operation", sqlFailure);
}
```

`performJdbcOperation()` is an illustrative method name that already handles complete resource cleanup; this snippet is not a standalone class. **Always preserve `cause`** so authorized handlers can inspect SQLState, vendor code, and suppressed exceptions on the underlying SQL failure. For production logging, remember driver messages/stack traces can contain SQL parameters or sensitive data; never dump raw exceptions indiscriminately to broad-access sinks.

## 9. Transactions: Testing Rollback, Commit, and State Reset

Testing resources on read-only queries is not enough. With `setAutoCommit(false)`, code must also manage **transaction state** before returning a connection to the pool:

1. Read the initial `autoCommit` state.
2. Start the transaction.
3. Execute multiple SQL statements on **the same connection**.
4. `commit()` on success; `rollback()` on failure if the transaction started.
5. Preserve the primary error when rollback or state restoration fails.
6. Restore connection state only after the transaction safely ended per driver signals; otherwise, the connection may need pool eviction.
7. Close the connection whether the transaction succeeded or failed.

Example DAO updating order status transactionally:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderStatusWriter {
    private final DataSource source;

    public OrderStatusWriter(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public int markConfirmed(long orderId) throws SQLException {
        String sql = "UPDATE orders SET status = ? WHERE id = ?";

        try (Connection con = source.getConnection()) {
            boolean originalAutoCommit = con.getAutoCommit();
            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                con.setAutoCommit(false);
                transactionStarted = true;

                int affected;
                try (PreparedStatement ps = con.prepareStatement(sql)) {
                    ps.setString(1, "CONFIRMED");
                    ps.setLong(2, orderId);
                    affected = ps.executeUpdate();
                }

                con.commit();
                transactionEnded = true;
                return affected;
            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                if (transactionStarted) {
                    try {
                        con.rollback();
                        transactionEnded = true;
                    } catch (SQLException | RuntimeException | Error rollbackFailure) {
                        if (rollbackFailure != failure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                    }
                }
                throw failure;
            } finally {
                if (transactionStarted && transactionEnded) {
                    try {
                        con.setAutoCommit(originalAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetFailure) {
                        if (primaryFailure != null) {
                            if (resetFailure != primaryFailure) {
                                primaryFailure.addSuppressed(resetFailure);
                            }
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }
}
```

This illustrates a **testable cleanup path**, not a complete production transaction framework. A `commit()` throwing `SQLException` due to a lost connection **may or may not have committed**; calling `rollback()` afterward does not prove it rolled back. Critical business mutations require idempotency keys, explicit statuses, and reconciliation on indeterminate commits.

Severe failures (`setAutoCommit(false)` failing after driver state changed, `rollback()` failing, dropped socket) require the pool/driver to **evict the physical connection**. The sample avoids restoring `autoCommit` if rollback failed; yet `close()` on a logical connection **does not guarantee every pool evicts broken connections**. Verify your pool and driver's invalidation/eviction policies.

## 10. Unit Testing Transactions Combined with Cleanup Failures

For `OrderStatusWriter`, mock each transaction state:

| Scenario | What Must Be Verified |
| --- | --- |
| Execution and `commit()` succeed | `commit()` called once, no rollback, `autoCommit` reset and closed |
| `executeUpdate()` throws `SQLException` | Rollback called, reset runs only after rollback succeeds, statement/connection closed |
| `PreparedStatement.close()` throws before commit | No commit, rollback runs, close error stays primary if no earlier error |
| `rollback()` also fails | Execute error primary, rollback suppressed, `autoCommit` never re-enabled |
| `Connection.close()` also fails | Primary error preserved, close failure suppressed |
| `commit()` throws | Indeterminate-outcome path runs; never returns business success |
| `setAutoCommit(false)` throws | Do not assume rollback started; connection still closed/evicted |
| `setAutoCommit(original)` throws | Prior exceptions preserved; caller sees cleanup error if no earlier failure |

JUnit 5 + Mockito example:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

class OrderStatusWriterTest {
    @Test
    void rollbackAndCloseFailuresAreSuppressed()
            throws SQLException {

        DataSource ds = mock(DataSource.class);
        Connection con = mock(Connection.class);
        PreparedStatement ps = mock(PreparedStatement.class);
        when(ds.getConnection()).thenReturn(con);
        when(con.getAutoCommit()).thenReturn(true);
        when(con.prepareStatement(anyString())).thenReturn(ps);

        SQLException executeFailure =
                new SQLException("write failed", "40001");
        SQLException rollbackFailure =
                new SQLException("rollback failed", "08006");
        SQLException closeFailure =
                new SQLException("close failed", "08006");

        when(ps.executeUpdate()).thenThrow(executeFailure);
        doThrow(rollbackFailure).when(con).rollback();
        doThrow(closeFailure).when(con).close();

        SQLException received = assertThrows(
                SQLException.class,
                () -> new OrderStatusWriter(ds).markConfirmed(42L));

        assertSame(executeFailure, received);
        assertArrayEquals(
                new Throwable[] {rollbackFailure, closeFailure},
                received.getSuppressed());
        verify(con).setAutoCommit(false);
        verify(con).rollback();
        verify(con, never()).setAutoCommit(true);
        verify(ps).close();
        verify(con).close();
        verify(con, never()).commit();
    }
}
```

Note the execution order: `PreparedStatement.close()` executes before the outer transaction `catch` block runs rollback (because the statement has an inner scope). A statement close error can itself trigger rollback even when `executeUpdate()` succeeded.

When `commit()` throws, unit tests can check that the DAO **does not return success** and releases resources, yet mocks cannot prove whether the database committed or rolled back. Use integration tests or request-ID reconciliation to confirm business state.

## 11. Testing Against a Real Database and Real Connection Pool

Mocks verify calls; **integration tests** verify how the driver and pool actually behave. Things Mockito alone cannot prove:

- After an SQL error, does the pooled connection return cleanly and serve subsequent borrows?
- Are broken connections detected and evicted rather than handed to another request?
- Are server-side cursors freed when a `ResultSet` closes early?
- Did the transaction roll back instead of holding locks/snapshots?
- Do timed-out or canceled queries release connections within real deadlines?
- Does the driver throw in `close()`, or how does `getConnection()` wait on the pool under concurrent load?

A practical test can pair **Testcontainers PostgreSQL** + **HikariCP** + **JUnit 5**. The code below checks that the pool returns to zero active borrowed connections after intentional SQL failures. Dependencies are needed for JUnit Jupiter, Testcontainers PostgreSQL/JUnit Jupiter, HikariCP, and the PostgreSQL JDBC driver.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.awaitility.Awaitility.await;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcPoolLeakIT {
    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void sqlErrorsDoNotLeaveConnectionsBorrowed() throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(postgres.getJdbcUrl());
        config.setUsername(postgres.getUsername());
        config.setPassword(postgres.getPassword());
        config.setMaximumPoolSize(2);
        config.setMinimumIdle(0);
        config.setConnectionTimeout(1_000);
        config.setPoolName("jdbc-leak-test");

        try (HikariDataSource pool = new HikariDataSource(config)) {
            for (int i = 0; i < 20; i++) {
                assertThrows(SQLException.class, () -> {
                    try (Connection con = pool.getConnection();
                         PreparedStatement ps = con.prepareStatement(
                                 "SELECT * FROM table_that_does_not_exist")) {
                        ps.executeQuery();
                    }
                });
            }

            await().atMost(Duration.ofSeconds(5)).until(
                    () -> pool.getHikariPoolMXBean()
                            .getActiveConnections() == 0);

            // Pool remains healthy after repeated failing SQL queries.
            try (Connection con = pool.getConnection()) {
                assertTrue(con.isValid(2));
            }
            await().atMost(Duration.ofSeconds(5)).until(
                    () -> pool.getHikariPoolMXBean()
                            .getActiveConnections() == 0);
        }
    }
}
```

### How to Read This Integration Test

1. Launches a PostgreSQL test container and a small pool so connection exhaustion would surface quickly.
2. Repeats intentional SQL errors in `executeQuery()`. Every borrow runs through `try-with-resources` and returns the connection.
3. Uses **Awaitility** to wait for the metric condition within a deadline rather than calling `Thread.sleep(1000)` and assuming pool counters updated.
4. Verifies that after repeated failures, a valid connection can still be borrowed.
5. Closes the pool at `try (HikariDataSource pool = ...)` scope exit; this is the **test lifecycle**, never something a DAO does on its own.

**Note:** `HikariPoolMXBean.getActiveConnections()` reports how many connections the pool counts as active when sampled. It does not prove every DB-side cursor closed, every transaction rolled back, or physical connections dropped to 0. Test and monitor those risks separately.

The `postgres:16-alpine` tag is an example for test environments; pick the version matching production and run with your target driver. Testcontainers needs a container runtime; Awaitility is an **additional** test dependency. Never point integration tests at production credentials or data.

## 12. Measuring Pool Exhaustion with Controlled Tests

A reliable leak detector uses a small pool with enough concurrent demand that any unreturned connection causes subsequent borrows to time out.

Example with `maximumPoolSize=1` in an **isolated test**, holding one connection while trying to borrow a second:

```java
try (Connection borrowed = pool.getConnection()) {
    // Pool has only one active connection.
    assertThrows(SQLException.class, pool::getConnection);
    // Requires a short connectionTimeout on the test HikariConfig.
}

// Once the logical connection closes, borrowing succeeds again.
try (Connection afterReturn = pool.getConnection()) {
    assertTrue(afterReturn.isValid(2));
}
```

**This tests pool behavior when connections run out**, not an example of application code holding connections deliberately. With `maximumPoolSize=1`, if configuration uses minimum idle or other active tasks exist, build an isolated fixture so the test stays deterministic.

Never run "hold connections to trigger timeouts" against production. Use a dedicated DB container, tiny test pool, and tight deadlines.

To distinguish leaks from slow queries:

- **Leak:** active connections stay elevated even after requests/jobs finish.
- **Legitimate slow queries:** active connections stay up while real work is actively executing.
- **Pool keeping multiple idle physical connections:** not a logical leak; pools keep idle physical connections open for reuse.

Correlate pool metrics with job boundaries and `close()` timestamps; looking at `active > 0` alone does not prove a leak.

## 13. Testing Early Exit, Streaming, and Cancellation

Multi-row reads risk leaking when callers exit early. Test all of these:

1. Caller stops after N rows via `break`/`return`.
2. Mapper detects invalid row data and throws `RuntimeException`.
3. `ResultSet.next()` throws `SQLException` midway through fetching.
4. Reading a BLOB/CLOB stream throws in `InputStream.read()`/`Reader.read()`.
5. HTTP client disconnects or request deadline expires, prompting worker cancellation.
6. Driver responds slowly to `Statement.cancel()` or `setQueryTimeout(...)`.

Scope-guarding pattern:

```java
public static long readAtMost(DataSource source, int limit)
        throws SQLException {
    if (limit < 0) throw new IllegalArgumentException("limit < 0");
    String sql = "SELECT id FROM accounts ORDER BY id";

    try (Connection con = source.getConnection();
         PreparedStatement ps = con.prepareStatement(
                 sql,
                 ResultSet.TYPE_FORWARD_ONLY,
                 ResultSet.CONCUR_READ_ONLY)) {
        // Configure statement BEFORE calling executeQuery().
        ps.setFetchSize(100);
        ps.setQueryTimeout(10);

        try (ResultSet rs = ps.executeQuery()) {
            long consumed = 0;
            while (consumed < limit && rs.next()) {
                long id = rs.getLong("id");
                consumed++;
            }
            return consumed;
        }
    }
}
```

This snippet sits **inside a class importing** `java.sql.*` and `javax.sql.DataSource`. It sets `setFetchSize(100)` and `setQueryTimeout(10)` **before** `executeQuery()`; when the loop exits early, `try-with-resources` still closes every resource.

If you only need N rows, pushing the limit into SQL (such as `LIMIT ?` where supported) is better so the DB does not generate unneeded rows. `setFetchSize` is only a hint, not proof of exact server streaming behavior.

### Testing Cancellation

`Statement.cancel()` is a **request** sent to the driver/DB, with no promise the statement halts instantly. In concurrency tests:

- Use `CountDownLatch` to track when the worker started the query.
- On another thread, signal cancel and invoke `Statement.cancel()` while a statement is active.
- Wait for worker termination **with a deadline**, asserting it closes `ResultSet`, `Statement`, and `Connection`.
- Inspect active pool counts; if the DB keeps running the query, collect server-side evidence as test privileges allow.
- Never assume `Thread.interrupt()` or `Future.cancel(true)` alone aborts blocking JDBC I/O.

With streaming under `autoCommit=false`, closing `ResultSet` **does not end the transaction**. Tests must assert `commit()`/`rollback()` and connection state before returning to the pool.

## 14. Batches and Generated Keys Also Create ResultSets That Need Closing

An often missed bug is that `Statement.getGeneratedKeys()` returns a **`ResultSet`**. On inserts, this resource also must close:

```java
String sql = "INSERT INTO customers(full_name) VALUES (?)";
try (Connection con = source.getConnection();
     PreparedStatement ps = con.prepareStatement(
             sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, name);
    ps.executeUpdate();
    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long id = keys.getLong(1);
            // Use id.
        }
    }
}
```

If `getGeneratedKeys()` or `keys.next()` throws, tests must verify the statement and connection still close. Generated-key support and returned ID types depend on DB and driver; do not rely on this SQL snippet alone to assume identical auto-ID behavior across all engines.

With `executeBatch()`:

```java
try (Connection con = source.getConnection();
     PreparedStatement ps = con.prepareStatement(
             "UPDATE accounts SET balance = ? WHERE id = ?")) {
    for (AccountChange change : changes) {
        ps.setBigDecimal(1, change.balance());
        ps.setLong(2, change.id());
        ps.addBatch();
    }
    ps.executeBatch();
}
```

This example references domain type `AccountChange` and list `changes` provided by the caller; declare them in your class when using this pattern. It shows **resource scoping** only; when full-batch atomicity is needed, start a transaction and roll back on `BatchUpdateException`. Tests must ensure `ps.close()` and `con.close()` run even on mid-batch failure, and inspect `getUpdateCounts()`/`getLargeUpdateCounts()` per driver behavior.

When using `Clob`, `Blob`, `SQLXML`, or similar JDBC objects, check dedicated cleanup APIs such as `free()` where supported by your object and driver; do not assume closing the statement always replaces explicit cleanup of an extracted LOB resource.

## 15. Concurrency Testing and Catching Failure-Time Races

A repository may behave cleanly under single-thread tests yet leak in stress tests when dozens of concurrent tasks fail simultaneously.

Test coordination example:

```text
Initialize pool maximumPoolSize = 3
  |
  +-- Worker A: borrow connection → SQL error at execute
  +-- Worker B: borrow connection → error inside mapper
  +-- Worker C: borrow connection → canceled mid-fetch
  +-- Worker D: waits on pool since all 3 slots are active
  |
  +-- Release latch for A/B/C to finish
  +-- A/B/C close resources in finally / try-with-resources
  +-- D acquires a connection before deadline
  +-- Pool active → 0 once all work completes
```

Use `CountDownLatch`, `CyclicBarrier`, or equivalent synchronizers to create **reproducible failure points**. Arbitrary `Thread.sleep()` calls cause flaky tests and can mask real races.

Verify at least:

- No mutable `Connection` or `PreparedStatement` is shared across concurrent requests.
- Active connections never exceed pool limits and drop back once tasks complete.
- Tasks waiting to borrow never hang indefinitely after prior tasks fail.
- Canceling one task never closes another task's connection.
- When the pool evicts broken connections, subsequent tasks receive healthy connections rather than unsafe physical ones.
- No background thread or queue retains references to closed result sets.

Acceptance criteria should go beyond "test finished without timing out": check **pool metrics, individual worker results, cleanup counts, and final data**.

## 16. Leak Detection: Diagnostic Aid, Not Proof on Its Own

Connection pools often provide statistics and long-borrow detection. For instance, HikariCP exposes a **leak detection threshold** for diagnostics:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(user);
config.setPassword(password);
config.setMaximumPoolSize(4);
config.setLeakDetectionThreshold(10_000); // milliseconds, illustrative only.
```

This threshold makes the pool **warn** if a connection stays borrowed longer than configured. It does not fix wrong `Connection.close()` calls, never rolls back transactions automatically, and cannot reliably distinguish real leaks from legitimate long queries. In production, base thresholds on actual connection-hold latency distributions and logging/security policies.

When testing, monitor:

| Metric | Meaning During Fault Testing |
|---|---|
| Active connections | Are logical connections borrowed without being returned? |
| Idle connections | Are healthy connections still available, or depleted? |
| Pending / awaiting borrow | Are tasks stuck waiting for a connection? |
| Borrow / usage duration | How long are resources held after request failure? |
| Connection timeout count | Are unrelated requests starting to suffer? |
| Leak detection warnings | Did any path hold a connection unusually long? |
| DB active sessions / cursors | Were server-side resources released? |
| Transaction state / locks | Is an unclosed transaction holding locks or snapshots? |

**Pool active returning to 0 is useful evidence yet incomplete:** mock tests must still prove close order and exception preservation, integration tests must verify data/transactions, and DB-side cursors/sessions may need dedicated inspection.

Never log raw `PreparedStatement.toString()`, bind values, SQL with PII, or full exception messages during leak tests. Log only query IDs, trace IDs, SQLState, borrow duration, and connection counts. If tests use canary data, ensure driver/pool logs do not accidentally emit sensitive values.

## 17. Anti-Patterns to Avoid

| Anti-Pattern | Why It Fails | Alternative |
|---|---|---|
| Testing only successful queries | Zero proof of cleanup on exception paths | Inject faults at every stage |
| Closing connection in `if (success)` branch | Failures skip cleanup | `try-with-resources` around connection |
| Calling `close()` in `finally` without suppressed tracking | Close error masks primary SQL error | `try-with-resources` or proper `addSuppressed()` |
| Mocking `Connection.close()` and claiming zero pool leaks | Mocks do not prove physical pooling | Integration tests with real pool and driver |
| Asserting only "no exception" | Code might swallow errors or misclose | Assert primary error, suppressed errors, close order |
| Using `Thread.sleep()` to force races | Flaky test outcomes | Latches/barriers and finite deadlines |
| Asserting physical sockets drop to 0 per request | Pools intentionally keep idle connections | Measure active/borrowed; close pool at lifecycle end |
| Resetting `autoCommit(true)` after failed `rollback()` | Can leave unsafe transaction state | Separate transaction status; evict suspect connections |
| Treating `commit()` timeout as rollback | Commit may have succeeded | Request ID/idempotency and reconciliation |
| Closing `ResultSet` while leaving transaction open | Locks/snapshots remain held | End transactions explicitly |
| Returning `ResultSet` outside repository | Unclear ownership of statement/connection close | Return DTOs or use scoped callbacks |
| Shutting down the pool inside a DAO on one error | Breaks unrelated concurrent requests | DAOs only close logical connections |
| Ignoring `getGeneratedKeys()` ResultSet | Easy to leak auxiliary cursors | Close generated keys via `try-with-resources` |
| Marking PASS just because no leak warning fired | Threshold may be too high or disabled | Assert resource counts and close behavior |
| Fault-testing by taking down production DB | Hurts users and hard to recover | Dedicated Testcontainers / sandbox DB |

## 18. Practice Exercises

**Exercise 1 — Fault Matrix.** For the DAO in Section 3, add a test failing at `rs.getBigDecimal("balance")` and verify `ResultSet`, `PreparedStatement`, and `Connection` close in order. Explain why asserting only `verify(con).close()` is inadequate.

**Exercise 2 — Close Also Fails.** Simulate `executeQuery()` throwing SQLException A, `ps.close()` throwing SQLException B, and `con.close()` throwing SQLException C. Verify the caller receives A with B and C in `getSuppressed()`. Then test when reading succeeded and only close fails.

**Exercise 3 — Transaction Failure.** Write tests for `OrderStatusWriter`: UPDATE fails, rollback succeeds, and `autoCommit` resets; another test where rollback fails so `autoCommit` is not reset. Explain how to verify a real pool does not reissue a broken connection in integration tests.

**Exercise 4 — Indeterminate Commit.** In an order system, `commit()` throws a disconnect error after the server already committed. Why can't mock tests prove DB rollback? Design a request key and reconciliation query to prevent duplicate orders.

**Exercise 5 — Pool Exhaustion Test.** Configure a pool with `maximumPoolSize=1` and a short `connectionTimeout`. Hold one connection intentionally in a test block, assert a second borrow times out, and verify borrowing works again after return. Then propose a test detecting leaks across 100 failing requests.

**Exercise 6 — Large Stream Reading.** Query a BLOB via `ResultSet.getBinaryStream()`, copy to a mock `OutputStream` that throws `IOException` after N bytes. Design nested cleanup scopes for the input stream, result set, statement, and connection; verify zero active borrows remain afterward.

**Exercise 7 — Cancel Race.** One thread is inside `ResultSet.next()` while another sends a cancel signal. Use `CountDownLatch` to align cancellation, verify whether your driver supports `Statement.cancel()`, and prove the worker finishes cleanup within a configured deadline.

## 19. Checklist for Anti-Leak JDBC Tests

- [ ] Is ownership clear for `Connection`, `PreparedStatement`, `ResultSet`, and auxiliary streams?
- [ ] Is `try-with-resources` used at every level, with no JDBC resource returned past a closed scope?
- [ ] Are failures injected at borrow, prepare, bind, execute, fetch, getter/mapper, commit, rollback, and close?
- [ ] Are `Optional.empty()` / early `return` / `break` paths tested?
- [ ] Do tests assert the **exact primary failure** and inspect `getSuppressed()` when cleanup also fails?
- [ ] Do tests verify close order `ResultSet.close() → Statement.close() → Connection.close()`?
- [ ] When `getConnection()` fails, does code avoid trying to close an unacquired connection?
- [ ] For transactions, do tests verify rollback, commit, state resets, and failing-rollback paths?
- [ ] Do tests avoid assuming `Connection.close()` automatically rolls back or evicts broken physical connections?
- [ ] Are there integration tests with real driver, DB, and pool confirming active counts and re-borrowability?
- [ ] Are concurrency, timeouts, and cancellation tested using latches/deadlines instead of arbitrary sleeps?
- [ ] For batches, generated keys, and BLOBs, are all auxiliary ResultSets/streams closed?
- [ ] Are pool active/idle/pending counts, borrow durations, and leak warnings tracked contextually?
- [ ] Do tests avoid logging SQL parameters, credentials, PII, or sensitive exception payloads?
- [ ] When `commit()` is ambiguous, does logic reconcile idempotently instead of blindly retrying writes?
- [ ] Do disconnect and pool-exhaustion tests run strictly in bounded test environments?

**Testing resource leaks when operations fail** takes more than asserting "`close()` was called." At the Java layer, unit tests inject faults at every step and confirm **the right resources close, in the right order, while preserving the primary exception**. At the integration layer, verify **the pool truly reclaims logical connections, the DB holds no stray transactions/cursors, and future work can keep borrowing**. Combining both layers keeps a few failing requests from snowballing into system-wide connection exhaustion.
