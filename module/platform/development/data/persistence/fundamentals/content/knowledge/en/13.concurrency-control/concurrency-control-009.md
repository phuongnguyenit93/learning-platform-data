# Standardizing Access Order to Reduce Deadlock Risk

When multiple transactions modify data concurrently, the database typically uses locks to prevent conflicting operations from corrupting consistency. Sometimes two transactions can both still run, yet each waits on a resource held by the other. This situation is called a **deadlock**: transactions form a wait cycle, and neither can make progress without intervention from the DBMS.

A key preventive measure is establishing a **consistent lock acquisition order** across all write paths. For example, when transferring funds between two accounts, always lock the smaller account ID first and the larger account ID second, regardless of transfer direction. If every transaction follows that order, they cannot form a wait cycle *from those two account locks alone*. This technique does not eliminate every form of deadlock, because implicit locks, constraints, multiple resource types, and other access paths still exist.

This lesson belongs to the **Concurrency Control** chapter of **DATA_PERSISTENCE_FUNDAMENTALS** and focuses on why lock ordering matters, how to design shared rules, how to apply them in Java's persistence layer, and how to verify effectiveness on a real database. The goal is to **reduce deadlock probability, preserve business correctness, and handle deadlocks safely when they still occur**.

## 1. Why Do Deadlocks Appear?

Suppose there are two accounts `10` and `20`. Each transaction needs to lock both accounts to update balances:

```text
Transaction T1                       Transaction T2
---------------                      ---------------
Lock account 10                      Lock account 20
Request lock on account 20           Request lock on account 10
     |                                      |
     +---- wait for T2 to release 20        |
                 |                          |
                 +------ T2 waits for T1 to release 10 --+

T1 holds 10, waits for 20.
T2 holds 20, waits for 10.
=> A wait cycle exists: T1 -> T2 -> T1.
```

This is a **wait cycle**, not merely a slow query. If T2 simply waits for T1 to release a lock while T1 does not wait on T2, that is normal *blocking*; T1 can finish and T2 proceeds. A deadlock requires a cycle in the resource wait-for graph.

Many DBMSs such as PostgreSQL, MySQL/InnoDB, and SQL Server include a deadlock detector that picks one transaction as a victim. The aborted transaction is canceled or forced to roll back so others can continue. Consequently, deadlocks typically manifest as **a transaction error** rather than two requests hanging forever.

Several conditions commonly contribute to deadlocks:

- Transactions simultaneously require **multiple locks** or multiple resources.
- Each transaction **holds at least one lock while requesting another**.
- Lock acquisition order differs across execution flows.
- Locks are not released immediately and can form a wait cycle.

Deadlocks can occur even at the `READ COMMITTED` isolation level. Lowering the isolation level does not replace access-order design and does not guarantee deadlocks will disappear.

## 2. How Does a Global Ordering Rule Break Wait Cycles?

Define a **total order** over all resources a group of transactions might require. For transactions locking only rows in the `accounts` table, a simple rule is:

> Always acquire account locks in ascending `account_id` order, regardless of which account is the source or target.

For example:

| Business Request | Contention-Prone Lock Order | Standardized Lock Order |
| --- | --- | --- |
| Transfer from account 10 to 20 | Lock source 10 → target 20 | Lock 10 → 20 |
| Transfer from account 20 to 10 | Lock source 20 → target 10 | **Lock 10 → 20** |
| Update three accounts 20, 5, 10 | Lock in input data order | Lock **5 → 10 → 20** |
| Update the same account | Could try acquiring twice or repeat work | Operate on **one row**; validate business rules accordingly |

Why does this rule help? For a lock set where **all transactions request locks only in ascending order**, a transaction holding lock `10` and waiting on `20` cannot face another transaction holding `20` and reaching back for `10`. A wait cycle caused solely by those locks cannot form. This argument holds when the rule is obeyed for **all** relevant locks.

When multiple resource types exist, an order can be built in two parts:

1. **Resource-type order:** for instance, `Account` before `Inventory` before `Order` if consistent across the entire workflow.
2. **Order within the same type:** lock rows in ascending key order, with a deterministic tie-breaking rule when needed.

The rule must be uniform across repositories, background jobs, APIs, batches, and any other operations touching the same data. If even one write path acquires locks in reverse order, the cycle-prevention guarantee no longer holds.

### Why Not Just Put `ORDER BY` in an `UPDATE`?

An `UPDATE` with `WHERE account_id IN (10, 20)` does not promise the DBMS will acquire locks in ascending order. Execution plans, index order, row-scan order, and statement structure can dictate the actual order. Many DBMSs do not even allow `ORDER BY` directly in `UPDATE` with uniform syntax.

Even when writing `SELECT ... ORDER BY account_id FOR UPDATE`, inspect your DBMS's specification and plan before treating it as a lock-ordering contract; how sorting interacts with row locking depends on the DB and query. For small lock sets, the easiest approach to verify is **sorting the ID list in the application, then acquiring each row lock in exact order via separate statements**.

## 3. PostgreSQL Experiment: Creating a Two-Session Deadlock

Example using PostgreSQL and a dedicated table in a test database:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance    NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (10, 1000.00), (20, 1000.00);
```

Open **two separate connection sessions** (A and B), disable step-by-step auto-commit by opening explicit transactions, and follow this schedule:

| Step | Session A | Session B |
| --- | --- | --- |
| 1 | `BEGIN;` | |
| 2 | `SELECT account_id FROM accounts WHERE account_id = 10 FOR UPDATE;` → holds lock on row 10 | |
| 3 | | `BEGIN;` |
| 4 | | `SELECT account_id FROM accounts WHERE account_id = 20 FOR UPDATE;` → holds lock on row 20 |
| 5 | `SELECT account_id FROM accounts WHERE account_id = 20 FOR UPDATE;` → **waits** | |
| 6 | | `SELECT account_id FROM accounts WHERE account_id = 10 FOR UPDATE;` → creates **wait cycle** |

Upon detecting the wait cycle, PostgreSQL aborts one of the two transactions with `deadlock detected`, SQLSTATE `40P01`. You cannot guarantee whether Session A or B always receives the error: it depends on detection timing and execution schedule. The failed transaction requires `ROLLBACK`; the surviving transaction can proceed and then `COMMIT` or `ROLLBACK` per your test goal.

Because step 5 blocks, **do not send both command sequences back-to-back on a single session** expecting to reproduce a deadlock. You must run two active connections concurrently with interleaved steps. After the test, verify no open transactions or unintended locks remain.

This demonstrates **row-level locks** requested by `FOR UPDATE`. In practice, deadlocks can also involve index locks, foreign-key validation locks, unique index updates, range locks, table locks, or internal DB mechanisms.

## 4. Reversing the Order: Transactions Wait Without Forming a Cycle on These Two Rows

Keep the `accounts` table and align both flows to the same rule:

```sql
BEGIN;

-- Regardless of transfer direction, always lock the smaller ID first.
SELECT account_id FROM accounts WHERE account_id = 10 FOR UPDATE;
SELECT account_id FROM accounts WHERE account_id = 20 FOR UPDATE;

-- After holding both locks, execute business logic.
-- COMMIT or ROLLBACK when finished.
COMMIT;
```

If A holds the lock on row 10, B must wait immediately on its first lock request. B has not yet acquired row 20, so A can still lock 20, finish its work, and commit. Then B acquires locks in order 10 → 20 and proceeds.

This demonstrates the benefit of consistent ordering **for these specific two rows**. It does not mean all lock contention vanishes: waiting still happens, and a system with many resources or implicit locks can still encounter deadlocks elsewhere.

## 5. Applying in Java/JDBC: Transferring Funds with Proper Lock Ordering

In a Java system, the service can own the transaction and enforce access order right at the persistence boundary. The example below:

- Transfers a positive amount from a source account to a different target account.
- Locks **both accounts in ascending ID order** before checking/updating balances.
- Conditionally debits to prevent negative balances and credits in **the same transaction**.
- If PostgreSQL detects a deadlock (`40P01`), rolls back and retries **the entire transaction** up to a bounded attempt limit.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class AccountTransferService {
    private static final int MAX_ATTEMPTS = 3;
    private final DataSource dataSource;

    public AccountTransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long sourceId, long targetId, BigDecimal amount)
            throws SQLException {
        if (sourceId == targetId) {
            throw new IllegalArgumentException("Both accounts must differ");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        long firstId = Math.min(sourceId, targetId);
        long secondId = Math.max(sourceId, targetId);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (Connection connection = dataSource.getConnection()) {
                connection.setAutoCommit(false);
                try {
                    // Lock order is independent of transfer direction.
                    lockAccount(connection, firstId);
                    lockAccount(connection, secondId);

                    debit(connection, sourceId, amount);
                    credit(connection, targetId, amount);

                    connection.commit();
                    return;
                } catch (SQLException | RuntimeException failure) {
                    boolean rollbackSucceeded = false;
                    try {
                        connection.rollback();
                        rollbackSucceeded = true;
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }

                    // PostgreSQL SQLSTATE 40P01: deadlock; only retry
                    // after rollback has succeeded.
                    if (rollbackSucceeded
                            && failure instanceof SQLException sqlError
                            && "40P01".equals(sqlError.getSQLState())
                            && attempt < MAX_ATTEMPTS) {
                        continue;
                    }
                    throw failure;
                }
            }
        }
        throw new IllegalStateException("Exceeded maximum transaction attempts");
    }

    private static void lockAccount(Connection connection, long id)
            throws SQLException {
        String sql = "SELECT account_id FROM accounts " +
                     "WHERE account_id = ? FOR UPDATE";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                        "Account does not exist: " + id);
                }
            }
        }
    }

    private static void debit(Connection connection, long sourceId,
                              BigDecimal amount) throws SQLException {
        String sql = """
            UPDATE accounts
            SET balance = balance - ?
            WHERE account_id = ? AND balance >= ?
            """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, sourceId);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException("Insufficient balance");
            }
        }
    }

    private static void credit(Connection connection, long targetId,
                               BigDecimal amount) throws SQLException {
        String sql = """
            UPDATE accounts
            SET balance = balance + ?
            WHERE account_id = ?
            """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, targetId);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException("Target account not found");
            }
        }
    }
}
```

This sample targets Java 17+ (text blocks and pattern matching for `instanceof`), PostgreSQL, and the schema above. Key points to observe:

1. **Lock by primary key:** each `lockAccount` call requests a lock on exactly one row. Making two calls in ID order keeps lock boundaries explicit; `account_id` has a primary key for fast lookup.
2. **Validate business rules after locking:** the source may have had enough balance on an earlier read yet lack funds when its turn arrives. `UPDATE ... WHERE balance >= ?` still guards non-negative balance within the same transaction. Balances and updated row counts must be checked properly.
3. **Atomicity:** if debiting succeeds and crediting fails, the transaction rolls back and both changes are reverted. `commit()` runs only when every step succeeds.
4. **Retry the entire transaction:** a deadlock can occur while locking or while updating. Every retry must open a fresh transaction and rerun checks and updates; never repeat only the failing SQL statement on the broken transaction.
5. **Bound retryable errors:** the example checks only PostgreSQL code `40P01` and retries only after rollback succeeds. Business errors (insufficient funds, missing account), other constraint errors, or lost connections need separate policies.
6. **Ownership scope:** the service explicitly opens the connection and decides commit/rollback. If transactions are managed by Spring or a caller layer, repositories must join that transaction without changing `autoCommit` or calling `commit` themselves.

To keep the illustration concise, the code omits user authentication, transfer limits, currency handling, monetary rounding rules, ledger entries, idempotency request keys, and retry backoff. Real financial systems must enforce all those invariants. In particular, if the connection drops right after sending `COMMIT`, the app may **not know for sure** whether the transaction succeeded; never automatically transfer funds again solely on a connection error.

## 6. Multiple Tables or Implicit Locks Not Directly Visible

ID-based lock ordering solves only the locks we explicitly account for. In practice, a SQL statement may acquire extra locks from:

- **Foreign keys:** writing a child table may verify and/or lock related rows in a parent table. Two flows updating parent/child in opposite orders can form a wait cycle.
- **Unique indexes:** two transactions writing unique-constrained values may wait on the transaction holding the related index entry.
- **Triggers, cascades, stored procedures:** a statement appearing to touch one table may update several others behind the scenes.
- **Range queries:** InnoDB gap/next-key locks or other DBs' range locks can widen the locked region beyond the ID list visible in application code.
- **Multiple entity groups:** a payment API locking `Account → Order` while a reconciliation job locks `Order → Account` can still deadlock even if each group sorts its own IDs ascending.

Therefore, ordering design often must span **the entire write interaction sequence**, including steps hidden behind ORMs, cascades, and triggers. A shared decision table helps:

| Business Flow | Resources to Modify | Standardized Order |
| --- | --- | --- |
| Fund transfer | Multiple `Account` rows | `Account` ascending by `account_id` |
| Confirm order, debit funds | `Account` and `Order` | `Account` first, then `Order` by ID |
| Refund order | `Order` and `Account` | **Also `Account` first**, then `Order` |
| Batch update job | Multiple `Account` rows | Deduplicate IDs, sort ascending, lock sequentially |

The order in this table is **one example convention**; inspect actual constraints and operations in your app before standardizing. Never change ordering in just one endpoint and assume deadlocks are gone.

### Should You Pre-Lock All Data?

Pre-locking a small, known set of rows clarifies rules, yet **holding more locks for longer** can increase waits, cut throughput, or cause starvation. Never open a transaction and then make network calls, send emails, wait for users, or run heavy CPU tasks while holding locks.

When a problem updates only **one row**, a conditional atomic statement like `UPDATE accounts SET balance = balance - ? WHERE account_id = ? AND balance >= ?` can be simpler than pre-locking. With multiple rows, balance correctness, contention, and lock order; avoid adding extra locking steps without good reason.

## 7. Fixed Order Does Not Replace Other Deadlock Measures

| Measure | When Useful | Limitations |
| --- | --- | --- |
| Standardized lock order | Multiple transactions need the same set of resource types | Every write path must comply; implicit locks can still form other cycles |
| Short transactions, minimal resources | Reduces lock hold duration | Does not stop wait cycles if two flows acquire locks in reverse order |
| Indexes matching `WHERE` | Avoids scanning and locking extra records in some engines | Plans/locks depend on the DB; indexes also add write overhead |
| Bounded retries | Handles rare residual deadlocks | Does not fix root causes; can repeat external side effects without idempotency |
| Lock timeout | Limits request wait duration | Timeout does not prove a deadlock; does not fix lock ordering |
| `NOWAIT` or `SKIP LOCKED` | Queued tasks willing to fail fast or skip locked work | Can alter business semantics; unsuitable for arbitrary money transfers |

**Deadlocks differ from serialization failures.** Depending on the DBMS, deadlocks and isolation conflicts carry distinct error codes; both may call for retrying the entire transaction, yet should not be lumped into an unclassified catch-all. For example:

| DBMS | Common Deadlock Signal |
| --- | --- |
| PostgreSQL | SQLSTATE `40P01` (`deadlock_detected`) |
| MySQL/InnoDB | Error `1213`, SQLSTATE often `40001` |
| SQL Server | Error `1205` (*deadlock victim*) |
| Oracle Database | `ORA-00060` (*deadlock detected*) |

Rely on **your actual DB/driver error codes**, while checking whether the transaction remains valid and at what scope rollback is required. A lock wait timeout, deadlock, and dropped connection can require three distinct recovery paths.

## 8. Diagnosing Deadlocks Instead of Simply Increasing Retries

When `deadlock detected` errors spike, identify **which transactions held and requested which locks**, along with the SQL statements forming the cycle.

A practical investigation workflow:

1. **Collect errors:** error code, transaction/request ID, operation type, timestamp, and retry count; avoid exposing balances or sensitive payloads in logs.
2. **Read DB cycle diagnostics:** in PostgreSQL inspect deadlock logs when configured appropriately; SQL Server provides deadlock graphs; InnoDB exposes deadlock diagnostics.
3. **Trace actual lock order:** reconstruct SQL statements within each transaction, including ORM/trigger/foreign-key operations.
4. **Compare against convention:** did any flow lock `Order` before `Account`, or lock two IDs in raw input order?
5. **Fix the access path:** standardize ordering, shorten transactions, or tune queries/indexes once the bottleneck is known.
6. **Test with two sessions and monitor:** reproduce the faulty interleaved schedule, apply the fix, and verify business outcomes, wait durations, and error rates.

In PostgreSQL, to **inspect sessions currently waiting on locks**, you can run:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
```

This output reports waiting PIDs and blocking PIDs at the instant observed; it does not replace logged records of resolved deadlocks. For brief deadlocks, by the time a monitoring query runs, the victim may already have been aborted. Detection latency, error metrics, and server logs help explain what happened. Permissions and log configuration also govern how much detail is visible.

For observability, track **deadlocks per 1,000 transactions**, retry success rate, p95/p99 latency, lock wait times, transaction duration, and affected row counts. If deadlocks drop while wait times spike or throughput falls, re-evaluate lock granularity.

## 9. Practice Exercises

### Exercise 1: Identifying a Wait Cycle

Three transactions run concurrently:

```text
T1: holds lock A, waits for lock B
T2: holds lock B, waits for lock C
T3: holds lock C, waits for lock A
```

**Question:** Is there a deadlock? If a global rule `A → B → C` is established, may T3 acquire C before A?

**Answer:** Yes, there is a cycle `T1 → T2 → T3 → T1`. Under the global rule, a transaction needing both A and C must request A before C; T3 must not acquire C before A. All related transactions must apply the same rule.

### Exercise 2: Finding the Bug in a Transfer

```java
// Two concurrent calls: transfer(10, 20) and transfer(20, 10)
lockAccount(connection, sourceId);
lockAccount(connection, targetId);
```

**Question:** What is the bug and how do you fix it?  
**Answer:** Both calls acquire locks in opposite orders. Compute `firstId = Math.min(sourceId, targetId)` and `secondId = Math.max(sourceId, targetId)`, then lock `firstId` before `secondId` within the same transaction.

### Exercise 3: Extending to Two Tables

API A confirms an order: locks `Account 10` then `Order 50`. API B refunds an order: locks `Order 50` then `Account 10`.

**Question:** Is sorting IDs within each table sufficient?  
**Answer:** No. Both APIs still invert **resource-type order**. You must enforce one cross-table order, such as `Account` before `Order`, and verify ORM, foreign-key, and trigger behavior.

### Exercise 4: Retry Strategy

A transaction hits PostgreSQL error `40P01` after sending an email to the customer but before committing.

**Question:** Can you directly retry the entire method?  
**Answer:** Unsafe, because the already-sent email is not rolled back and risks duplicate delivery. Use an outbox/idempotency design or send notifications only after commit is confirmed.

### Implementation Checklist

- Have you listed all tables, rows, and **implicit locks** the business flow may touch?
- Do all write paths obey the same **resource type first, ID within type second** rule?
- Is lock acquisition order enforced by actual execution calls, rather than assumptions about `UPDATE` or the query planner?
- Are transactions short enough and holding minimal locks? Is any non-DB I/O occurring while holding locks?
- On deadlock, does the app roll back, classify the error, retry boundedly in a fresh transaction, and avoid repeating side effects?
- Have you used a two-session schedule to verify zero lost data, preserved invariants, and measured latency impact?

**Conclusion:** Standardizing access order establishes a simple rule verifiable through code review and concurrency tests. It is especially effective when multiple transactions lock overlapping row sets, though its guarantee relies on every write path obeying the rule and understanding what locks the DB actually acquires. Good design combines **consistent lock ordering, short transactions, atomic operations, and controlled retries**.
