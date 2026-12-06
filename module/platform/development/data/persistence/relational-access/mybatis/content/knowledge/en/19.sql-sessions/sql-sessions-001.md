# Opening a Session with Auto-Commit and Isolation Level Options

`SqlSession` is the working point for mappers, SQL statements, and transactions in MyBatis. When opening a session with `SqlSessionFactory`, two important options are auto-commit and transaction isolation level. Auto-commit determines how transactions end after statements; the isolation level determines which concurrent changes a transaction is allowed to observe according to the database's capabilities.

The manual session management examples in this lesson assume the application uses MyBatis directly with `JdbcTransactionFactory`. When using MyBatis–Spring with Spring-managed transactions, follow Spring's transaction boundaries instead of controlling the session manually as in the manual examples.

## 1. Session, connection, and transaction are not the same concept

| Component | Role |
| --- | --- |
| `SqlSessionFactory` | Creates sessions according to the MyBatis configuration |
| `SqlSession` | Provides mappers, executes statements, holds local cache, and coordinates transactions |
| JDBC `Connection` | The connection that JDBC uses to execute SQL |
| Database transaction | The commit/rollback unit and consistency environment for operations |

A factory is typically reused across the application lifecycle. A manual `SqlSession` typically has the scope of a single unit of work and is closed upon completion. Do not share a raw `SqlSession` across threads.

Opening a session does not necessarily mean a connection is acquired immediately. With standard JDBC behavior, MyBatis can defer acquiring the connection and applying certain settings until a connection is actually needed. Therefore, an isolation setting error may appear when the session is first used, not necessarily right on the `openSession(...)` line.

## 2. Commonly used overloads

```java
factory.openSession();
factory.openSession(false);
factory.openSession(true);
factory.openSession(TransactionIsolationLevel.READ_COMMITTED);
```

| Call | Auto-commit | Requested isolation |
| --- | --- | --- |
| `openSession()` | `false` | Does not override the default level via a session-open parameter |
| `openSession(false)` | `false` | Uses the connection's current/default level per configuration |
| `openSession(true)` | `true` | Uses the connection's current/default level per configuration |
| `openSession(level)` | `false` | Requests level `level` |
| `openSession(executorType, level)` | `false` | Requests level `level` and selects the executor |

`TransactionIsolationLevel` belongs to the package:

```java
import org.apache.ibatis.session.TransactionIsolationLevel;
```

A common point of confusion: `openSession(level)` does not mean auto-commit is enabled; this overload uses auto-commit false.

`SqlSessionFactory` does not have a standard overload of the form `openSession(boolean autoCommit, TransactionIsolationLevel level)`. Do not write a guessed combined-parameter call. If you need a combination different from the available overloads, configure the connection/transaction appropriately or use a prepared `Connection` under a clear resource management contract.

## 3. Auto-commit false: explicitly ending a unit of work

Common way to open a session for an operation involving multiple write actions:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        mapper.updatePrice(42L, new java.math.BigDecimal("150000"));
        mapper.updateDisplayName(42L, "Mechanical keyboard");

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

This is the transaction management pattern; `ProductMapper` and the corresponding update statements are what the application needs to define.

If both operations belong to the same transaction on a database that supports transactions, commit confirms them together. When the second operation fails before commit, rollback can cancel the first uncommitted operation.

Do not treat exiting the `try` block or calling `close()` as a commit request. With a manual session that writes data, end the transaction explicitly. `try-with-resources` ensures the session is closed, but it does not replace the business decision of whether to commit or rollback.

MyBatis tracks the commit/rollback-needed state of the statements it manages. If you run JDBC directly through the connection or use SQL patterns with side effects outside the normal flow, you need to understand the `commit(force)`/`rollback(force)` overloads and the transaction mechanism; do not assume all changes outside a mapper are automatically detected.

## 4. Auto-commit true: each statement has its own boundary

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(true)) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    mapper.debit(fromId, amount);
    mapper.credit(toId, amount);
}
```

With JDBC auto-commit, each statement is completed along the connection's automatic boundary. If the debit statement has already committed and the credit statement fails, calling rollback afterward cannot undo the previously committed statement.

Do not use auto-commit true for the transfer example if the requirement is that both changes succeed or fail together. Calling `session.commit()` at the end also does not combine already auto-committed statements into a single atomic transaction.

One mapper method does not necessarily correspond to exactly one JDBC statement in all cases, such as when there are nested queries. Therefore, understand auto-commit in terms of connection and statement behavior, not the number of Java methods called.

Auto-commit true is not synonymous with read-only. It can still execute write commands permitted by database privileges and the SQL statement. Conversely, auto-commit false does not mean a session must always write data.

## 5. Complete example: transferring a balance in one transaction

Mapper using two atomic updates:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {

    @Update("UPDATE account "
            + "SET balance = balance - #{amount} "
            + "WHERE id = #{id} AND balance >= #{amount}")
    int debit(@Param("id") long id, @Param("amount") BigDecimal amount);

    @Update("UPDATE account "
            + "SET balance = balance + #{amount} "
            + "WHERE id = #{id}")
    int credit(@Param("id") long id, @Param("amount") BigDecimal amount);
}
```

Service using MyBatis directly:

```java
package example.service;

import example.persistence.AccountMapper;
import java.math.BigDecimal;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public final class TransferService {
    private final SqlSessionFactory factory;

    public TransferService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void transfer(long fromId, long toId, BigDecimal amount) {
        Objects.requireNonNull(amount, "amount is required");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (fromId == toId) {
            throw new IllegalArgumentException("accounts must be different");
        }

        try (SqlSession session = factory.openSession(
                TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                AccountMapper mapper = session.getMapper(AccountMapper.class);

                if (mapper.debit(fromId, amount) != 1) {
                    throw new IllegalStateException(
                            "Source account is missing or has insufficient funds");
                }
                if (mapper.credit(toId, amount) != 1) {
                    throw new IllegalStateException("Destination account is missing");
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

The example assumes the mapper is registered, the `account` table supports transactions, the balance and parameters have appropriate numeric types, and the standard execution executor is used. The overload taking `READ_COMMITTED` opens the session with auto-commit false.

The `balance >= #{amount}` condition is placed inside the debit command itself. It avoids a design that reads the balance into Java and writes back an absolute value without a corresponding concurrency control mechanism.

Atomicity of the two updates comes from the transaction; preventing overdrafts comes from the structure and condition of the update command. Isolation is one part of concurrency design and does not replace either of those two.

Under concurrent load, deadlocks or errors forcing transaction cancellation can still occur. If the business logic requires retries, retry the entire unit of work according to an appropriate policy—do not merely rerun the second statement after the first statement already belonged to a failed transaction.

## 6. Isolation controls what can be observed

Phenomena commonly used to explain isolation:

| Phenomenon | Example |
| --- | --- |
| Dirty read | Reading uncommitted changes of another transaction |
| Non-repeatable read | Re-reading the same row and seeing a value changed by another committed transaction |
| Phantom read | Re-running the same set condition and seeing matching rows changed by another transaction |

Common JDBC levels:

| Level | Interpretation under the standard model |
| --- | --- |
| `READ_UNCOMMITTED` | May allow dirty reads; the DBMS may provide stronger behavior |
| `READ_COMMITTED` | Does not read uncommitted data; separate reads may see different commits |
| `REPEATABLE_READ` | Prevents dirty reads and non-repeatable reads per standard guarantees; phantom handling depends on the specific model |
| `SERIALIZABLE` | Requires results equivalent to a serial execution order of successful transactions |

This table is an explanatory model, not a detailed specification of every DBMS. Databases use MVCC or locking differently, may provide guarantees stronger than the minimum, and have their own types of conflicts.

MyBatis forwards the isolation request down to the appropriate transaction/JDBC mechanism; it does not implement an isolation algorithm itself in place of the database.

## 7. Opening a session with a specific isolation level

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.TransactionIsolationLevel.REPEATABLE_READ)) {
    ReportMapper mapper = session.getMapper(ReportMapper.class);
    // Execute queries belonging to the same unit of work.
}
```

This option requests the isolation level for the session's connection and uses auto-commit false. The database/driver must support or handle the request as defined by that system's documentation.

Not every level is enforced the same way by every DBMS. A level may be unsupported, mapped to another level, or have specific limitations. If isolation is a correctness requirement for the business logic, verify it on the actual target DBMS and perform real concurrency testing.

A higher level is not simply a "safer" choice with no cost. It can increase lock contention, conflicts, or retry requirements. Choose based on the phenomena to avoid and the business concurrency tolerance.

## 8. Where does the default level come from?

When using `openSession()` or `openSession(false)`, no new isolation parameter is requested through that overload. Actual behavior depends on the connection from the `DataSource`, pool configuration, and database defaults.

Do not infer that every MyBatis application defaults to `READ_COMMITTED`. MyBatis does not replace pool and database settings with a uniform value across all environments.

When diagnosing the actual connection, you can inspect:

```java
java.sql.Connection connection = session.getConnection();
boolean autoCommit = connection.getAutoCommit();
int jdbcIsolation = connection.getTransactionIsolation();
```

This retrieves information from the connection; `getConnection()` can also cause MyBatis to actually acquire the connection if it had not done so yet. Do not call `connection.close()` manually while the session still owns the work, and do not change transaction settings mid-flight without a clear management design.

Isolation should be chosen before starting the operations of the unit of work. Changing it after a transaction is already active may be rejected or cause driver/database-dependent behavior.

## 9. When passing an existing Connection

`SqlSessionFactory` has the overload:

```java
SqlSession session = factory.openSession(connection);
```

This differs from asking the factory to obtain a new connection from the `DataSource`. The auto-commit and isolation state of the input connection must be prepared, verified, and coordinated with the `TransactionFactory` in use.

Do not assume MyBatis will automatically switch every passed-in connection to auto-commit false or reset isolation according to an undeclared intent. At the same time, determine who closes or returns the connection to the pool. With the standard JDBC transaction mechanism, closing the session may close the connection handed to it; with externally managed transactions, the contract may differ.

Only use this overload when there is a specific reason and you clearly understand resource ownership. For most direct MyBatis flows, choosing a factory overload with a consistent `DataSource` configuration is easier to manage.

## 10. Local cache can mask isolation behavior during testing

A session has a local cache. If you run the same query with the same parameters again, MyBatis can return the stored result instead of sending a new statement to the database.

Therefore, a test like:

```text
T1 reads balance
T2 updates and commits
T1 runs the same query again
```

is not enough to conclude that isolation is preserving the value. T1 might simply be reading from the local cache again.

When testing isolation, ensure the read actually hits the database—for example, manage the local cache using `clearCache()` or configure an appropriate scope for the test, while also ensuring second-level cache does not serve the query unexpectedly.

```java
session.clearCache();
```

This command clears the MyBatis local cache; it does not change isolation and does not refresh the snapshot the database has established for the transaction. The two layers of mechanisms must be observed separately.

Each test transaction should use its own session and connection, with explicit synchronization points between operations. Do not share a single session across two threads to simulate two transactions.

## 11. When Spring manages transactions

In a MyBatis–Spring application, you typically inject mappers and establish transactions at the service layer:

```java
@org.springframework.transaction.annotation.Transactional(
    isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED
)
public void transfer(long fromId, long toId, java.math.BigDecimal amount) {
    // Validate input and call the injected mapper.
}
```

In this flow, the transaction manager and integration components manage the connection and commit/rollback boundaries. Do not call `openSession(true)` inside the service to alter auto-commit, and do not manually call `commit()` on a Spring-managed session.

`SqlSessionTemplate` is an integration component with a usage contract different from a manual raw `SqlSession`; do not apply raw session sharing rules to deduce how mapper beans are managed in Spring.

If a method joins an existing transaction, the effective isolation also depends on the outer transaction and propagation. Placing an annotation on an inner method does not automatically change the isolation of an already active transaction.

`readOnly` is also an option distinct from auto-commit and isolation. Do not use these three concepts interchangeably when configuring transactions.

## 12. Common pitfalls

| Situation | Cause to check |
| --- | --- |
| Data is written but not visible after closing the session | Session was not auto-commit and was never committed |
| Operation fails but partial data is saved | Auto-commit true or operations ran in different transactions |
| `openSession(level)` assumed to auto-commit | That overload actually uses auto-commit false |
| Using a non-existent boolean + isolation overload | Guessing an API signature |
| Testing isolation always sees the same object | Local cache or second-level cache may be serving the query |
| Changing isolation has no expected effect | Driver/DBMS behavior, timing of change, or an outer transaction |
| Sharing a session causes unpredictable behavior | Raw `SqlSession` is not intended for concurrent use across threads |
| Spring service manually opens another session | May separate statements from the Spring-managed transaction |

Do not fix a transaction issue by turning on auto-commit to "see data immediately." If multiple operations require atomicity, the fix must preserve that commit/rollback boundary.

## 13. Testing session options

An appropriate test suite should include:

1. Auto-commit false session: write then rollback, verify data is not saved.
2. Auto-commit false session: write then commit, read with another session to verify.
3. Multi-operation flow: trigger a failure after the first operation, verify all uncommitted work is rolled back.
4. Auto-commit true in an illustrative scenario: verify a subsequent rollback does not undo an already committed statement.
5. Isolation: use two separate sessions, synchronized execution order, and ensure reads do not just hit MyBatis cache.
6. Spring integration if present: verify the mapper actually participates in the service's transaction.

Verify transaction state by observing data from another connection where appropriate, not just via objects remaining in the writing session's local cache.

## 14. Choosing a session per unit of work

For an operation consisting of multiple statements that must succeed together, open a non-auto-commit session, use the isolation level determined for the operation, and then commit or rollback at a clear boundary. In a Spring environment, place that boundary in the transaction mechanism already used by the application.

Keep three questions separate: how long the session lives, when the transaction ends, and which concurrent changes the transaction is allowed to observe. When all three are answered clearly, choosing `openSession(...)` becomes a verifiable part of data design rather than a habit-driven option.