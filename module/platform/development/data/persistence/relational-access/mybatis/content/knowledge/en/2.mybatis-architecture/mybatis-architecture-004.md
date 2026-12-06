# SqlSession and the Boundary of a Single Unit of Data Work

## 1. Why Define the Boundary of a Single Unit of Work?

A business request often requires multiple SQL statements: reading current state, checking conditions, updating one record, and then inserting a related record. If each operation takes place in its own session and transaction, the application may persist half the work and fail on the other half.

In the **Architecture** chapter of the **MYBATIS** module, `SqlSession` is the bridge between Java code and MyBatis data access activity. Through the session, the application retrieves Mappers, executes SQL, manages transactions in standalone MyBatis usage, and finishes using resources.

MyBatis allows writing SQL explicitly while mapping parameters and results to Java objects consistently. `SqlSession` adds an execution boundary for those SQL statements: which session they are called in, what state they share, which transaction they belong to, and when they end.

A **unit of work** is a group of operations that the application wants to handle as one meaningful piece of work. For example:

- Looking up an account to display details.
- Transferring funds between two accounts.
- Creating an order along with its line items.
- Processing a chunk of imported data within one batch transaction.

The unit of work is determined by business logic and consistency requirements. You cannot simply count Mapper methods or SQL statements to deduce transaction boundaries.

## 2. Where Does SqlSession Sit in the Architecture?

```mermaid
flowchart TD
    A[Service defines unit of work] --> B[SqlSessionFactory]
    B --> C[Open SqlSession]
    C --> D[Get Mapper bound to session]
    D --> E[Executor]
    E --> F[JDBC Connection and transaction]
    F --> G[Database]
    C -. uses shared configuration .-> H[Configuration]
    A --> I[Success: commit when needed]
    A --> J[Error: rollback]
    I --> K[Close session]
    J --> K
```

In standalone MyBatis usage, `SqlSessionFactory` is pre-built and reused. Each unit of work opens an appropriate `SqlSession`, obtains Mappers from that session, performs operations, and closes the session.

| Component | Role | Typical Usage Scope |
| --- | --- | --- |
| `Configuration` | MyBatis settings and metadata | Shared alongside the factory |
| `SqlSessionFactory` | Creates sessions according to configuration | Shared, usually long-lived |
| `SqlSession` | Execution API and state for one unit of work | Short-lived, not shared concurrently across threads |
| Mapper proxy obtained from session | Turns Java methods into MyBatis calls | Bound to the session that created the proxy |
| `Executor` | Coordinates queries, updates, local cache, and batching | Bound to the session in typical usage |
| JDBC `Connection` | Communication channel with the database | Managed per session/transaction and integration style |

`SqlSession` may acquire a connection only when it actually needs to access the database, depending on the implementation and integration. Therefore, every `openSession()` call should not be assumed to immediately perform a network round-trip.

## 3. What Capabilities Does a Session Provide?

Important API groups on `SqlSession` include:

| Group | Examples | Meaning |
| --- | --- | --- |
| Querying | `selectOne`, `selectList`, `selectCursor` | Retrieves results by registered statement |
| Data modification | `insert`, `update`, `delete` | Sends write operations through MyBatis |
| Mapper | `getMapper(AccountMapper.class)` | Obtains a proxy using the current session |
| Transaction | `commit`, `rollback` | Completes or aborts the transaction when session is managed by the application |
| Batch | `flushStatements` | Pushes pending batch statements down to JDBC |
| Local cache | `clearCache` | Clears the session's local cache data |
| Lifecycle | `close` | Ends the session and releases resources per integration mechanism |

In business code, using Mapper interfaces usually makes method names and data types clearer than scattering statement ID strings. Both approaches still go through the session and are subject to the same session lifecycle rules.

Do not obtain a `Connection` from the session and manually manage commit, rollback, or close in another layer while MyBatis is managing the transaction. Being able to access the connection does not mean resource ownership should be split across multiple places.

## 4. Typical Lifecycle of a SqlSession

A lifecycle in standalone MyBatis includes:

1. Open a session from the built factory.
2. Get a Mapper or call the session API directly.
3. Perform the operations of the unit of work.
4. Commit when write work succeeds; rollback when cancellation is needed.
5. Close the session on every path, including when exceptions occur.

### 4.1. Read-Only Example

The following snippet assumes `factory` is initialized and `AccountMapper` is registered:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account account = mapper.findById(42L);
    return account;
}
```

This example runs a regular query, returning a fully loaded object. `try-with-resources` ensures `close()` is called upon exiting the block.

Calling `commit()` after every regular read-only query is not strictly necessary. However, locking queries such as `SELECT ... FOR UPDATE`, queries with data-modifying side effects, or incrementally read results must have their lifecycles designed separately rather than mechanically applying this simple lookup pattern.

### 4.2. Write Example

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        int changed = mapper.rename(42L, "New name");
        if (changed != 1) {
            throw new IllegalStateException("Failed to update exactly one account");
        }
        session.commit();
    } catch (RuntimeException failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

`openSession(false)` requests a session without auto-commit in this standalone session-opening style. The example catches errors during execution or commit, attempts a rollback, and propagates the error outward. If rollback also fails, the original exception is preserved as the primary cause.

`close()` ensures ending session usage; `commit()` expresses the decision to accept changes. The two operations have different roles and do not substitute for one another.

## 5. SqlSession and Transactions: Related but Not Identical

In standalone MyBatis usage with JDBC transactions, a session usually provides a convenient boundary for executing a transaction. However, the two concepts are not identical in all situations:

- One session can execute multiple SQL statements within the same transaction.
- An auto-commit session does not group multiple write operations into an atomic transaction.
- After commit or rollback, a session can still continue to be used, though that organization can make business boundaries harder to see.
- When Spring manages transactions, transaction boundaries are determined by Spring's transaction mechanism and configured scope.

A manageable convention for standalone MyBatis is **one short-lived session and one explicitly ended transaction per unit of work**.

### 5.1. Default Behavior of openSession

In typical usage of the default `SqlSessionFactory`:

```java
SqlSession session = factory.openSession();
```

The session is opened with auto-commit disabled. This does not mean changes will be committed when the session closes.

Conversely:

```java
SqlSession session = factory.openSession(true);
```

Requests auto-commit for the session. With a JDBC connection operating in this mode, statements are finalized according to JDBC and database auto-commit rules. If the first statement already committed, a `rollback()` after the second statement fails cannot undo the previously committed change.

A funds transfer example involving debit and credit requires a shared transaction. Enabling auto-commit to "avoid forgetting to call commit" breaks the atomicity requirement of that business operation.

### 5.2. Commit Does Not Confirm Business Logic Is Correct

A successful commit indicates the transaction was accepted according to the data system's mechanism. It does not prove that:

- `WHERE` selected the intended records.
- The number of affected rows matched expectations.
- The application checked all business preconditions.
- A transaction on another database also succeeded.
- Outbound emails or notifications stayed synchronized with the data.

The application still needs to check updated row counts, race conditions, and data invariants.

### 5.3. Errors During Commit Can Leave an Undetermined Outcome

If an error occurs due to connection loss right at commit time, the application side may not know whether the database committed or not. Calling rollback is a reasonable cleanup step if the connection still allows it, but it is not definitive proof that the preceding transaction was not recorded.

For operations needing retries such as transfers or order creation, the design must include business identifiers and appropriate idempotency protection against duplicate execution. Do not blindly re-run the entire task just because a connection error occurred without determining retry safety.

## 6. Complete Example: Funds Transfer in One Unit of Work

### 6.1. Business Requirements and Assumptions

A positive amount must be transferred from a source account to a destination account:

- The two accounts must be distinct and both must exist.
- The source account must have sufficient balance.
- Debit and credit must either both succeed or both be canceled.
- Concurrent transactions must be handled to avoid using stale balances simultaneously.

The example uses PostgreSQL and assumes `SqlSessionFactory` is configured with a `DataSource`, JDBC transaction factory, and the Mapper below. The lesson focuses on session boundaries; this is not yet the complete design of a payment system.

Minimal schema:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL,
    CONSTRAINT account_balance_non_negative CHECK (balance >= 0)
);

INSERT INTO account (id, balance)
VALUES (1, 1000.00), (2, 200.00);
```

### 6.2. Mapper Interface

```java
package com.example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface AccountTransferMapper {
    BigDecimal lockBalance(@Param("id") long id);

    int debit(
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );

    int credit(
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );
}
```

XML Mapper, registered by the application when building the factory:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.AccountTransferMapper">
  <select id="lockBalance" resultType="java.math.BigDecimal">
    SELECT balance
    FROM account
    WHERE id = #{id}
    FOR UPDATE
  </select>

  <update id="debit">
    UPDATE account
    SET balance = balance - #{amount}
    WHERE id = #{id}
      AND balance &gt;= #{amount}
  </update>

  <update id="credit">
    UPDATE account
    SET balance = balance + #{amount}
    WHERE id = #{id}
  </update>
</mapper>
```

`FOR UPDATE` holds row locks for the duration of the PostgreSQL transaction. When using another DBMS, choose the corresponding locking mechanism and verify syntax. The `balance` column is `NOT NULL`, so a `null` result from `lockBalance` can be used in the example to detect that no matching row exists.

### 6.3. Service Owning the Session and Commit Decision

```java
package com.example.service;

import java.math.BigDecimal;
import java.util.Objects;
import com.example.persistence.AccountTransferMapper;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class TransferService {
    private final SqlSessionFactory factory;

    public TransferService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void transfer(long fromId, long toId, BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");
        if (fromId == toId) {
            throw new IllegalArgumentException("The two accounts must be distinct");
        }
        if (amount.signum() <= 0
                || amount.stripTrailingZeros().scale() > 2) {
            throw new IllegalArgumentException("Amount must be positive with at most two decimal places");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                AccountTransferMapper mapper =
                    session.getMapper(AccountTransferMapper.class);

                long firstId = Math.min(fromId, toId);
                long secondId = Math.max(fromId, toId);
                BigDecimal firstBalance = mapper.lockBalance(firstId);
                BigDecimal secondBalance = mapper.lockBalance(secondId);

                if (firstBalance == null || secondBalance == null) {
                    throw new IllegalStateException("Both accounts could not be found");
                }

                BigDecimal sourceBalance =
                    fromId == firstId ? firstBalance : secondBalance;
                if (sourceBalance.compareTo(amount) < 0) {
                    throw new IllegalStateException("Insufficient balance");
                }

                if (mapper.debit(fromId, amount) != 1) {
                    throw new IllegalStateException("Debit did not succeed");
                }
                if (mapper.credit(toId, amount) != 1) {
                    throw new IllegalStateException("Credit did not succeed");
                }

                session.commit();
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

The service intentionally uses `ExecutorType.SIMPLE` so that the row counts returned after each update statement carry direct meaning in this check. Do not switch to `BATCH` and keep interpreting the return value of each individual Mapper call the same way.

The two rows are locked in ascending ID order. If all threads follow the same order, this reduces the risk of deadlocks from locking two accounts in opposite directions. It does not eliminate every deadlock across the entire system, since other transactions and resources may also exist.

So that this locking flow is not replaced by a prior second-level cache result, this transactional Mapper does not declare `<cache>` or `<cache-ref>` in the example. If caching is applied in a real application, queries used for locking and update decisions must be examined separately.

### 6.4. What Happens on Both Paths?

When transferring `100.00` from account `1` to `2` succeeds, the balances become `900.00` and `300.00` after commit.

If the credit statement fails after the debit statement has already run, the exception reaches the rollback branch. With JDBC transactions and transaction-supporting tables as assumed, the uncommitted debit change is also reverted.

What creates atomicity is not two Java methods sitting next to each other. Both Mapper calls must use a shared session and transaction, and then commit only when the entire unit of work succeeds.

## 7. At Which Layer Should Session Boundaries Be Placed?

With standalone MyBatis, the business coordination layer is usually appropriate for owning the session because this layer knows which operations make up a task.

One way to organize this is:

```text
Service opens session
  ├─ Account Mapper uses that session
  ├─ History Mapper uses that session
  └─ Service decides commit or rollback
Service closes session
```

Every Mapper does not need its own separate session. Multiple Mappers can be obtained from the same `SqlSession` so they participate together in one transaction.

### Organization That Breaks Atomicity

```java
void debitInOwnSession(long id, BigDecimal amount) {
    try (SqlSession session = factory.openSession(true)) {
        session.getMapper(AccountTransferMapper.class).debit(id, amount);
    }
}

void creditInOwnSession(long id, BigDecimal amount) {
    try (SqlSession session = factory.openSession(true)) {
        session.getMapper(AccountTransferMapper.class).credit(id, amount);
    }
}
```

If a service calls these two functions consecutively, funds may be debited and committed before the credit step fails. Two functions executing within the same HTTP request does not make them automatically share a transaction.

Another pattern to avoid is a helper calling `commit()` itself on a session passed down by the service. That helper could accept other changes in the same session before the service finishes the business task. The right to decide commit should belong to the owner of the unit of work.

## 8. SqlSession Is Not Safe to Share Across Threads

A typical `SqlSession` holds state related to the executor, transaction, local cache, and JDBC resources. Do not place such a session in a `static` variable, singleton service, or HTTP session for concurrent reuse.

```java
// Wrong pattern: multiple requests can use the same mutable session concurrently.
final class UnsafeAccountRepository {
    private final SqlSession sharedSession;

    UnsafeAccountRepository(SqlSessionFactory factory) {
        this.sharedSession = factory.openSession();
    }
}
```

Possible consequences:

- One request commits or rolls back another request's work.
- One thread closes the session while another thread is still reading results.
- Batch state or local cache is used out of scope.
- JDBC resources are held too long or accessed concurrently outside their design.

Share `SqlSessionFactory`; open short-lived sessions for appropriate tasks. This rule also applies to Mapper proxies obtained directly from `session.getMapper`: the proxy is bound to the session, so do not retain it for use after the session closes or share it arbitrarily across threads.

An asynchronous task running on another thread needs to establish its own session and transaction scope. Passing the same Mapper or `SqlSession` object to a `CompletableFuture` does not safely carry the transaction along with it.

## 9. How Does Local Cache Affect "One Unit of Work"?

With `SESSION` local cache scope, MyBatis can reuse query results within the same session when cache-key conditions match. Local cache is not identified simply by the Java method name; it involves the statement, SQL, parameters, and necessary execution details.

Conceptual example:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account first = mapper.findById(42L);
    Account second = mapper.findById(42L);
}
```

Under appropriate conditions, the second call can be served from the local cache instead of sending another query down to the database. Therefore:

- Keeping a session open too long can cause the application to reuse staler results than desired.
- Result objects may be reused within the cache scope; mutating them can affect subsequent reads in the same session.
- Calling a Mapper again does not always mean fresh data was re-read from the database.

Normal update operations, commit, rollback, and close have mechanisms that clear local cache according to the MyBatis lifecycle. You can explicitly call `session.clearCache()` when needing to clear local cache, or choose `localCacheScope=STATEMENT` if suitable for the design.

However, clearing cache does not change the transaction isolation level. After clearing local cache and sending real SQL, the database may still return data according to the current transaction's snapshot. To understand data freshness, both caching and database isolation must be examined together.

## 10. Session Boundaries with Cursors and Lazy Loading

### 10.1. Cursors Need Live Resources

A Cursor allows the application to iterate over results incrementally rather than materializing the entire list at once. That tightly binds the end of data processing to the lifecycle of the session and JDBC resources.

Suppose the Mapper declares:

```java
Cursor<Account> scanAll();
```

Usage pattern in standalone MyBatis:

```java
try (SqlSession session = factory.openSession();
     Cursor<Account> cursor = session
         .getMapper(AccountMapper.class)
         .scanAll()) {
    for (Account account : cursor) {
        consume(account);
    }
}
```

`Cursor` belongs to `org.apache.ibatis.cursor.Cursor`. `scanAll` must have matching SQL and mapping; `consume` is application processing. The `try-with-resources` block closes the cursor first and then closes the session.

Do not return a cursor from a helper that already closed the session and expect the caller to keep reading normally. If data must pass across layers, the design must specify which layer owns the cursor, the session, and when resources close.

A Cursor also does not guarantee the driver keeps only a small amount of memory in every configuration. Fetch size, driver mode, and result-processing behavior still must be checked when working with large datasets.

### 10.2. Lazy Loading Causes Data Reads to Happen Late

If a result object has lazy-loaded properties, a later getter call can trigger additional queries. Behavior after the original session closes depends on configuration and the lazy-loading mechanism; it should not be viewed as continuing the original transaction.

For clear boundaries, needed data can be eagerly fetched and mapped to a DTO before ending the unit of work. This prevents the presentation layer or JSON serialization from unexpectedly generating SQL outside the scope intended by the service.

## 11. Batch: flush, commit, and close Are Three Different Things

With the `BATCH` executor, multiple write operations can be held for batch execution:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    try {
        ImportMapper mapper = session.getMapper(ImportMapper.class);
        for (ImportRow row : rows) {
            mapper.insert(row);
        }

        session.flushStatements();
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`ImportMapper`, `ImportRow`, and `rows` represent components of a data import task. The snippet illustrates lifecycle, not the complete definition of an import problem.

- **Flush** sends pending statements down to JDBC and can surface batch execution errors. It does not mean accepting the transaction.
- **Commit** accepts transaction changes and also handles necessary batch work within MyBatis's execution flow.
- **Close** ends session usage; do not use it in place of an explicit commit decision.

The immediate return value from each `insert` or `update` call under batch must not be interpreted as the final updated row count. To check batch results, inspect the information after the batch executes and understand the limits provided by the JDBC driver.

A query interleaved between batch updates can cause MyBatis to flush pending statements. Therefore, do not infer when SQL reaches the database solely from where `commit()` is called.

With large datasets, choose the size of each unit of work based on memory, lock hold duration, and recoverability. If committing after each chunk, the entire import file is no longer a single atomic transaction; business logic must accept and track per-chunk state.

## 12. When Spring Manages Sessions and Transactions

In MyBatis–Spring integration, the application typically injects framework-created Mappers and uses `SqlSessionTemplate` underneath. Services do not manually open a session for each Mapper method in standalone code like the earlier examples.

`SqlSessionTemplate` is a class providing session access under the Spring integration mechanism, designed to be safely shared. It differs from a concrete `DefaultSqlSession` holding state that the application opens manually.

Conceptual example:

```java
@Service
public class OrderService {
    private final OrderMapper orderMapper;
    private final OrderLineMapper orderLineMapper;

    public OrderService(
            OrderMapper orderMapper,
            OrderLineMapper orderLineMapper) {
        this.orderMapper = orderMapper;
        this.orderLineMapper = orderLineMapper;
    }

    @Transactional
    public void create(Order order, List<OrderLine> lines) {
        orderMapper.insert(order);
        for (OrderLine line : lines) {
            orderLineMapper.insert(line);
        }
    }
}
```

For both Mappers to participate in the transaction, the corresponding factory, data source, and transaction manager must be properly configured. The annotation does not arbitrarily combine connections from any data source into a single shared transaction.

In this integration approach:

- Place transaction boundaries on appropriate service methods and let calls pass through Spring's transaction proxy mechanism.
- Do not manually call `commit`, `rollback`, or `close` on `SqlSessionTemplate`.
- Do not mix a manually opened session via `factory.openSession()` into the middle of a Spring-managed Mapper flow and assume everything will roll back together.
- Verify rollback rules for actual exception types. Spring's common default distinguishes unchecked and checked exceptions; if rollback on checked exceptions is needed, configure it accordingly.

Being in the same Java method is not enough to prove a Spring transaction is active. Pay attention to how methods are invoked, proxy configuration, transaction manager, and internal self-invocation within the same object.

## 13. Common Design Mistakes

| Situation | Consequence | Appropriate Organization |
| --- | --- | --- |
| Storing a standalone `SqlSession` in a singleton | Multiple requests mix state and transactions | Share factory, create session per unit of work |
| Each Mapper opens its own session | Related changes are hard to roll back together | Service coordinates shared session or uses Spring transactions |
| Calling only `close()` after writes | Does not express a decision to accept changes | Explicitly commit on success in standalone MyBatis |
| Using auto-commit for multi-step operations | First step already saved even when later step fails | Use a shared transaction and commit at the end |
| Helper commits the caller's session itself | Early acceptance of changes outside helper's scope | Only the unit-of-work owner decides commit |
| Retaining a Mapper from a closed session | Calling into a session that is no longer valid | Obtain Mapper within the active session lifecycle |
| Returning a cursor after closing the session | Cannot continue reading data as intended | Keep reading scope within resource scope |
| Waiting on network calls while holding a transaction | Holds connections, locks, and resources for too long | Design boundaries to reduce transaction hold time |
| Catching errors, logging, then still committing | Records an incomplete business state | Abort work and propagate error appropriately |
| Opening one session for an entire huge import file | Memory and locks persist for a long time | Choose processing chunks with clear boundaries and recoverability |

Sending emails or calling an external service is not automatically rolled back by JDBC. When data and notifications must stay synchronized, design mechanisms such as an outbox or proper orchestration instead of merely placing network calls inside the same `try` block.

## 14. Verifying Session and Transaction Boundaries

Checking configuration and Mapper call counts is not enough to prove transactions work. For the funds transfer example, test against a real database or an integration environment with proper transactional behavior.

Valuable test scenarios include:

1. **Success:** source balance decreases, destination balance increases, and the sum of both balances stays unchanged after commit.
2. **Insufficient source funds:** operation fails and both balances remain unchanged.
3. **Destination missing:** no changes are committed.
4. **Error after debit step:** introduce a controlled error before or during the credit step, then verify the source balance did not lose money after rollback.
5. **Two concurrent transactions:** use two separate sessions and two connections to observe locking and consistency, instead of reusing the same session.
6. **Resource release:** repeat success and failure paths, verifying the pool does not gradually lose available connections.

After the unit of work finishes, use a new session to read verification data. Re-reading immediately in the same session can be affected by local cache and does not reflect another transaction's view.

If integration tests run inside a transaction pre-created by a test framework, understand that the transaction can obscure the actual commit point. Choose test scopes so the boundary the application needs to prove can be observed.

## 15. Self-Check Exercises

### Exercise 1: Finding the Commit Owner

A service opens a session and passes Mappers to two helpers. The first helper updates the account and commits; the second helper writes history and then fails. Does the current design guarantee the account update and history write are both reverted?

**Hint:** No. The commit in the first helper already ended the transaction for prior changes. Move the commit decision back to the service after both helpers succeed.

### Exercise 2: Distinguishing Shared State

In an application with a shared factory, determine which components can be shared across multiple requests: `SqlSessionFactory`, a manually opened `SqlSession`, a Mapper obtained from a manually opened session, a Mapper injected by MyBatis–Spring.

**Hint:** The factory is shared; the manually opened session and the Mapper bound to it are not shared concurrently. A Mapper managed by the Spring integration has its own lifecycle and session-retrieval mechanism, so do not mechanically apply conclusions about standalone-session Mappers to it.

### Exercise 3: Explaining Re-Read Results

Within the same session, calling `findById` twice with the same parameter shows the database received only one query. Can we conclude the DBMS skipped the second query?

**Hint:** We cannot conclude that yet. MyBatis may have returned the result from local cache. Observe at the MyBatis layer, inspect cache scope, and check whether real SQL was sent.

### Exercise 4: Splitting Import Data

An import job of one million records commits after every one thousand records. If the sixth chunk fails, are the first five chunks automatically rolled back?

**Hint:** No. Committed chunks are completed transactions. The design needs chunk identifiers, state tracking, and rerun rules to handle the remaining work safely.

## 16. Key Takeaways

`SqlSession` establishes the SQL execution scope and associated state for a single piece of work with MyBatis. Sessions are typically short-lived, must not be shared concurrently across threads, and must be closed when work finishes.

With standalone MyBatis, the business coordinator usually opens the session, uses the required Mappers, commits when all work succeeds, and rolls back on failure. With MyBatis–Spring, keep business boundaries clear while letting Spring's transaction and session management mechanisms hold resource ownership.

Caching, cursors, lazy loading, and batching all relate to session lifecycle. Understanding these relationships helps avoid stale data, prolonged resource holding, and operations that look like one task yet have actually been split into multiple transactions.