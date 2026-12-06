# Deadlocks, Lock Timeouts, and Data Access Ordering

Deadlocks and lock timeouts occur when transactions contend for resources in the database. MyBatis executes SQL and propagates errors to the application; it does not automatically reorder locks or re-run the entire business operation when a conflict occurs.

To handle them properly, distinguish a waiting transaction from a deadlock cycle, determine the rollback scope, and organize all access paths in a consistent resource order. Timeouts and retries are supporting tools, not substitutes for transaction design.

## 1. Lock waiting is not a deadlock yet

Suppose A is updating a row while B also wants to update that row:

```text
A holds lock on row 10
B wants lock on row 10 --> waits for A to finish
A commits
B proceeds
```

This can be normal contention behavior. B simply needs A to release the resource; there is no dependency cycle.

A deadlock occurs when transactions wait for one another in a cycle:

| Time | Transaction A | Transaction B |
|---|---|---|
| 1 | Holds lock on account 10 | |
| 2 | | Holds lock on account 20 |
| 3 | Wants lock on 20, must wait on B | |
| 4 | | Wants lock on 10, must wait on A |

```text
A holds 10, waits for 20
    ^          |
    |          v
B waits for 10, holds 20
```

Neither transaction can proceed if both hold resources while waiting solely on the other. The database typically detects this, picks one transaction as the victim, and returns an error to break the cycle.

Do not design applications assuming a specific request will always be the victim or that deadlocks only occur between two identical SQL statements.

## 2. Distinguishing timeout types

| Symptom | What is it waiting on? | Typically related configuration |
|---|---|---|
| Lock wait timeout | A lock or locked resource in the database | DBMS/transaction lock settings |
| Query/statement timeout | Statement running longer than allowed | JDBC query timeout, MyBatis statement timeout, DB statement settings |
| Transaction timeout | Time budget for a transaction unit | Transaction manager and database infrastructure |
| Pool connection timeout | Not yet able to acquire a connection from pool | Pool settings such as connection wait timeout |
| Timeout at API or caller | Not yet received result for the overall call | HTTP client/server or orchestration layer |

These types can be related but are not synonymous. A query timeout can happen because a statement waited too long on a lock, or because of an expensive table scan or sort.

A pool timeout can happen because multiple transactions hold connections while waiting on locks. However, simply increasing pool wait timeout will not resolve a database-side deadlock cycle.

## 3. Opposing access orders create deadlock conditions

Example transferring data between two entities:

```text
Thread A: updates source entity 10, then target entity 20
Thread B: updates source entity 20, then target entity 10
```

Both follow the rule "source first, target second," yet the physical lock acquisition order is reversed. Business role names do not form a unified resource ordering.

An easier-to-verify rule is always approaching IDs in ascending order, regardless of whether they are source or target:

```text
Every thread: lock smaller ID first, larger ID second
```

Across multiple tables, you also need a consistent resource-group order, such as always touching the orders table before the inventory table across all related paths. Do not fix just one service while leaving cancellation flows, background jobs, or migrations acquiring locks in reverse.

Consistent ordering eliminates one class of deadlocks, but does not prove all deadlocks are gone. Locks involving indexes, foreign keys, triggers, or other statements can still participate.

## 4. Example of ordered row locking in MyBatis

Example using `FOR UPDATE` syntax compatible with PostgreSQL/MySQL in appropriate configurations:

```java
public interface AccountMapper {
    Long lockById(@Param("id") long id);

    int debit(@Param("id") long id,
              @Param("amount") BigDecimal amount);

    int credit(@Param("id") long id,
               @Param("amount") BigDecimal amount);
}
```

```xml
<mapper namespace="example.account.AccountMapper">

    <select id="lockById"
            resultType="long"
            useCache="false"
            flushCache="true">
        SELECT id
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

The interface must live in a package matching the namespace; `@Param` is from MyBatis and `BigDecimal` is from `java.math`. The XML declarations follow the project's standard format.

For a statement intended to acquire a lock, you do not want the read served from a stale cached result. The example disables second-level cache and requests a flush on top-level SELECT calls to avoid reusing an earlier local cache along standard paths.

This is not a setting that replaces a transaction. `FOR UPDATE` must sit inside a transaction with an appropriate lifecycle; if the lock is released immediately after an auto-commit statement, it does not protect the subsequent sequence of operations as intended.

## 5. Service locks resources first, then executes business logic

```java
@Service
public class TransferService {
    private final AccountMapper accountMapper;

    public TransferService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId) {
            throw new IllegalArgumentException("Both accounts must be different");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        if (accountMapper.lockById(firstId) == null
                || accountMapper.lockById(secondId) == null) {
            throw new IllegalStateException("Account not found");
        }

        if (accountMapper.debit(fromId, amount) != 1) {
            throw new IllegalStateException("Insufficient balance to debit");
        }
        if (accountMapper.credit(toId, amount) != 1) {
            throw new IllegalStateException("Unable to credit amount");
        }
    }
}
```

Assumes calls pass through the Spring proxy, the manager uses the proper data source, and write methods use an Executor returning immediate row counts appropriately.

Two opposing transfer transactions both attempt to lock the smaller ID first. One transaction can wait immediately on the first lock rather than holding opposite ends and forming a cycle as in the initial example.

The example illustrates lock ordering, not the full design of a production financial system. Other paths touching the same data must also follow the chosen resource-ordering rule.

Do not simply append `ORDER BY id` to an arbitrary UPDATE statement and assume all internal lock acquisition ordering is guaranteed. Execution plans and locking behavior depend on the DBMS; choose techniques the system can verify.

## 6. Keep transactions short and lock scopes narrow

Consistent ordering works better when transactions do not hold locks longer than necessary.

Common causes of prolonged lock hold times include:

- Calling a slow network service after writing data.
- Waiting on user input or other tasks while the transaction remains open.
- Missing indexes causing queries to scan many rows before locating target records.
- Large batches holding many locks until the end of the transaction.
- Bundling unnecessary read/write steps into a single transaction boundary.

You can validate inputs and run pure Java computations before acquiring locks. However, conditions that can shift due to contention must still be re-checked via SQL or an appropriate transactional mechanism.

Splitting transactions reduces lock hold times but alters overall atomicity. Do not split solely to reduce deadlocks if business requirements dictate the changes must complete together without an alternative coordination mechanism.

## 7. Configuring timeouts in MyBatis

A statement can specify a query timeout:

```xml
<update id="updateStatus" timeout="5">
    UPDATE purchase_order
    SET status = #{status}
    WHERE id = #{id}
</update>
```

MyBatis also has a default setting:

```yaml
mybatis:
  configuration:
    default-statement-timeout: 5
```

The statement timeout value follows the JDBC contract, measured in seconds in this configuration. Cancellation support and error reporting timing still depend on the driver and database.

This does not directly configure a dedicated lock timeout across all database engines. For instance, PostgreSQL can set a per-transaction lock wait limit with a dedicated command:

```sql
SET LOCAL lock_timeout = '2s';
```

This command has PostgreSQL-specific scope and syntax, and must run inside the relevant transaction before the statement governed by that policy. Do not reuse it generically for MySQL or SQL Server.

Spring's transaction timeout also needs to be understood in terms of how the infrastructure applies it. It is not a timer that abruptly interrupts every line of Java or every network call at an exact instant.

## 8. After an error, know what state the transaction is in

The DBMS may roll back the entire transaction, abort only the statement, or require the transaction to be rolled back before continuing. Deadlocks and lock timeouts do not necessarily share the same behavior.

For example, one environment may abort the whole transaction when picking a deadlock victim, whereas a lock timeout under another configuration only cancels the statement. Do not apply a single assumption to every database and driver.

In a Spring service, the easiest coordination approach is typically letting an appropriate exception propagate past the `@Transactional` boundary, failing the unit of work and completing rollback per policy before considering a retry.

Do not catch the error and continue running remaining writes as if earlier steps were always intact or always rolled back. You need to understand the actual transaction state and business contract.

## 9. Retry at a fresh transaction boundary

A deadlock can be a transient situation where a new attempt with different timing succeeds. However, a retry must re-run the true unit of work after the failed attempt has ended.

```text
Retry coordinator
    +-- attempt 1 --> transaction 1 --> deadlock --> rollback complete
    +-- wait per policy
    +-- attempt 2 --> transaction 2 --> re-read/re-check --> write --> commit
```

Do not simply repeat the last SQL statement inside the same failed transaction. Previously read data, acquired locks, and earlier writes may no longer be in the state the new attempt requires.

One way to structure this in Spring is having a retry coordinator invoke a transactional method on another bean via its proxy. The coordinator must not wrap the entire retry loop inside one long transaction; each call needs its own genuine boundary.

If an outer transaction already exists, re-evaluate propagation and completion semantics. `REQUIRES_NEW` creates a separate transaction, yet introduces the possibility of the inner part committing independently of the outer part; do not use it as a shortcut to bypass unit-of-work design.

A retry policy should include:

- Matching only errors the project has explicitly classified as retryable.
- Bounding attempt counts and total wait time.
- Backoff, usually with jitter to prevent competing tasks from colliding again simultaneously.
- Re-reading and re-checking required data inside the fresh transaction.
- Ensuring external side effects are safe to repeat or properly coordinated.

A "deadlock" error does not automatically undo emails sent or external services called prior to the failure. Design those side effects alongside the transaction mechanism, such as an outbox workflow when appropriate.

## 10. Identifying errors via structured information

MyBatis-Spring can translate JDBC errors into `DataAccessException` subclasses. Depending on the driver and library version, lock or deadlock errors may fall under locking/concurrency hierarchies or a more general category.

Do not retry every `DataAccessException`. A unique violation, syntax error, or missing table generally will not be solved by running the exact same code again.

Prefer classifying by exception type together with verified error codes/SQLState for the active database, preserving the root cause and isolating classification logic in one place. Do not scatter `message.contains("deadlock")` checks throughout services.

A lock timeout can also signal that another transaction is holding locks for too long. Relentless retries can amplify load if the underlying cause of lock retention goes unaddressed.

## 11. Gathering evidence to find the cycle

An application error report typically only shows the transaction chosen as the victim, without describing the other participating transaction completely.

When investigating, link together:

| Information | Why it is needed |
|---|---|
| Statements and lock-related parameters | Identify the contested rows or data ranges |
| SQL statement sequence within each transaction | Spot opposing resource acquisition orders |
| Start/end timestamps and wait durations | Separate long-running transactions from slow standalone queries |
| Connection, DB session, or relevant transaction ID | Correlate application logs with DB diagnostics |
| DBMS deadlock/lock-wait reports | See held locks, waiting locks, and participating sessions |
| Execution plans and indexes | Understand why a statement touched more rows or index entries than expected |

Inspect other access paths as well, such as background jobs, triggers, and other applications sharing the table. Do not fix only the SQL appearing at the bottom of the stack trace while ignoring the opposing transaction holding the lock.

## 12. Controlled concurrency testing

To reproduce opposing lock orderings, use two independent connections/transactions and coordinate steps with latches or barriers before key points. Never share a single `SqlSession` across two threads.

A test scenario could look like:

1. A locks row 10, B locks row 20.
2. After confirming both hold their first locks, A requests 20 and B requests 10.
3. Collect errors and verify transactions terminate cleanly.
4. Change both paths to use the same 10-then-20 order.
5. Verify the old cycle no longer reproduces under the test setup and final data is correct.

Tests must have bounded timeouts and always clean up resources on failure. An infinitely hanging test can mask a test coordination bug rather than providing evidence about the application.

Beyond deadlocks, separately test a scenario where one transaction holds a lock too long while another hits a lock timeout. Do not treat both scenarios as the same test.

Mocking a Mapper to throw a lock exception is useful for testing retry logic, but proves neither real lock ordering nor actual database rollback.

## 13. Design rules

Pick a unified resource ordering, keep transactions as short as business rules permit, and use SQL/indexes to narrow locked work. Distinguish timeouts across layers so you configure the right target.

When errors happen, terminate the transaction cleanly and retry only narrowly classified cases with explicit bounds. MyBatis keeps SQL and execution outcomes explicit; correctness under deadlocks still depends on access design and transaction boundaries across the entire application.
