# READ COMMITTED and the Consistency Scope of Each Read

`READ COMMITTED` is a common isolation level in relational database management systems. Its name expresses an important guarantee: an ordinary read operation only observes data committed before the time of the read according to the database's snapshot rules. However, that **does not mean the entire transaction sees a single fixed data state**.

In PostgreSQL, `READ COMMITTED` takes a new snapshot for **each statement**. Therefore, two `SELECT` statements within the same transaction can see two different committed states if another transaction commits in between. This is essential to understand when writing reports, reading across multiple tables, checking a condition before updating, or aggregating data across multiple queries.

This lesson covers the consistency scope of each read under `READ COMMITTED`, observable execution schedules, interactions with write statements and locks, examples in PostgreSQL, JDBC, and Spring, as well as cases that require stronger isolation levels or protection mechanisms.

## 1. What Does `READ COMMITTED` Guarantee?

A transaction running at `READ COMMITTED` is not allowed to read uncommitted changes of another transaction under normal behavior. When a read statement begins, the database determines which data versions the statement is permitted to see. Changes committed before that snapshot can be seen; changes committed afterwards usually appear only in the snapshot of subsequent statements.

For example, an accounts table has balances:

| Account | Initial Balance |
|---|---:|
| A | 600 |
| B | 400 |

Transaction T1 transfers 100 from A to B:

```sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE account
SET balance = balance + 100
WHERE account_id = 'B';

COMMIT;
```

Transaction T2 reads data at `READ COMMITTED`:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account
WHERE account_id = 'A';

SELECT balance
FROM account
WHERE account_id = 'B';

COMMIT;
```

If T1 commits between T2's two SELECT statements, PostgreSQL can return:

```text
SELECT A -> 600   (before T1's commit)
SELECT B -> 500   (after T1's commit)
```

Each SELECT statement reads only committed data, yet the sum 600 + 500 = 1,100 does not reflect any consistent committed state of the two accounts. This is an example of **read skew**.

### Consistency Scope Is One Statement

In PostgreSQL, an accurate mental model is:

```text
Transaction T2 (READ COMMITTED)
  |
  +-- SELECT A  -> Snapshot S1
  |
  +-- SELECT B  -> Snapshot S2
  |
  +-- SELECT C  -> Snapshot S3

S1, S2, S3 may differ if another transaction commits between statements.
```

Each read statement has its own consistent view with respect to other transactions. T2's entire sequence of statements is not guaranteed to share a single snapshot.

**Do not interpret `READ COMMITTED` as "all reads in a transaction are mutually consistent."** It is a statement-scoped consistency guarantee in PostgreSQL's implementation.

## 2. Statement-Level Snapshots in PostgreSQL

PostgreSQL uses MVCC (*Multi-Version Concurrency Control*) to manage multiple logical versions of a row. Instead of forcing every read to block every write, the DBMS allows queries to read versions matching their snapshot.

At `READ COMMITTED`, the snapshot of an ordinary statement is established when the statement begins execution. It determines which transactions had committed at that point and which versions are visible.

Illustration:

```text
Time            T1: update A and B         T2: READ COMMITTED report
    |
    |                                      BEGIN
    |                                      SELECT A
    |                                      Snapshot S1 -> A = 600
    |
    |           UPDATE A = 500
    |           UPDATE B = 500
    |           COMMIT
    |
    |                                      SELECT B
    |                                      Snapshot S2 -> B = 500
    |                                      COMMIT
    v
```

Snapshot S1 is established before T1 commits, whereas S2 is established after T1 commits. T2 therefore sees two different versions across the two statements.

### A Snapshot Is Not a Physical Copy of the Entire Database

A snapshot is a rule determining which versions are visible, not a full copy of the database created every time SELECT runs. MVCC organizes metadata and row versions so queries can apply visibility rules. Storage layout, old version cleanup, and transaction ID management are internal to PostgreSQL's implementation.

A read snapshot typically has these properties:

- Changes from other transactions uncommitted at the time of the snapshot are not visible.
- Transactions committed before the snapshot can be visible.
- Transactions committed after the snapshot are excluded from the currently running statement's view.
- A transaction sees its own changes according to the DBMS's visibility rules, including changes just made earlier in that same transaction.

The last point is crucial: a snapshot stable against other transactions does not prevent a transaction from reading its own writes.

## 3. Two-Connection Experiment: Each SELECT Can See New Commits

We use PostgreSQL to observe this directly. Open two independent connections, named A and B.

Prepare the table and data:

```sql
CREATE TABLE account (
    account_id TEXT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO account (account_id, balance)
VALUES ('A', 600.00), ('B', 400.00);
```

**Connection B — start a read transaction:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account
WHERE account_id = 'A';
-- Result: 600.00
```

Keep transaction B open. **Connection A — transfer funds and commit:**

```sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 'A';

UPDATE account
SET balance = balance + 100
WHERE account_id = 'B';

COMMIT;
```

Return to **connection B** and run the next query:

```sql
SELECT balance
FROM account
WHERE account_id = 'B';
-- Result: 500.00

COMMIT;
```

B reads A = 600 before T1 commits and B = 500 after T1 commits. Each SELECT reads committed data according to its respective snapshot, but combining the two values produces an inconsistent total.

If you need the total balance from a single-statement snapshot, run:

```sql
SELECT SUM(balance) AS total_balance
FROM account;
-- 1000.00
```

An ordinary SELECT in PostgreSQL `READ COMMITTED` uses the same snapshot for all rows it reads in that statement. Thus, the SUM observes either the state before or the state after the transfer transaction depending on when the snapshot started, never half-old and half-new from an atomically committed transfer transaction.

## 4. Dirty Reads Are Prevented, but Non-Repeatable Reads Can Still Occur

`READ COMMITTED` eliminates dirty reads in PostgreSQL's behavior: a transaction does not read uncommitted changes from another transaction. However, it does not prevent re-reads from seeing newer data.

### Dirty Read: Uncommitted Data Is Not Visible

```text
Initial value of A: 600

T1: BEGIN
T1: UPDATE A = 500         (uncommitted)
T2: BEGIN
T2: SELECT A               -> still sees 600 in PostgreSQL
T1: ROLLBACK
T2: COMMIT
```

T2 does not see 500 because that change is uncommitted. When T1 rolls back, no other transaction observed the temporary value 500 via an ordinary dirty read.

### Non-Repeatable Read: The Same Row Returns Different Values

```text
T2: BEGIN READ COMMITTED
T2: SELECT A -> 600

T1: UPDATE A = 500
T1: COMMIT

T2: SELECT A -> 500
T2: COMMIT
```

Two reads of the same row A in T2 can return two values. The second read uses a new snapshot and sees T1's commit. This is a **non-repeatable read**.

### Phantom Read: The Set of Rows Matching a Condition Can Change

```text
T2: BEGIN READ COMMITTED
T2: SELECT COUNT(*) FROM booking WHERE status = 'ACTIVE';
    -> 3

T1: INSERT new booking with status = 'ACTIVE'
T1: COMMIT

T2: SELECT COUNT(*) FROM booking WHERE status = 'ACTIVE';
    -> 4

T2: COMMIT
```

T2's second query can see a newly committed row. This is a phantom read in the execution schedule.

| Phenomenon | PostgreSQL `READ COMMITTED` |
|---|---|
| Dirty read | Prevented |
| Non-repeatable read | Can occur |
| Phantom read | Can occur between queries |
| Read skew across multiple SELECTs | Can occur |
| Write skew across multiple rows | Can occur |

These phenomena are related but not identical. A single SELECT has its own snapshot; the next SELECT gets a new snapshot. Changes between snapshots are the source of differing read results.

## 5. Is a Single SELECT Statement Internally Consistent?

In PostgreSQL `READ COMMITTED`, all parts of a single ordinary read statement share the statement's snapshot. This matters for JOINs, aggregates, and subqueries: multiple tables read in the same SELECT can observe a single consistent committed state at that snapshot.

Example:

```sql
SELECT
    a.account_id,
    a.balance,
    g.group_name
FROM account a
JOIN account_group g
    ON g.group_id = a.group_id
WHERE a.account_id IN ('A', 'B');
```

If another transaction updates account and group and commits while the SELECT is running, the ordinary SELECT continues reading from its snapshot rather than switching snapshots mid-scan across rows.

Similarly, an aggregation:

```sql
SELECT
    COUNT(*) AS active_count,
    SUM(amount) AS active_amount
FROM payment
WHERE status = 'SETTLED';
```

Rows and values computed in the same SELECT rely on the statement snapshot. That prevents half of a calculation from coming from an earlier snapshot and the other half from a later one.

### Yet One Statement Cannot Fix Broken Query Logic

For instance, joining two one-to-many tables can multiply rows and cause sums to be double-counted. A consistent snapshot does not automatically fix fan-out errors.

```sql
SELECT
    c.customer_id,
    SUM(p.amount) AS payment_total,
    SUM(r.amount) AS refund_total
FROM customer c
LEFT JOIN payment p ON p.customer_id = c.customer_id
LEFT JOIN refund r ON r.customer_id = c.customer_id
GROUP BY c.customer_id;
```

If a customer has multiple payments and multiple refunds, the JOIN can produce a Cartesian product of payment and refund rows, inflating both sums. You must design the aggregation properly (for example, aggregating each table first and then joining the results) to ensure the calculation formula is correct.

Snapshots answer the question **which data versions are visible**. They do not guarantee that a SQL query expresses the right business calculation.

## 6. When Do Multiple Statements Need the Same Snapshot?

Many applications intentionally use multiple separate queries to read data:

- Reporting account totals by group.
- Reading customer details, then reading balances and related transactions.
- Building a dashboard from separately queried metrics.
- Checking conditions before updating data.
- Reconciling order counts with payment and refund totals.

If those queries must describe the same point in time, `READ COMMITTED` in PostgreSQL is not sufficient to guarantee it. Consider the following options.

### Option 1: Combine Data Into One Statement

If all required data can be queried in a single SQL statement, a statement-level snapshot can meet the requirement.

```sql
SELECT
    account_group.group_id,
    SUM(account.balance) AS total_balance
FROM account
JOIN account_group
    ON account.group_id = account_group.group_id
GROUP BY account_group.group_id;
```

The advantage is avoiding long-running read transactions. However, the query may become hard to maintain and require tuning; not every report should be forced into one massive SQL query.

### Option 2: Use REPEATABLE READ

If you need multiple SELECTs on the same snapshot in PostgreSQL, use `REPEATABLE READ`:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM account
WHERE account_id = 'A';

SELECT balance
FROM account
WHERE account_id = 'B';

SELECT SUM(balance)
FROM account;

COMMIT;
```

A transaction-level snapshot is established at the first query that needs a snapshot. Subsequent read queries continue using that snapshot with respect to changes from other transactions. This ensures reports see a consistent view across multiple statements.

### Option 3: Use SERIALIZABLE When Read Results Drive Writes

If queries are not just for reporting but also determine data writes, a stable snapshot may still be insufficient. For example, two transactions both read the total number of on-call doctors and then update two different rows, violating the rule that at least one doctor remains on call. This is write skew.

`SERIALIZABLE` provides a stronger guarantee: successfully committed transactions have an effect equivalent to some serial execution order. The database may abort a transaction when it detects non-serializable interleaving; the application must retry the entire transaction when appropriate.

### Options Table

| Need | Approach |
|---|---|
| A single read/aggregate needing one snapshot | Single SELECT statement |
| Multiple SELECTs needing the same data state | REPEATABLE READ (PostgreSQL) |
| Read-then-write under a multi-row invariant | Serializable, constraints, or an appropriate locking protocol |
| Single-row update based on a simple condition | Atomic UPDATE with condition in WHERE |
| Distributed reporting across multiple databases/services | Watermarks, coordinated snapshots/versions, or explicitly defined eventual consistency |

## 7. UPDATE Under READ COMMITTED: How Are Conditions Re-Evaluated?

`READ COMMITTED` does not affect only SELECT. In PostgreSQL, when an UPDATE statement encounters a row already updated and committed by another transaction, it may have to wait. After the other transaction finishes, PostgreSQL can apply the operation to the new row version and re-evaluate the WHERE condition to determine whether the row still qualifies.

For example, two people try to buy the last ticket:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'TICKET-01'
  AND quantity > 0
RETURNING quantity;
```

Suppose the initial quantity is 1. Two transactions concurrently run the same statement:

1. T1 acquires the row lock and updates quantity to 0.
2. T2 wants to update the same row, so it must wait.
3. T1 commits.
4. T2 resumes and PostgreSQL re-evaluates the condition against the updated row version.
5. The condition `quantity > 0` is no longer true, so T2 does not update the row.

This atomic UPDATE protects the non-negative quantity condition much better than reading into the application and writing back a computed old value. The application must check the updated row count: no returned row means either no matching ticket exists or it is sold out.

However, this behavior must be understood accurately:

- The example above is specific to PostgreSQL `READ COMMITTED` semantics.
- It protects updating the same row and the WHERE condition tied to that row.
- It does not automatically protect invariants spanning multiple rows or the entire result set of a predicate.
- Using an atomic UPDATE does not replace analyzing the overall business transaction.

## 8. SELECT FOR UPDATE and Lock Scope

One way to protect a read-then-update operation is to lock the row before deciding:

```sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 'A'
FOR UPDATE;

-- Validate and perform business logic based on the locked row.

UPDATE account
SET balance = balance - 100
WHERE account_id = 'A';

COMMIT;
```

In PostgreSQL, `SELECT ... FOR UPDATE` locks the selected rows so other transactions cannot concurrently update or acquire conflicting locks on them until the transaction finishes. Another transaction trying to update the same row may have to wait.

However, the lock scope must be understood precisely:

- Locking selected rows protects those rows from conflicting concurrent writes.
- By default, it does not lock non-existent rows that might match a condition in the future.
- Locking A and B in two separate queries does not guarantee a consistent report if the transaction read A before acquiring the lock on B and state changed in between.
- Locking multiple rows in a consistent order reduces deadlock risk.
- Locking reads have specific rules when encountering rows currently being updated; check PostgreSQL documentation and your exact business goal.

If the goal is read-only reporting, a transaction-level snapshot is usually more natural than row locking. If the goal is protecting a write decision, the lock must reside in the same transaction as the check and the update.

## 9. JDBC: Multiple SELECTs in the Same Transaction

JDBC typically starts in autocommit mode. When `autoCommit=true`, each standalone SQL statement executes as its own transaction under normal usage. To make a sequence of queries belong to the same transaction, disable autocommit.

The following example intentionally uses `READ COMMITTED` to illustrate per-SELECT snapshot scope in PostgreSQL:

```java
public AccountSummary readSummary(
        DataSource dataSource,
        String accountA,
        String accountB) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);

        try {
            BigDecimal balanceA = readBalance(connection, accountA);
            BigDecimal balanceB = readBalance(connection, accountB);

            AccountSummary summary = new AccountSummary(
                    balanceA,
                    balanceB,
                    balanceA.add(balanceB)
            );

            connection.commit();
            return summary;
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
            throw ex;
        }
    }
}

private BigDecimal readBalance(Connection connection, String accountId)
        throws SQLException {

    String sql = """
        SELECT balance
        FROM account
        WHERE account_id = ?
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Account not found");
            }
            return result.getBigDecimal("balance");
        }
    }
}
```

In PostgreSQL, the two calls to `readBalance` are two separate SELECT statements. If another transaction commits between them, the method can produce an AccountSummary combining `balanceA` and `balanceB` from two different snapshots.

If you want both reads to share the same snapshot, set the isolation level to:

```java
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);
```

For simply reading two values to compute a sum, you can also run a single SELECT statement with an appropriate condition so both values are read in the same statement snapshot.

### A Note on JDBC

`Connection.TRANSACTION_READ_COMMITTED` is a JDBC constant requesting the driver/database to use the corresponding level. Each DBMS can have different implementation semantics within its supported behavior. Always verify the actual driver and database in use; do not generalize PostgreSQL behavior from the JDBC constant name to all engines.

## 10. Spring @Transactional and READ COMMITTED

Spring lets you declare isolation on a transaction boundary:

```java
@Service
public class AccountSummaryService {

    private final AccountRepository repository;

    public AccountSummaryService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(
        readOnly = true,
        isolation = Isolation.READ_COMMITTED
    )
    public AccountSummary load(String accountA, String accountB) {
        BigDecimal balanceA = repository.findBalance(accountA)
            .orElseThrow();

        BigDecimal balanceB = repository.findBalance(accountB)
            .orElseThrow();

        return new AccountSummary(
            balanceA,
            balanceB,
            balanceA.add(balanceB)
        );
    }
}
```

In PostgreSQL, the two repository queries execute within the same transaction, yet each ordinary read statement still has its own snapshot. Therefore, `@Transactional` does not automatically turn READ COMMITTED into a transaction-level snapshot.

Points to remember:

- `readOnly = true` expresses read-only intent and can help the framework/driver optimize. It does not replace the isolation level.
- `isolation = Isolation.READ_COMMITTED` sets the isolation level for a new physical transaction managed by the transaction manager.
- If the method joins an existing transaction, the outer transaction may dictate the actual isolation level.
- If you want a stable snapshot across multiple statements in PostgreSQL, consider `Isolation.REPEATABLE_READ` on the appropriate new transaction boundary.
- If reading and then updating a cross-row invariant, consider Serializable or an appropriate locking/constraint protocol.

An annotation on a method is not sole proof that the database enforces the intended isolation level; you must understand propagation, the transaction manager, the connection pool, and the database.

## 11. READ COMMITTED and Multi-Table Reporting

A report often combines multiple queries:

```text
Query 1: count of paid orders
Query 2: total amount collected
Query 3: total amount refunded
Query 4: count of completed orders
Query 5: compute net revenue
```

If each SELECT runs at PostgreSQL READ COMMITTED, each may use its own snapshot. Another transaction can complete an order or record a refund between queries. The report will combine metrics from different points in time.

Example:

| Time | Event | Paid Orders | Refund |
|---|---|---:|---:|
| t1 | Report reads order count | 10 | Not read yet |
| t2 | Another transaction completes an order and writes a refund | 11 | 100 |
| t3 | Report reads refund | 11? / new value | 100 |

Static report metrics may not align to the same data timestamp. This is not necessarily a bug if a dashboard tolerates approximate freshness. However, for reconciliation, financial, or audit reports, a single snapshot timestamp must be clearly defined.

Options:

1. A single aggregate SELECT statement if the data model and query allow it.
2. A REPEATABLE READ transaction so multiple queries share the same snapshot.
3. A finalized reporting snapshot or versioned/timestamped summary table if the report must be reproducible later.
4. If the results also drive update decisions, evaluate constraints and write conflicts additionally; a read snapshot may not be enough.

## 12. READ COMMITTED Does Not Simply Mean "Latest Data"

The phrase "READ COMMITTED always returns the latest data" can be misleading.

A SELECT statement sees only transactions committed before the statement's snapshot. If another transaction commits immediately after the snapshot is established, the running SELECT does not necessarily switch results mid-execution to pick up that commit. Thus, it reflects committed data at a specific statement viewpoint, not a stream of values changing row by row.

Example:

```text
10:00:00.000  T2 starts SELECT, snapshot S is established
10:00:00.010  T1 commits balance = 500
10:00:00.020  T2 continues scanning remaining rows
10:00:00.100  T2 finishes SELECT
```

T2's result follows snapshot S and does not necessarily reflect the commit at 10:00:00.010. T2's next SELECT can receive a new snapshot and see balance = 500.

This is a sensible trade-off: the database does not force a scanning statement to change its view mid-execution, while subsequent statements can still observe updated data.

## 13. Transaction Duration and Operational Impact

A READ COMMITTED transaction does not need to hold the same snapshot across the entire transaction lifetime, since each read statement can take a new snapshot. That does not mean keeping transactions open for a long time is free.

Long-running transactions can still:

- Hold locks acquired by write statements or locking reads.
- Hold a connection from the pool and occupy a connection slot.
- Increase wait times for other transactions.
- Complicate session state management and timeouts.
- Make application logic confusing because multiple statements share a transaction boundary while read snapshots shift.

In PostgreSQL, a transaction sitting idle-in-transaction can still retain acquired locks and associated resources. Keep transactions short; do not wait for user input or call external APIs while a transaction is open.

For ordinary read-only READ COMMITTED transactions, a statement's snapshot ends when the statement finishes; that helps limit holding old snapshots too long compared to a transaction holding a transaction-level snapshot. Still, transactions and connections must be closed properly.

## 14. Common Misconceptions

**"READ COMMITTED means queries in a transaction see the same data."** False in PostgreSQL. Each ordinary read statement has its own snapshot.

**"READ COMMITTED prevents all read anomalies."** It prevents dirty reads, but non-repeatable reads, phantom reads, and read skew across statements can still occur.

**"If there are no dirty reads, multi-row aggregations are guaranteed to be right."** False. A report can combine two committed values originating from two different states.

**"@Transactional implies a fixed snapshot."** False. The isolation level governs semantics; Spring only manages boundaries and requests the isolation level.

**"One big SELECT always produces an accurate report."** The snapshot may be consistent, but JOINs or aggregation formulas can still be wrong due to double counting, missing predicates, or flawed relational modeling.

**"REPEATABLE READ solves all concurrency anomalies."** False. PostgreSQL REPEATABLE READ provides a stable snapshot, yet write skew across multiple rows can still happen. When cross-row invariants need protection, analyze Serializable/constraints/locking.

**"Locking a row protects every query predicate."** False. A predicate can cover rows that do not exist yet; locking existing rows does not necessarily prevent new rows matching the condition from being inserted.

## 15. How to Choose an Isolation Level by Need

When deciding whether to use READ COMMITTED, answer these questions:

### Is This a Single Read or Multiple Related Reads?

- A single SELECT/aggregate can usually rely on a statement snapshot.
- Multiple queries that must describe the same point in time should consider a transaction snapshot.

### Are Read Results Used to Write Data?

- If only displaying information where changes between queries are acceptable, READ COMMITTED is usually appropriate.
- If a write decision relies on a multi-row total or a complex condition, protect the invariant with constraints, appropriate locks, or Serializable.

### How Critical Is Freshness?

- A dashboard may accept the latest statement snapshot per metric, provided it is transparent that numbers may not share the exact same timestamp.
- Reconciliation reports may require a consistent snapshot.
- Historical reports need to record the cutoff timestamp or data version.

### Are Contention and Retry Costs Acceptable?

Serializable may abort transactions under conflict, requiring full-transaction retry code. Locks can increase wait times and deadlocks. Long transaction snapshots can increase resource pressure. No choice is free; the mechanism must serve a specific business invariant.

## 16. Self-Reasoning Exercises

### Exercise 1: Two SELECTs in the Same Transaction

T1 reads A = 300. T2 updates A = 250 and commits. T1 reads A again.

- Under PostgreSQL READ COMMITTED, what value does T1 receive on the second read?
- Did T1 experience a dirty read?
- What is this phenomenon called?
- How does the result change if switched to REPEATABLE READ?

### Exercise 2: Skewed Balance Total

Two accounts have A = 600 and B = 400. T1 transfers 100 from A to B in a single transaction. T2 runs two separate SELECTs, reading A before commit and B after commit.

- What values does T2 observe?
- Is the resulting sum a committed state?
- How does a single `SELECT SUM(balance)` under PostgreSQL READ COMMITTED avoid this situation?

### Exercise 3: Multi-Source Reporting

A dashboard runs three separate queries: count of paid orders, total refunds, and count of completed orders. T1 updates order status and records a refund in one transaction between those queries.

- Why can READ COMMITTED produce an inconsistent dashboard?
- How does REPEATABLE READ help?
- When is it necessary to use a finalized snapshot/reporting dataset instead of merely opening a transaction?

### Exercise 4: Read-Then-Write Credit Limit Total

T1 and T2 both read a total limit of 9,000. Each transaction increases a different row by 700. Both use PostgreSQL REPEATABLE READ.

- Does a consistent snapshot prevent write skew?
- Describe a way to use a coordinating row with `SELECT FOR UPDATE`.
- Why can Serializable abort one transaction, and what must the application do after error 40001?

### Exercise 5: A JOIN Query with a Consistent Snapshot

A SELECT joining `account` and `account_group` runs while T1 updates both tables and commits.

- Under PostgreSQL READ COMMITTED's statement snapshot, can it see half before commit and half after commit?
- Does a consistent snapshot guarantee an aggregate JOIN will not double-count?
- Distinguish these two classes of issues.

## Conclusion

`READ COMMITTED` in PostgreSQL guarantees each ordinary read statement operates on a consistent snapshot of committed data. However, **the consistency scope stops at each statement**: a transaction executing multiple SELECTs can see new commits between statements and combine data from different points in time.

This level fits many CRUD operations and queries needing recent committed data per statement. When multiple queries must observe the same state, consider REPEATABLE READ or combining reads into a single SELECT. When read results are used to protect cross-row write invariants, add constraints, locks, or SERIALIZABLE. Properly understanding **statement-level snapshots**, **transaction-level snapshots**, and **the scope of business invariants** helps choose the right isolation level without making false assumptions about concurrent data.
