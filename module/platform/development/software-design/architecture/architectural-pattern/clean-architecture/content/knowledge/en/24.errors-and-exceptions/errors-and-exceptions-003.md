# Translating Infrastructure Errors into Meanings Committed by the Port Contract

## 1. Why Must an Adapter Translate Errors?

A use case needs to read an account by ID. The application defines the `AccountReader` port; a JDBC adapter implements the port using SQL. When the database loses connection, JDBC throws `SQLTransientConnectionException`. If this exception passes through the use case to the REST controller, both the application and the interface inadvertently depend on driver/database details.

The problem is not just the class name. A single `SQLException` can represent many different situations:

- No matching record exists.
- Unable to connect, or storage is temporarily unavailable.
- Invalid SQL statement or incompatible schema.
- Stored data cannot be converted into a valid domain model.
- Transaction failed, or write outcome is unknown.

A port must commit to **meanings that the caller can act on**, not whichever exception class a library happens to throw. The adapter translates infrastructure failures into results/errors belonging to the port contract; the application decides what they mean for the use case; the inbound adapter converts that result into HTTP, GraphQL, CLI, or the corresponding interface.

This lesson belongs to the **Errors and Exceptions** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module aims to separate business policy from UI, databases, and frameworks according to the Dependency Rule, designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to change.

After this lesson, you will be able to determine which errors belong to domain/application/infrastructure, write an error contract for an output port, translate `SQLException` without leaking vendor types, preserve the root cause, map errors to protocols, and test each boundary.

## 2. Distinguishing Business Outcomes from Technical Failures

A good contract clearly distinguishes situations that callers must handle differently.

| Situation | Meaning in the Contract | Example Representation |
| --- | --- | --- |
| Read succeeded | Data exists | `Optional.of(account)` |
| No record found | Query completed, record does not exist | `Optional.empty()` |
| Infrastructure temporarily unavailable | Cannot complete operation right now | `AccountStoreUnavailable` |
| Other storage failure | Operation failed, must be handled as system error | `AccountReadFailure` |
| Invalid stored data | Row cannot be mapped to domain model | `AccountDataIntegrityFailure` |
| Business rule violation | Data exists, but action is not allowed | Dedicated domain/application error |

**Never turn a database error into `Optional.empty()`.** If the connection fails, saying "account not found" is false and can cause callers to ignore the failure or return an inaccurate 404.

### 2.1. Which Layer Owns Which Error?

| Layer | Responsibility | Example |
| --- | --- | --- |
| Domain | Invariants and business rules | Balance cannot be negative; status does not allow transfer |
| Application | Orchestrating use cases and defining port contracts | Account does not exist; read operation unavailable per contract |
| Outbound adapter | Translating driver/storage details into the contract | `SQLException` → `AccountStoreUnavailable` |
| Inbound adapter | Translating application errors to protocol | `AccountNotFound` → HTTP 404 |

An error may be translated across multiple boundaries, but **each translation must change the level of meaning**, not merely rename a class. Domain should not know `SQLState`; application should not know HTTP status codes; the REST controller should not parse JDBC error codes.

## 3. Defining the Error Contract at the Output Port

Example using Java 17, with a small domain model:

```java
// example/domain/Account.java
package example.domain;

public record Account(String id, String ownerName) {
    public Account {
        if (id == null || id.isBlank()
                || ownerName == null || ownerName.isBlank()) {
            throw new IllegalArgumentException("Invalid account");
        }
    }
}
```

The application owns the port and the error types that callers need to understand:

```java
// example/application/AccountReader.java
package example.application;

import example.domain.Account;
import java.util.Optional;

/**
 * Contract:
 * - Optional.empty(): query succeeded, but no account exists.
 * - AccountStoreUnavailable: storage is temporarily unable to serve.
 * - AccountReadFailure: read operation failed due to another technical error.
 * - AccountDataIntegrityFailure: stored data is invalid for the domain.
 */
public interface AccountReader {
    Optional<Account> findById(String accountId);
}
```

```java
// example/application/AccountReadFailure.java
package example.application;

public class AccountReadFailure extends RuntimeException {
    public AccountReadFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/AccountStoreUnavailable.java
package example.application;

public final class AccountStoreUnavailable extends AccountReadFailure {
    public AccountStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/AccountDataIntegrityFailure.java
package example.application;

public final class AccountDataIntegrityFailure extends AccountReadFailure {
    public AccountDataIntegrityFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

These exceptions live in the application layer because they express **the contract the use case requires from storage**. They contain no `SQLException`, `SQLState`, driver names, or ORM classes. `AccountReadFailure` is the general failure; subtypes allow callers to distinguish cases that require different behavior.

If an error is an expected outcome and callers frequently branch on it, an explicit result type such as `sealed interface ReadResult` can be used instead of an exception. There is no need to create both a `Result` and an exception for the same case if doing so does not make the contract clearer. In this example, `Optional` represents not found, while exceptions represent operations that could not complete.

## 4. JDBC Adapter Translates Errors According to the Contract

### 4.1. SQL Failure Translator

Do not let every repository parse `SQLState` in its own ad-hoc way. Place classification in an adapter-owned component:

```java
// example/adapter/jdbc/SqlFailureTranslator.java
package example.adapter.jdbc;

import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import java.sql.SQLException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTransientException;

public final class SqlFailureTranslator {

    public AccountReadFailure translate(SQLException failure) {
        if (isTemporarilyUnavailable(failure)) {
            return new AccountStoreUnavailable(
                    "Account store is temporarily unavailable", failure);
        }
        return new AccountReadFailure(
                "Unable to read account data", failure);
    }

    private boolean isTemporarilyUnavailable(SQLException failure) {
        for (SQLException current = failure;
             current != null;
             current = current.getNextException()) {

            if (current instanceof SQLTransientException
                    || current instanceof SQLRecoverableException) {
                return true;
            }

            String state = current.getSQLState();
            if (state != null && state.startsWith("08")) {
                // SQLState class 08: connection exception.
                return true;
            }
        }
        return false;
    }
}
```

This is an **illustrative rule**, not a classifier accurate for every driver. `SQLTransientException` and `SQLRecoverableException` carry JDBC hints; SQLState class `08` typically indicates connection errors. Drivers may report different SQLStates or vendor codes, and a connection failure does not prove a prior write request did not succeed. For a specific system, check the driver documentation and add classifiers and tests for real error codes.

The translator preserves `failure` as the `cause`. This allows internal logs and telemetry to investigate the root cause while callers depend only on application exceptions.

### 4.2. Repository Prevents `SQLException` from Escaping the Adapter

```java
// example/adapter/jdbc/JdbcAccountReader.java
package example.adapter.jdbc;

import example.application.AccountDataIntegrityFailure;
import example.application.AccountReader;
import example.domain.Account;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;
import java.util.Objects;

public final class JdbcAccountReader implements AccountReader {
    private final DataSource dataSource;
    private final SqlFailureTranslator failures;

    public JdbcAccountReader(
            DataSource dataSource, SqlFailureTranslator failures) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
        this.failures = Objects.requireNonNull(failures, "failures");
    }

    @Override
    public Optional<Account> findById(String accountId) {
        String sql = """
                SELECT id, owner_name
                FROM accounts
                WHERE id = ?
                """;

        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, accountId);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(toDomain(rows));
            }
        } catch (SQLException ex) {
            throw failures.translate(ex);
        }
    }

    private Account toDomain(ResultSet row) throws SQLException {
        String id = row.getString("id");
        String ownerName = row.getString("owner_name");
        try {
            return new Account(id, ownerName);
        } catch (IllegalArgumentException ex) {
            throw new AccountDataIntegrityFailure(
                    "Stored account data violates domain invariants", ex);
        }
    }
}
```

The adapter does three clear things:

1. `Optional.empty()` is returned only when the query runs successfully and finds no row.
2. `SQLException` is passed through `SqlFailureTranslator`; callers never see JDBC types.
3. Rows that violate domain invariants are translated into `AccountDataIntegrityFailure`, preserving the `cause`.

`AccountDataIntegrityFailure` is a runtime exception so it will not be mistakenly caught by `catch (SQLException)` and turned into a connection failure. The SQL query lists columns explicitly; the adapter never returns `ResultSet`, JPA entities, or driver types across the port.

In a real application, constructors should validate dependencies with `Objects.requireNonNull`; transactions, timeouts, connection pools, and logging are configured in adapters or the composition root. The example omits that configuration to focus on the error boundary.

## 5. Use Case Converts Port Outcomes into Action Semantics

The port signals "no record" with `Optional.empty()`. The use case decides what that means in the business context:

```java
// example/application/AccountNotFound.java
package example.application;

public final class AccountNotFound extends RuntimeException {
    public AccountNotFound(String id) {
        super("Account not found: " + id);
    }
}
```

```java
// example/application/GetAccountInputPort.java
package example.application;

public interface GetAccountInputPort {
    AccountDetails execute(String accountId);
}
```

```java
// example/application/AccountDetails.java
package example.application;

public record AccountDetails(String id, String ownerName) {}
```

```java
// example/application/GetAccountInteractor.java
package example.application;

import java.util.Objects;

public final class GetAccountInteractor implements GetAccountInputPort {
    private final AccountReader accounts;

    public GetAccountInteractor(AccountReader accounts) {
        this.accounts = Objects.requireNonNull(accounts);
    }

    @Override
    public AccountDetails execute(String accountId) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("Missing account ID");
        }
        var account = accounts.findById(accountId)
                .orElseThrow(() -> new AccountNotFound(accountId));
        return new AccountDetails(account.id(), account.ownerName());
    }
}
```

The interactor does not catch `AccountStoreUnavailable` and pretend the account does not exist. Errors defined in the port contract propagate to the caller; the inbound adapter decides how to represent them. If a use case can recover or add context, it can catch a specific port exception and translate it into a use-case-specific error, but only when the meaning genuinely changes.

## 6. Inbound Adapter Translates Application Errors into HTTP

The REST controller should not know `SQLState` or `SQLTransientConnectionException`. It handles the errors that the application commits to:

```java
// example/adapter/rest/AccountErrors.java
package example.adapter.rest;

import example.application.AccountNotFound;
import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class AccountErrors {

    @ExceptionHandler(AccountNotFound.class)
    public ResponseEntity<ProblemDetail> notFound() {
        return response(HttpStatus.NOT_FOUND,
                "Account not found");
    }

    @ExceptionHandler(AccountStoreUnavailable.class)
    public ResponseEntity<ProblemDetail> unavailable() {
        return response(HttpStatus.SERVICE_UNAVAILABLE,
                "Service is temporarily unavailable");
    }

    @ExceptionHandler(AccountReadFailure.class)
    public ResponseEntity<ProblemDetail> readFailure() {
        return response(HttpStatus.INTERNAL_SERVER_ERROR,
                "Unable to process the request");
    }

    private ResponseEntity<ProblemDetail> response(
            HttpStatus status, String detail) {
        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        return ResponseEntity.status(status).body(body);
    }
}
```

More specific handlers are declared separately because `AccountStoreUnavailable` extends `AccountReadFailure`. Spring selects the best-matching handler by exception type; there is no need to rely on declaration order to distinguish the two.

The mapping above is a REST contract choice:

| Application Error | HTTP in Example | Meaning |
| --- | --- | --- |
| `AccountNotFound` | 404 | Resource does not exist |
| `AccountStoreUnavailable` | 503 | Infrastructure temporarily unable to serve |
| Other `AccountReadFailure` | 500 | Unexpected system error |

Never return `SQLException` messages/causes, SQL statements, hostnames, credentials, or stack traces to clients. Log the original exception on the server with a correlation ID and safe metadata; avoid duplicate logging across layers or recording sensitive data.

A CLI can map the same `AccountNotFound` to exit code 4 and `AccountStoreUnavailable` to a temporary-failure exit code; GraphQL can use an error extension such as `ACCOUNT_STORE_UNAVAILABLE`. **The application does not need to import `HttpStatus`, GraphQL error types, or `System.exit`.**

## 7. Testing: Verifying Both Meaning and Cause

### 7.1. Testing the SQL Translator

```java
// example/adapter/jdbc/SqlFailureTranslatorTest.java — JUnit 5
package example.adapter.jdbc;

import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SqlFailureTranslatorTest {
    private final SqlFailureTranslator translator =
            new SqlFailureTranslator();

    @Test
    void mapsConnectionFailureToUnavailableAndPreservesCause() {
        var sql = new SQLTransientConnectionException(
                "connection pool exhausted", "08001");

        AccountReadFailure result = translator.translate(sql);

        assertInstanceOf(AccountStoreUnavailable.class, result);
        assertSame(sql, result.getCause());
    }

    @Test
    void mapsUnknownSqlFailureToGenericReadFailure() {
        var sql = new SQLException("driver error", "HY000");

        AccountReadFailure result = translator.translate(sql);

        assertEquals(AccountReadFailure.class, result.getClass());
        assertSame(sql, result.getCause());
    }

    @Test
    void inspectsChainedSqlExceptions() {
        var root = new SQLException("wrapper", "HY000");
        root.setNextException(
                new SQLException("connection lost", "08006"));

        AccountReadFailure result = translator.translate(root);

        assertInstanceOf(AccountStoreUnavailable.class, result);
        assertSame(root, result.getCause());
    }
}
```

These tests verify mapping according to the classifier rules and cause preservation. They do not prove that SQLStates from every production driver are classified properly; add tests for real driver codes.

### 7.2. Testing the JDBC Adapter Distinguishes "No Row" from "Database Error"

```java
// example/adapter/jdbc/JdbcAccountReaderTest.java — JUnit 5 + Mockito
package example.adapter.jdbc;

import example.application.AccountDataIntegrityFailure;
import example.application.AccountStoreUnavailable;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLTransientConnectionException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class JdbcAccountReaderTest {
    @Test
    void returnsEmptyOnlyWhenQuerySucceedsWithoutRows() throws Exception {
        DataSource source = mock(DataSource.class);
        Connection connection = mock(Connection.class);
        PreparedStatement statement = mock(PreparedStatement.class);
        ResultSet rows = mock(ResultSet.class);
        when(source.getConnection()).thenReturn(connection);
        when(connection.prepareStatement(anyString())).thenReturn(statement);
        when(statement.executeQuery()).thenReturn(rows);
        when(rows.next()).thenReturn(false);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        assertTrue(reader.findById("A-1").isEmpty());
        verify(statement).setString(1, "A-1");
    }

    @Test
    void translatesConnectionFailureInsteadOfReturningEmpty()
            throws Exception {
        DataSource source = mock(DataSource.class);
        var sql = new SQLTransientConnectionException(
                "database unavailable", "08001");
        when(source.getConnection()).thenThrow(sql);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        var failure = assertThrows(
                AccountStoreUnavailable.class,
                () -> reader.findById("A-1"));
        assertSame(sql, failure.getCause());
    }

    @Test
    void rejectsInvalidStoredRowAsIntegrityFailure() throws Exception {
        DataSource source = mock(DataSource.class);
        Connection connection = mock(Connection.class);
        PreparedStatement statement = mock(PreparedStatement.class);
        ResultSet rows = mock(ResultSet.class);
        when(source.getConnection()).thenReturn(connection);
        when(connection.prepareStatement(anyString())).thenReturn(statement);
        when(statement.executeQuery()).thenReturn(rows);
        when(rows.next()).thenReturn(true);
        when(rows.getString("id")).thenReturn("A-1");
        when(rows.getString("owner_name")).thenReturn(null);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        var failure = assertThrows(AccountDataIntegrityFailure.class,
                () -> reader.findById("A-1"));
        assertInstanceOf(IllegalArgumentException.class, failure.getCause());
    }
}
```

Mockito mocks do nothing on `close()` by default, making them compatible with try-with-resources in this test. The three tests verify respectively: a successful query with no row; a connection acquisition error becoming a port-contract exception; and a row unable to construct a domain object becoming an integrity failure. JUnit 5 and Mockito are required on the test classpath.

### 7.3. Testing That the Use Case Does Not Swallow Port Errors

```java
// example/application/GetAccountInteractorTest.java — JUnit 5
package example.application;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetAccountInteractorTest {
    @Test
    void translatesSuccessfulAbsenceIntoUseCaseNotFound() {
        AccountReader reader = id -> Optional.empty();
        var useCase = new GetAccountInteractor(reader);

        assertThrows(AccountNotFound.class,
                () -> useCase.execute("A-404"));
    }

    @Test
    void preservesPortUnavailableMeaning() {
        var unavailable = new AccountStoreUnavailable(
                "temporarily unavailable",
                new RuntimeException("test cause"));
        AccountReader reader = id -> {
            throw unavailable;
        };
        var useCase = new GetAccountInteractor(reader);

        assertSame(unavailable,
                assertThrows(AccountStoreUnavailable.class,
                        () -> useCase.execute("A-1")));
    }
}
```

The key test here is that the use case does not turn an infrastructure failure into "not found." Unit tests do not need to start JDBC, Spring, or a database.

## 8. Retries, Transactions, and Unknown-Outcome Errors

Classifying an error as "transient" does not mean every operation can be automatically retried.

- **Read queries:** can usually be retried within bounds when the classifier identifies a transient error and timeouts are appropriate.
- **Write commands:** if the client loses connection after sending the command, the database may have committed even though the caller never received a response. Blind retries can create duplicate transactions.
- **Transactions:** errors can occur at commit/rollback time, outside the repository method body. When transactions are managed by a framework proxy, a `catch` inside the method may not even see commit failures.
- **Optimistic locking/conflicts:** should not be mapped to "storage unavailable"; this may be a contention outcome requiring the use case to ask the user to reload or retry per policy.

When retrying is needed, place the policy where **whether the operation is safe to repeat is known**: an adapter/client policy can retry an idempotent query; an application command can require an idempotency key; a transaction boundary can retry the whole transaction when guaranteed not to produce side effects outside the transaction. Do not retry every `RuntimeException`.

### 8.1. Preserving the Root Cause and Avoiding Information Leaks

When translating errors:

- Keep the original exception as the `cause`.
- Use short, meaningful internal messages; never concatenate SQL or credentials directly into messages returned to clients.
- Log at a single boundary with a correlation ID and safe context.
- Do not log the same error in the adapter, use case, and controller if that merely produces three identical records.
- Never catch `Throwable`, and never swallow errors and return default values.

Domain errors can be presented to users if they are designed business messages; technical errors should be hidden behind safe error codes or generic messages.

### 8.2. When Using Spring Exception Translation

Spring provides mechanisms to translate some persistence exceptions into Spring's exception hierarchy, such as `DataAccessException`. You may use that **inside an adapter**. If the application port does not commit to Spring types, the adapter still needs to convert `DataAccessException` into an application-owned error before crossing the boundary. Do not translate twice or drop the `cause`.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `Optional.empty()` on any `SQLException` | Broken database is interpreted as not found | Return empty only after a successful query with no rows |
| Throwing `SQLException` across the port | Application depends on JDBC | Use errors belonging to the application contract |
| Mapping all errors to `AccountStoreUnavailable` | Masks SQL/schema/data errors as transient failures | Classify by meaning; unknown types become generic read failure |
| Dropping the `cause` when wrapping | Loses diagnostic information | Pass the original exception to the constructor |
| Returning `ex.getMessage()` over HTTP | Can leak SQL, hostnames, or sensitive data | Return controlled public messages/codes |
| Retrying every exception | Duplicate writes or increased system load | Retry only appropriate errors, with bounds and idempotency semantics |
| Application parsing `SQLState` | Infrastructure leaks into the core | Classify in the adapter |
| Controller knowing JDBC exceptions | Inbound adapter depends on outbound adapter | Controller maps only application errors |

## 10. Port Error Contract Design Checklist

Before finishing an adapter, verify:

1. Does the port clearly distinguish "not found" from "unable to reach"?
2. Do return types and exceptions express the exact outcomes callers must distinguish?
3. Do the exceptions belong to the application contract rather than being driver/framework types?
4. Does the adapter translate technical errors at the right boundary and preserve `cause`?
5. Is invalid stored data distinguished from connection failures?
6. Does the use case preserve port error semantics or convert them into use-case errors when needed?
7. Does the inbound adapter map errors to HTTP/GraphQL/CLI without leaking internal details?
8. Are retries safe for the operation, transaction, and side effects?
9. Do tests prove a query with no rows differs from a connection failure, and that `cause` is preserved?
10. Are `SQLState`/vendor codes verified against the actual driver?

## 11. Self-Assessment Exercises

**Exercise A — Distinguishing not found from connection loss.** `AccountReader.findById()` returns `Optional<Account>`. Write the contract for `Optional.empty()` and storage unavailable errors. Why cannot empty be used for both?

*Hint:* Empty applies only when the query completes and returns no rows; connection loss means the operation could not determine an outcome.

**Exercise B — Translating exceptions.** The JDBC driver throws `SQLTransientConnectionException` with SQLState `08001`; determine which error the adapter should throw, what the `cause` should be, and how REST should respond.

*Hint:* The adapter throws `AccountStoreUnavailable` preserving the `cause`; REST can return 503 with a safe public message.

**Exercise C — Stored data failure.** A row has `owner_name = NULL`, whereas the domain requires a valid name. Is this a "not found" error?

*Hint:* No. This is data that cannot be mapped into a valid domain object; the adapter can throw `AccountDataIntegrityFailure` and preserve the validation `cause`.

**Exercise D — Retrying after write timeout.** A client receives no response after a payment creation command. Explain why retrying might create a duplicate payment and list conditions for a safe retry.

*Hint:* The commit outcome may be unknown; an idempotency key, unique constraint, or status-verification mechanism is needed before retrying.

## 12. Key Takeaways

**The port commits to meaning; the adapter translates infrastructure details into that meaning.** `Optional.empty()` should indicate only a successful query with no data. Connection errors, read failures, and invalid stored data need distinct representations based on what the caller must do.

Place the exception contract in the application layer, translate `SQLException` inside the persistence adapter, preserve `cause` for investigation, and let the inbound adapter decide how to return protocol-specific errors. Never let `SQLState`, ORM exceptions, or HTTP status codes leak across layers. Retries should be applied only when the error is known to be recoverable and the operation is safe to repeat.
