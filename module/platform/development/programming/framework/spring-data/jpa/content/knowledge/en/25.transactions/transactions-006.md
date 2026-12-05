# Isolation levels, read phenomena, and database support

Two requests running the exact same Java code can still make decisions from different versions of the data. Transaction isolation defines the interactions the database permits between concurrent transactions; it is not determined solely by attaching `@Transactional`.

In Spring Data JPA, the annotation configures transaction intent. Actual behavior also depends on the transaction manager, JPA provider, JDBC driver, database, and the type of statement being executed. The JPA persistence context can also retain stale entities, making observations in Java differ from a fresh read in the database.

This lesson distinguishes read phenomena, the limits of theoretical isolation tables, and how to verify behavior on the target database. Runnable SQL examples are explicitly noted as PostgreSQL; they use lab data and do not touch operational data.

## 1. What questions does isolation answer?

Suppose transaction T1 reads inventory while T2 modifies it before T1 finishes. Questions to ask:

- Is T1 allowed to see changes T2 has not yet committed?
- Can two SELECTs in T1 see different values?
- Can the same search condition return more or fewer rows?
- Can two transactions both commit and violate an invariant even though each transaction read consistent data?

Isolation is not synonymous with:

- Longer transactions are safer.
- Having an annotation makes all requests run sequentially.
- Read-only is an immutable snapshot.
- If a Java entity has not changed, the database has not changed either.
- Every concurrency error turns into lock waiting instead of an exception.

Describe the business invariant first, then choose a mechanism strong enough to protect it.

## 2. Dirty read: reading uncommitted data

Initial data is balance `100`:

| Step | T1 | T2 |
|---:|---|---|
| 1 | | UPDATE balance to 50, uncommitted |
| 2 | Reads 50 if dirty read is allowed | |
| 3 | | ROLLBACK, balance returns to 100 |

T1 used a value that never became a committed result of T2. If a decision or calculation is sent outward from that value, T2's rollback cannot revoke the external effect T1 already produced.

Dirty read differs from a transaction seeing its own uncommitted changes. Re-reading data that the transaction itself just wrote is normal behavior in many isolation models.

Do not assume you can reproduce dirty read using `READ_UNCOMMITTED` on every database. An engine may map the requested level to a stronger protection level.

## 3. Non-repeatable read: same row, committed value changes

| Step | T1 | T2 |
|---:|---|---|
| 1 | SELECT balance = 100 | |
| 2 | | UPDATE balance = 120, COMMIT |
| 3 | SELECT again, sees 120 | |

T1 is not reading dirty data: both reads can be committed data. The issue is that two statements in the same transaction do not have the same view of that row.

A similar case is when an already-read row is deleted and committed by another transaction before the next read.

This may be acceptable in an API that only needs the latest information per statement. However, a multi-step report may need the same snapshot to avoid combining parts from different points in time.

## 4. Phantom read: the set of rows matching a condition changes

Suppose T1 counts enrollments for course 10:

| Step | T1 | T2 |
|---:|---|---|
| 1 | COUNT with course_id=10 returns 5 | |
| 2 | | INSERT a matching enrollment, COMMIT |
| 3 | COUNT again returns 6 | |

The set of rows satisfying the predicate changed. Unlike non-repeatable read, which is typically illustrated by the value of the same row, phantom relates to a condition range/result set.

An UPDATE that moves a row into or out of the predicate can also cause the result set to change. Do not look only for INSERTs when investigating such a phenomenon.

Locking a few existing rows does not necessarily lock "gaps where no rows exist yet" or all rows that might satisfy the predicate in the future. The engine's range/predicate locking or snapshot mechanism determines the corresponding protection.

## 5. Theoretical tables are minimum guarantees, not every implementation

Common table used to learn ANSI/SQL levels:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ_UNCOMMITTED | Possible | Possible | Possible |
| READ_COMMITTED | Not allowed | Possible | Possible |
| REPEATABLE_READ | Not allowed | Not allowed | Possible under standard model |
| SERIALIZABLE | Not allowed | Not allowed | Not allowed under serializable semantics |

"Possible" does not mean every execution schedule produces that phenomenon. Nor does it mean an engine must allow the phenomenon: an implementation may provide stronger protection.

Serializable in its intended semantics means the outcome of committed transactions is equivalent to some serial execution order. This does not require every transaction to actually execute one after another; the engine may use locks, snapshots, conflict detection, and abort a transaction when necessary. [Isolation and serialization anomalies](https://www.postgresql.org/docs/17/transaction-iso.html)

The three read phenomena also do not describe all errors during read-then-write. You must examine lost update, write skew, and specific business invariants.

## 6. Lost update is not just a read phenomenon

Suppose two transactions both read the value `100` and compute on the application side:

```text
T1 muốn giảm 10 → tính 90
T2 muốn giảm 20 → tính 80
```

If each side then writes a constant derived from the stale read and both are allowed to commit, the result may be `80` instead of `70`.

Do not infer that every READ_COMMITTED or REPEATABLE_READ across all engines behaves the same when both sides UPDATE. Some implementations block, some detect conflict or abort, and some require additional application mechanisms to avoid overwriting stale state.

Protection approaches depending on the use case:

- `@Version` to detect entity update conflicts.
- Pessimistic locking before computing and writing when appropriate.
- An atomic UPDATE statement relative to the current quantity, paired with business conditions.
- Constraints or a data model that expresses the invariant better.

SQL example with different semantics from reading quantity and writing back a constant:

```sql
update inventory_item
set available_quantity = available_quantity - :quantity
where sku = :sku
  and available_quantity >= :quantity;
```

You must check the affected row count and the policy when inventory is insufficient. The atomicity of the statement and DB constraints are key; a preceding SELECT step does not eliminate the race by itself.

## 7. Write skew: a stable snapshot may still be insufficient

Rule: at least one person must always be on call. Initially both A and B are on call.

| Step | T1 | T2 |
|---:|---|---|
| 1 | Counts 2 people on call | |
| 2 | | Counts 2 people on call |
| 3 | Turns off on-call for A | |
| 4 | | Turns off on-call for B |
| 5 | Commits if the mechanism in use allows | Commits if the mechanism in use allows |

Each transaction relies on its own valid snapshot. Because they modify two different rows, per-row versions do not necessarily produce a direct conflict. The final result can violate the shared rule.

This is why you cannot conclude "there were no phantoms in the test, so all read-then-write decisions are safe." Multi-row consistency requires a mechanism that protects that invariant itself.

Directions to evaluate:

- A transaction with appropriate serializable guarantees and retrying the entire unit of work when aborted.
- Locking a shared resource representing the group/rule.
- Redesigning the data/constraints or conditional updates around a shared coordination point.

Choose according to the database and workload. Do not just raise an isolation enum and skip testing concurrent write schedules.

## 8. PostgreSQL: RU matches RC, RR is stronger than the simple phantom table

For PostgreSQL 17 per the documentation:

- READ_UNCOMMITTED behaves like READ_COMMITTED.
- READ_COMMITTED reads a per-statement snapshot for plain SELECTs.
- REPEATABLE_READ preserves a consistent snapshot view across the transaction and does not allow phantom reads under this implementation.
- REPEATABLE_READ can still have serialization anomalies.
- SERIALIZABLE uses conflict detection to preserve serializability and may require retrying when a transaction is aborted due to conflict.

This is a practical difference from the commonly taught three-phenomena table. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/17/transaction-iso.html)

Do not interpret "RR has no phantoms" as "RR is already Serializable." The two levels still differ in the read/write schedules they accept.

Snapshots also do not cover resources outside the database. Making two HTTP calls inside a transaction has no guarantee of receiving the same data just because the JDBC transaction is repeatable read.

## 9. MySQL InnoDB: distinguish consistent reads from locking reads

MySQL 8.4 documentation states that InnoDB supports all four levels and defaults to REPEATABLE_READ. With plain consistent SELECTs in RR, reads are based on the snapshot established by the first consistent read. In READ_COMMITTED, each consistent read gets a fresh snapshot. [InnoDB transaction isolation levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)

However, `SELECT ... FOR UPDATE`, forms of locking reads, and DML have different read/locking rules than plain SELECTs. Indexes and search conditions by unique key or range affect the scope of record/gap/next-key locks.

Therefore, a test using only plain SELECTs is insufficient to infer the behavior of a use case with `FOR UPDATE` or UPDATE. Do not lump everything into "every query in RR always sees the exact same snapshot" while ignoring statement types.

Record the table engine, indexes, and actual SQL statements. A setup labeled MySQL that uses a different storage component or topology may require different assumptions from the InnoDB examples.

## 10. SQL Server and Oracle are not identical to PostgreSQL just for sharing level names

### SQL Server

SQL Server provides the four familiar levels along with SNAPSHOT capability. READ_COMMITTED can use locking or row versioning depending on the `READ_COMMITTED_SNAPSHOT` configuration; REPEATABLE_READ and SERIALIZABLE also have different lock scopes. [SET TRANSACTION ISOLATION LEVEL](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql?view=sql-server-ver17)

Do not equate:

```text
READ_COMMITTED dùng row versioning theo statement
```

with:

```text
SNAPSHOT cho góc nhìn transaction tương ứng
```

Spring `Isolation` does not have a single portable enum named SNAPSHOT across all databases. Using vendor-specific capabilities requires configuration and testing specific to the SQL Server/driver deployed.

### Oracle Database

Oracle Database 19c documentation describes default READ_COMMITTED, SERIALIZABLE, and READ_ONLY mode; it does not provide four options as a one-to-one mapping from the Spring enum. READ_COMMITTED queries have statement-level consistency, while other applicable modes have a transaction-level view. [Oracle data concurrency and consistency](https://docs.oracle.com/en/database/oracle/oracle-database/19/cncpt/data-concurrency-and-consistency.html)

Do not request REPEATABLE_READ on Oracle and treat a startup without errors as having the exact desired contract. You must verify how the driver/manager reacts and what guarantees the use case actually requires.

Descriptions of snapshots and row-conflict detection are also insufficient to infer that every multi-row invariant is protected identically across engines. Keep write-skew tests matching real rules when evaluating isolation levels with the same name.

## 11. Implementation reference table to start testing

| Illustrative system | Points to remember | Things to record when testing |
|---|---|---|
| PostgreSQL | RU maps to RC; RR has no phantoms yet still has serialization anomalies | Actual level, plain vs locking statements, serialization errors |
| MySQL InnoDB | Consistent read and locking read differ | Engine, indexes, snapshot/locking statements |
| SQL Server | RC depends on row versioning config; has separate SNAPSHOT | Database options, actual level, locks/ranges, and row versioning |
| Oracle | Does not map one-to-one to all four common levels | Supported modes, driver behavior, snapshot and conflict handling |

The table is a starting point, not a substitute for version documentation or a benchmark. The default level may also have been changed at the server, session, or environment connection pool level.

## 12. Configuring isolation at the service boundary

Example expressing intent to read multiple report parts within the same transaction on a database supporting the requested level:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseReportService {
    private final EnrollmentRepository enrollments;
    private final PaymentRepository payments;

    public CourseReportService(
            EnrollmentRepository enrollments,
            PaymentRepository payments) {
        this.enrollments = enrollments;
        this.payments = payments;
    }

    @Transactional(isolation = Isolation.REPEATABLE_READ, readOnly = true)
    public CourseReport summarize(Long courseId) {
        long enrollmentCount = enrollments.countByCourseId(courseId);
        java.math.BigDecimal paidTotal = payments.totalPaidForCourse(courseId);
        return new CourseReport(enrollmentCount, paidTotal);
    }
}
```

The snippet assumes both repositories share the same database/transaction and that the `CourseReport` record and the queries are already defined in the project. It illustrates where to place the boundary, not a complete persistence suite.

`readOnly=true` is a declaration/hint for transactions and infrastructure optimization; it does not raise isolation on its own. `Isolation.DEFAULT` also does not strictly mean READ_COMMITTED, but rather uses the default behavior of the corresponding transaction/connection system. [Transactional attributes](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)

Keep transactions short per unit of work. A long-running report transaction can hold snapshots/versions or locks for a long time, increasing system overhead even without writing data.

## 13. Isolation on an inner method does not automatically upgrade an outer transaction

Suppose service A has already opened READ_COMMITTED and calls service B, which declares SERIALIZABLE with propagation REQUIRED.

```text
A: transaction đang tồn tại
  → B: REQUIRED tham gia transaction của A
```

Normally B uses the outer transaction's characteristics and does not automatically raise the running level just because B's annotation requests a higher one. Spring allows enabling validation to reject certain mismatches rather than silently joining. [Propagation and existing transactions](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-propagation.html)

You must identify which point actually opens the physical transaction. Similarly, self-invocation that does not cross the proxy under standard proxy configuration can prevent the annotation from being applied as intended.

REQUIRES_NEW can open an independent transaction with its own characteristics, yet it also changes atomicity and requires extra resources. Do not use it merely as a trick to raise isolation while ignoring that inner and outer parts commit independently.

## 14. Support must pass through multiple layers

Chain to verify:

```text
@Transactional isolation
  → transaction manager
  → JpaDialect/provider integration
  → JDBC connection/driver
  → database và cấu hình session
```

The standard JPA API does not provide a simple portable way to set every JDBC isolation level across all providers. The transaction manager/dialect must support an appropriate way to apply it. For example, DefaultJpaDialect may reject non-default isolation instead of emulating it itself. [DefaultJpaDialect API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/DefaultJpaDialect.html)

When a level is unsupported, you may hit a configuration/execution error, or the driver/database may map it according to its capabilities. Do not ignore exceptions or merely check that the annotation is present in source code.

If you need to inspect the actual level on PostgreSQL within the current transaction:

```sql
show transaction_isolation;
```

Other systems have different syntax/diagnostics. You must run it on the connection belonging to the transaction under investigation; opening a new connection and reading its default does not prove the service transaction's level.

## 15. First-level cache can hide database read phenomena

Example:

```java
Account first = entityManager.find(Account.class, id);
Account second = entityManager.find(Account.class, id);
```

Within the same persistence context, both can point to the same managed instance. Having a new commit in the database does not automatically force `find` to reload that entity's attributes.

Therefore, seeing `first.getBalance()` and `second.getBalance()` equal is not enough to conclude the database is running REPEATABLE_READ.

When investigating isolation:

- Use SQL/scalar queries that actually hit the database to observe values.
- Or use refresh/clear deliberately, understanding their impact on managed state.
- Control second-level cache/query cache if they might be involved.
- Avoid unintended dirty changes causing auto-flush to emit SQL into the test schedule.

`clear` does not open a new transaction and does not change the database snapshot. Conversely, refresh in RR may still read under the engine's transaction view; it is not a command that breaks isolation to fetch every latest commit outside the contract.

## 16. Two-session PostgreSQL lab

Prepare lab data and commit before opening the test transactions:

```sql
create table isolation_demo (
    id bigint primary key,
    balance integer not null
);

insert into isolation_demo (id, balance) values (1, 100);
```

### 16.1. Observing READ COMMITTED

Session A, initial step:

```sql
begin isolation level read committed;
select balance from isolation_demo where id = 1;
-- 100
```

Then session B:

```sql
begin;
update isolation_demo set balance = 120 where id = 1;
commit;
```

Back to session A:

```sql
select balance from isolation_demo where id = 1;
-- 120 trong lịch chạy đã mô tả.
commit;
```

Neither read in A is dirty, yet they see two different committed values.

### 16.2. Observing REPEATABLE READ

Reset the data and commit before the next run:

```sql
update isolation_demo set balance = 100 where id = 1;
```

Session A:

```sql
begin isolation level repeatable read;
select balance from isolation_demo where id = 1;
-- 100, thiết lập góc nhìn cần quan sát.
```

Session B updates to `120` and commits as before. Session A continues:

```sql
select balance from isolation_demo where id = 1;
-- Vẫn 100 ở lần đọc theo snapshot này.
commit;
```

During reset steps, make sure the session is not left inside an uncommitted transaction. Do not let an uncommitted UPDATE accidentally turn the experiment into a different lock-waiting test.

## 17. Concurrent testing with a deterministic schedule

A reliable test needs at least two independent transactions/connections and coordination checkpoints:

```text
T1 bắt đầu → T1 đọc lần 1
                 ↓ tín hiệu cho T2
T2 bắt đầu → T2 ghi → T2 commit
                 ↓ tín hiệu trở lại T1
T1 đọc lần 2 → T1 kết thúc
```

In Java you can use latches/barriers with finite deadlines to control checkpoints. Do not use arbitrary sleeps as proof that the other transaction has finished committing.

Conditions to maintain:

- No wrapping test transaction that accidentally merges or hides boundaries.
- Do not share an unsafe EntityManager across threads.
- Pool has enough connections for the concurrent transactions in the scenario.
- Fixtures are committed and visible before test threads start.
- Timeouts and cleanup so tests do not hang when a statement blocks.
- Assertions cover read values, commit/abort outcomes, and final data.

If a test simply calls two repository methods sequentially inside one transaction, it has not tested interaction between two transactions.

## 18. Retry is part of the design at higher isolation levels

A database may protect an invariant by rejecting an execution schedule rather than making every transaction wait until all succeed. Serializable conflicts, optimistic locking, or deadlocks may require retrying.

Retries should:

1. Catch only the error category identified by the system as retryable.
2. End the failed transaction.
3. Open a new transaction and re-execute the entire unit of work with freshly read data.
4. Have limits on attempt count and duration, with appropriate backoff.
5. Ensure external effects are not unintentionally duplicated.

Do not retry only the final UPDATE statement inside an already-failed transaction. Earlier decisions may have been based on an outdated snapshot.

Emails, payments, or HTTP calls do not automatically roll back with a DB transaction. If they sit inside a retryable unit of work, use idempotency or a mechanism like an outbox per business requirements.

## 19. Choosing mechanisms from invariants, not just level names

| Requirement | Mechanism to evaluate |
|---|---|
| Reading a committed row per request | Default/RC level if sufficient for workload |
| Multi-query report needing the same view | DB-supported transaction-level snapshot and appropriate tests |
| Avoiding overwriting a stale entity | `@Version` or locking/conditional update mechanisms |
| Keeping quantity non-negative | Conditional atomic UPDATE and DB constraints |
| Rule involving multiple rows in the same group | Appropriate serializable, locking a coordination point, or redesigning the invariant |
| Guaranteeing uniqueness of a business key | UNIQUE constraint, along with a conflict-handling policy |

Isolation does not replace constraints. Constraints also do not replace every read-then-write schedule. Select the required cooperating layers and test competitive cases that could break the rule.

Do not raise every transaction to SERIALIZABLE as a default optimization. Evaluate conflict frequency, transaction duration, retries, lock/snapshot scope, and throughput impact.

## 20. Common mistakes

| Misconception | Consequence | Direction to address |
|---|---|---|
| `@Transactional` by default gives a stable transaction-wide snapshot | Reports combine data from different points in time | Verify actual level and read type on target DB |
| DEFAULT is always READ_COMMITTED | Misjudging environments with different configurations | Inspect real connection/transaction defaults |
| RR always has phantoms on every DB | Wrong conclusions on stronger implementations | Distinguish standard table from engine behavior |
| No phantoms seen means write skew is impossible | Missing multi-row invariants | Test corresponding read/write schedules |
| Per-row version protects all group-wide rules | Two transactions editing different rows still violate the rule | Use a mechanism protecting the invariant's scope |
| Finding the same ID twice proves DB isolation | JPA cache masks fresh reads | Use scalar/SQL or controlled refresh |
| Inner method declaring a higher level upgrades the outer transaction | Still joins the outer level in reality | Identify transaction start point and mismatch validation |
| Because the DB supports a level, any provider can set it | Dialect/driver errors | Verify the entire integration chain |
| Testing only read values, ignoring commit | Missing aborts/conflicts at transaction end | Assert transaction outcome and final state |
| Retrying inside a failed context | Decisions based on stale state or broken transaction | Retry the whole unit in a new transaction |

## 21. Practice exercises

On the real database chosen by your project:

1. Record the exact version, engine, driver, and effective default isolation.
2. Run a two-session schedule for non-repeatable read under RC and the corresponding transaction-snapshot level.
3. Create a predicate count to investigate phantoms with plain reads.
4. Compare plain reads with locking reads if the engine differs between them.
5. Design a lost-update schedule and test the effect of `@Version` or conditional UPDATE.
6. Design a multi-row rule like the on-call example and confirm which mechanism actually protects it.
7. Test whether a nested REQUIRED transaction applies an inner isolation declaration.
8. Write a test with latches/deadlines, capturing read values, commit/abort outcomes, and final state.

Do not use results from H2 or another local engine to claim the production database has the same concurrency semantics. Fixtures can be small, but the execution path and key isolation settings must match.

## 22. Completion criteria

After this lesson, you should be able to:

- Distinguish dirty read, non-repeatable read, phantom, lost update, and write skew.
- Read isolation tables as a guarantee model, accounting for real implementations.
- State the key differences among PostgreSQL, InnoDB, SQL Server, and Oracle within your scope of use.
- Place isolation at the transaction-opening boundary and understand that REQUIRED does not automatically upgrade an outer level.
- Verify manager/dialect/driver support and the real level in the DB.
- Avoid using state in the first-level cache as sole evidence of a DB read.
- Test two transactions with a deterministic schedule and an appropriate retry policy.
- Choose isolation together with constraints/locking/conditional updates based on business invariants.

Isolation is a contract between concurrent transactions enforced by the database infrastructure. Knowing level names is the starting point; persistence-layer correctness must be proven against the actual read/write schedules, engine, and transaction boundaries your application uses.