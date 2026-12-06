# Isolation levels and DBMS behaviors to verify

Isolation levels define how concurrent transactions observe and affect each other's data. MyBatis can request a level via JDBC or participate in a Spring-managed transaction, but actual locking, snapshots, conflicts, and read timing remain governed by the database management system and its configuration.

Do not pick an isolation level from a textbook table alone and conclude every update case is correct. You need to identify the business invariant, the types of SQL statements running, and the concurrent behavior that must be verified on the target database. A test must also exclude MyBatis caching effects to genuinely observe the database.

## 1. Isolation is not the same as atomicity

Atomicity ensures a multi-step transaction is either accepted together or canceled together. Isolation answers a different question: when two transactions run concurrently, what can each transaction see and what decisions can it make based on that?

For example, two transactions both read remaining quantity as `10`, each computes the new value `9`, and both write `9`. Both transactions may be individually atomic, yet the business outcome is still wrong if two deductions should have left `8`.

Adding `@Transactional` does not by itself prove a "read, check, write" workflow is safe under contention. You must examine how isolation, write statements, locks, versions, and constraints work together.

## 2. Phenomena to name accurately

| Phenomenon | Meaning |
|---|---|
| Dirty read | Reading uncommitted changes from another transaction |
| Nonrepeatable read | Re-reading previously read data and seeing values changed by another committed transaction |
| Phantom read | Re-running a search condition and seeing the matching set of rows change |
| Lost update | A change is overwritten because a write decision relied on stale data |
| Write skew | Two transactions modify different rows yet their combined result violates a cross-row constraint |
| Serialization anomaly | Outcome of successful transactions is not equivalent to any valid serial execution order |

Lost update and write skew help identify business bugs that checking only for dirty reads fails to catch.

A minimal baseline view often used when learning standard levels:

| Level | Dirty read | Nonrepeatable read | Phantom under minimal model |
|---|---|---|---|
| READ UNCOMMITTED | Possible | Possible | Possible |
| READ COMMITTED | Not allowed | Possible | Possible |
| REPEATABLE READ | Not allowed | Not allowed | Possible |
| SERIALIZABLE | Not allowed | Not allowed | Not allowed |

A DBMS may provide stronger guarantees at a given level or implement them using different mechanisms. Serializable can also reject a transaction to preserve its guarantee; it does not mean every transaction always completes without waiting or failing.

## 3. Requesting an isolation level with plain SqlSession

MyBatis provides the `TransactionIsolationLevel` enum and session-opening overloads:

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.TransactionIsolationLevel;

try (SqlSession session = sqlSessionFactory.openSession(
        TransactionIsolationLevel.REPEATABLE_READ)) {
    // Statements for this transaction scope.
    // Commit when writes succeed; roll back when work is canceled.
}
```

In typical JDBC usage, this overload creates a non-auto-commit session and requests the chosen level. If using `openSession()` without specifying one, isolation typically relies on the datasource/driver. Standard levels represented by the enum include `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, along with `NONE` for the corresponding JDBC capability; do not treat `NONE` as a business policy to pick for speed.

You can inspect the JDBC level reported on the transaction's own connection:

```java
int actualJdbcLevel = session.getConnection().getTransactionIsolation();
```

This information is useful, but does not replace checking database options such as row versioning, table types, query hints, or locking behavior. Certain specialized features, such as snapshot mode in a DBMS, are not simply a matter of adding an enum value of the same name in MyBatis.

Overloads and JDBC levels are described in the [MyBatis Java API](https://mybatis.org/mybatis-3/java-api.html#sqlsessionfactory).

## 4. Configuration in Spring must match the transaction actually created

Example declaring isolation on a service:

```java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(isolation = Isolation.REPEATABLE_READ)
public void performConsistentWork() {
    // Call Mappers managed by MyBatis-Spring.
}
```

This snippet assumes the transaction proxy mechanism is active and the transaction manager manages the right datasource. If the method joins an outer transaction under standard propagation, it may use the outer transaction's attributes rather than creating a new physical transaction with the newly declared isolation.

Therefore, seeing the annotation is insufficient proof that the connection is at the desired level. Check the call path, propagation, manager, and actual transaction state. See [Spring transaction propagation rules](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

Do not open a separate raw session inside the method and assume it shares isolation and transaction with the injected Spring Mappers.

## 5. Same isolation level name, different behavior across databases

### PostgreSQL

PostgreSQL defaults to READ COMMITTED; a SELECT usually reads a snapshot as of statement start. READ UNCOMMITTED is treated as READ COMMITTED. PostgreSQL's REPEATABLE READ disallows phantom reads across snapshot reads but can still exhibit serialization anomalies; SERIALIZABLE may require retries when conflicts are detected. See [PostgreSQL isolation documentation](https://www.postgresql.org/docs/current/transaction-iso.html).

Do not infer that "repeatedly reading the same data" means all cross-row rules are automatically protected.

### MySQL InnoDB

InnoDB defaults to REPEATABLE READ. Normal consistent reads use a snapshot established by the first eligible read in the transaction. Locking reads and write statements have different locking mechanisms from plain SELECTs; indexes along with unique or range conditions affect lock scope. READ COMMITTED creates a fresh snapshot for each consistent read. See [InnoDB documentation](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html).

Do not extrapolate the behavior of a plain SELECT directly onto `SELECT ... FOR UPDATE` or UPDATE in the same use case without verifying.

### SQL Server

READ COMMITTED is SQL Server's default, but read behavior depends on `READ_COMMITTED_SNAPSHOT`: it may use locks or row versioning depending on configuration. REPEATABLE READ keeps protection on read rows yet can still experience phantoms; SNAPSHOT is a separate mode requiring corresponding configuration conditions. See [SQL Server documentation](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql).

The same JDBC value READ COMMITTED does not fully describe the underlying database mechanism in use. Development and production environments with different options can exhibit different wait times and contention results.

## 6. MyBatis cache can skew isolation tests

Suppose transaction A executes the same SELECT statement twice with the same parameters. If the session uses `SESSION`-scoped local cache, the second read may receive cached data rather than sending the query back to the database.

The result "two identical reads" in that case does not prove the database guarantees repeatable read.

When verifying isolation, actively control caching, such as using a test-specific configuration:

```java
configuration.setLocalCacheScope(
        org.apache.ibatis.session.LocalCacheScope.STATEMENT);
```

And disable second-level caching on the probe statement:

```java
@Select("SELECT value_num FROM isolation_probe WHERE id = #{id}")
@Options(useCache = false)
Integer readValue(@Param("id") long id);
```

Another approach is to clear the local cache before the read under observation:

```java
session.clearCache();
```

However, `useCache=false` only concerns the statement's second-level cache; it does not replace local cache control. Likewise, `clearCache` alone is not a general strategy to bypass every cache layer.

Configuration adjustments must be made in an appropriate test setup, not arbitrarily mutating a `Configuration` serving concurrent tasks. Log the actual SQL executed so you know whether the test is observing the database or a cache.

## 7. Designing a minimal probe without sharing sessions

Dedicated test schema:

```sql
CREATE TABLE isolation_probe (
    id BIGINT PRIMARY KEY,
    category VARCHAR(30) NOT NULL,
    value_num INTEGER NOT NULL
);
```

Probe mapper:

```java
package com.example.isolation;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface IsolationProbeMapper {
    @Select("SELECT value_num FROM isolation_probe WHERE id = #{id}")
    @Options(useCache = false)
    Integer readValue(@Param("id") long id);

    @Select("SELECT COUNT(*) FROM isolation_probe WHERE category = #{category}")
    @Options(useCache = false)
    Long countByCategory(@Param("category") String category);

    @Update("UPDATE isolation_probe SET value_num = #{value} WHERE id = #{id}")
    int updateValue(@Param("id") long id, @Param("value") int value);

    @Insert({
        "INSERT INTO isolation_probe (id, category, value_num)",
        "VALUES (#{id}, #{category}, #{value})"
    })
    int insert(@Param("id") long id,
               @Param("category") String category,
               @Param("value") int value);
}
```

Register the Mapper in a test configuration with controlled caching. Prepare and commit baseline data before starting the two transactions under observation.

Each task A/B must have an independent session and connection. Do not run two threads on the same `SqlSession`; that is misusing session lifecycle rather than testing database concurrency. The pool needs enough connections for the coordinated transactions.

Use latches/barriers with timeouts to create deterministic schedules. Do not simply insert `sleep` and hope the thread ordering always repeats.

## 8. Nonrepeatable read scenario

Initial data: `id=1`, `value_num=100`, committed.

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Begin with target isolation | Not yet writing |
| 2 | Read id=1, gets 100 | Wait for signal that A has read |
| 3 | Keep transaction open | Update value_num=200, attempt commit |
| 4 | Re-read id=1 when test schedule permits | Completed or blocked on lock |
| 5 | Finish transaction | Completes if previously blocked |

Do not assume every level must pass through "B commits first then A reads a second time." Under a mechanism holding read locks, B may be blocked until A finishes. If the test waits indefinitely for B to commit while A still holds the lock, the test schedule itself creates a deadlock/hang.

Record at least:

- Values A observes on each read.
- Whether B was able to commit before A finished.
- Any lock waits, timeouts, or exceptions.
- Whether the second SQL query actually reached the database.

READ COMMITTED typically allows the re-read value to change after B commits, whereas snapshot or lock-retaining levels may behave differently. Conclusions must be tied to the database, configuration, and type of SELECT used.

## 9. Phantom and range locking scenario

Initial data has two rows with `category='OPEN'`. A counts or reads the list of OPEN rows; B inserts a new OPEN row.

```text
A: SELECT ... WHERE category = 'OPEN'
B: INSERT a new row with category = 'OPEN'
B: attempt COMMIT
A: rerun the same condition
```

Observable outcomes can vary:

- A sees the newly added row.
- A keeps the old visible set via snapshot.
- B is blocked by a range-locking mechanism.
- One transaction is rejected to preserve isolation.

Maintaining a stable snapshot and blocking new inserts are not the same mechanism, even though A may see the same row count in both cases.

Repeat the scenario with plain SELECT, locking reads, and the actual indexes production uses if they belong to the use case. Changing indexes or condition ranges can affect locks and performance; do not evaluate on a test table lacking equivalent access structures.

## 10. Lost update: verify how writes work, not just reads

A test where two transactions both read `value_num=10`, both compute `9`, and write an absolute value can lose one update:

```sql
UPDATE isolation_probe SET value_num = 9 WHERE id = 1;
```

If the business operation is decrementing by one unit, a conditional relative update usually expresses intent more clearly:

```sql
UPDATE isolation_probe
SET value_num = value_num - 1
WHERE id = #{id}
  AND value_num >= 1;
```

Or use optimistic locking with a version column:

```sql
UPDATE some_table
SET some_value = #{newValue}, version = version + 1
WHERE id = #{id} AND version = #{expectedVersion};
```

These are two distinct write protocols to choose according to business requirements. Do not conclude all lost updates are automatically prevented simply because a transaction runs at REPEATABLE READ; concurrent update behavior depends on the database and SQL.

Check affected row counts, final state, and how the service responds when a request is no longer valid. If using version, all relevant write paths must follow that protocol.

## 11. Write skew: individual rows valid but shared invariant broken

Suppose two intake desks A and B are open; the rule is that at least one desk must always remain open.

```text
T1 reads: A open, B open -> decides to close A.
T2 reads: A open, B open -> decides to close B.
T1 updates row A.
T2 updates row B.
Both commit -> neither desk remains open.
```

The two transactions do not necessarily write the same row, so checking a version on each individual row does not protect the shared invariant. A repeatable snapshot also does not inherently solve this problem.

Directions to evaluate include SERIALIZABLE transactions with retry handling, locking a shared coordinating resource, or redesigning data/constraints so decisions and writes are properly coordinated. If locking multiple rows, lock order and lock scope must be consistent to avoid unnecessary contention.

Verification scenarios must assert the final invariant, not merely that each UPDATE returned one row. When a transaction is rejected due to a serialization conflict, that may be the correct protective behavior, not proof that SERIALIZABLE "doesn't work."

## 12. Serializable still requires error handling and unit-level retries

High isolation levels do not eliminate deadlocks, serialization failures, or lock timeouts. They can turn an incorrect business outcome into a rejected transaction, and the application needs an appropriate policy.

If an error is identified as retryable according to the database/driver, you must normally roll back and retry **the entire business transaction** from fresh data. Merely rerunning the last statement in a failed transaction or reusing stale read decisions can defeat the protection.

A retry policy should have a limit, appropriate backoff, and ensure side effects are not duplicated. Do not retry every exception such as validation errors or unrecoverable business constraint violations.

After a timeout or deadlock, transaction state can differ across DBMSs and error types. To avoid continuing in an unknown state, the owner should properly terminate/roll back and establish a new scope for the retry if policy permits.

## 13. What to record in verification results

| Information group | Content |
|---|---|
| Environment | DBMS, version, driver, storage engine if applicable |
| Isolation | Requested level and actual level/options in effect |
| Transaction | Auto-commit, begin/commit/rollback scope, manager |
| SQL | Plain SELECT, locking read, UPDATE, predicates, and relevant indexes |
| Cache | Local cache, second-level cache, and evidence of actual SQL executed |
| Concurrency schedule | Milestones when A/B read, wrote, waited, committed |
| Outcome | Observed values, row counts, wait times, exceptions |
| Business | Whether the final invariant was preserved |

Do not use a test running on an in-memory database with different concurrency mechanics to definitively infer production behavior. The test environment must represent the target DBMS, especially for snapshots, range locks, and deadlocks.

When choosing an isolation level for a MyBatis application, start from the data invariant to protect and then verify specific transaction schedules. Isolation, conditional SQL, constraints, locks or versions, and retry policies must form a consistent contract; an enum name or annotation is only one part of that contract.