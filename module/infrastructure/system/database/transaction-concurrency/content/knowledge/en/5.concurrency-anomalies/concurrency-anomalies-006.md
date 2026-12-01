# Read Skew and Inconsistent Aggregate States

A transaction can read only committed data and still produce a business-incorrect result. This happens when queries within the same aggregation operation observe data at **different points in time**. Each individual value may be valid, yet when combined, the resulting combination never existed as a consistent state of the database.

This phenomenon is commonly called **read skew**. It is particularly prone to appear in reports reading multiple rows, multiple tables, or multiple SQL statements: total assets, account balances, inventory quantities, revenue reports, dashboards, limit checks, and calculations based on interrelated data.

This lesson explains read skew using a concurrent transaction model, distinguishes it from dirty reads, non-repeatable reads, and phantom reads, and presents ways to obtain a consistent data view: a single statement with an appropriate snapshot, transaction-level snapshots, locks, or Serializable. The goal is to choose the guarantee that matches the meaning of the aggregated data.

## 1. Consistent State and Aggregate Reads

Suppose a person has two bank accounts, A and B. The total balance across both accounts is 1,000:

| Account | Initial Balance |
|---|---:|
| A | 600 |
| B | 400 |
| **Total** | **1,000** |

The user transfers 100 from A to B. The business operation executes in a single transaction:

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

After the transaction finishes, the new state is:

| Account | Post-Transfer Balance |
|---|---:|
| A | 500 |
| B | 500 |
| **Total** | **1,000** |

The total amount is a **business invariant**: an internal transfer neither creates nor loses money. Both the state before and after the transaction satisfy a total of 1,000.

Another report reading both accounts to compute the total may run concurrently with the transfer transaction. If the report reads A before the debit, yet reads B after the credit, it obtains:

[
600 + 500 = 1,100
]

If it reads A after the debit, and then reads B before the credit, it may obtain:

[
500 + 400 = 900
]

Both results are wrong with respect to the total-balance invariant. Notably, the database did not necessarily return uncommitted data. The report may have read only committed values, yet each read statement looked at a different point in time.

**Read skew** is the situation where a transaction observes interrelated parts of data at different versions/points in time, leading to an inconsistent combination with respect to the invariant under consideration.

## 2. Execution Schedule Producing Read Skew

Let the transfer transaction be T1 and the aggregation report be T2.

```text
Time            T1: transfer                    T2: report
    |           BEGIN
    |           UPDATE A = 500
    |                                           BEGIN
    |                                           SELECT A -> 600
    |           UPDATE B = 500
    |           COMMIT
    |                                           SELECT B -> 500
    |                                           compute total = 1,100
    |                                           COMMIT
    v
```

T2 retrieves A = 600 from the state before T1 committed, and then retrieves B = 500 from the state after T1 committed. T1 modified two rows in a single transaction and committed atomically; there was never a committed state with A = 600, B = 500. The total result of 1,100 is a composite stitched from two points in time.

This is not a dirty read: T2 did not read T1's uncommitted value A = 500. T2 read A = 600 committed earlier and B = 500 committed later. The discrepancy comes from **inconsistency between reads**, not uncommitted data.

### Intermediate States Inside a Transaction Are Not Committed States

While T1 is executing, the database may internally see uncommitted changes, but other transactions are not necessarily allowed to read them. For example, after T1 updates A but before it updates B, the internal state inside transaction T1 may temporarily be A = 500, B = 400. This is an in-progress state being built to eventually commit as A = 500, B = 500.

Another transaction using a consistent snapshot may continue seeing the old version A = 600, B = 400, or see the new state A = 500, B = 500, depending on when its snapshot was established. It should not combine old A with new B if the database's snapshot mechanism and isolation level guarantee both rows are read from the same view.

## 3. Distinguishing Read Skew from Other Read Phenomena

Concurrency concepts are related but describe different ways data is observed. Distinguishing them helps select the right isolation level and protection.

| Phenomenon | What Changes in the View? | Example |
|---|---|---|
| **Dirty read** | Reading an uncommitted change of another transaction | T2 reads A = 500 while T1 is uncommitted; T1 later rolls back. |
| **Non-repeatable read** | The same row is re-read and returns a different value | T2 reads A = 600; T1 commits A = 500; T2 re-reads A = 500. |
| **Phantom read** | The set of rows matching a query predicate changes | T2 counts bookings with status ACTIVE and gets 3; T1 inserts a fourth booking and commits; T2 recounts and gets 4. |
| **Read skew** | Related data items are read from inconsistent times/versions | Report reads old A = 600 then new B = 500, totaling 1,100. |

A non-repeatable read can be a component of read skew, but the two concepts are not identical. Non-repeatable read focuses on the same row being read multiple times and receiving different values. Read skew focuses on **the relationship among multiple values**: each value may be committed data, yet their combination does not satisfy the expected consistent state.

Phantom reads can also make an aggregate calculation wrong: a conditional query sees a different set of rows the next time. However, read skew can occur even when queries only read two existing rows, with no new rows inserted or deleted.

## 4. Experiment on Two PostgreSQL Connections

The following statements illustrate PostgreSQL's behavior. We use two independent connections, A and B, to observe the same data concurrently. The example assumes an `account` table with primary key `account_id` and column `balance`.

Prepare data:

```sql
CREATE TABLE account (
    account_id TEXT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO account (account_id, balance)
VALUES ('A', 600.00), ('B', 400.00);
```

### Experiment A: READ COMMITTED Can Produce Read Skew

PostgreSQL uses `READ COMMITTED` by default. Each ordinary read statement takes a snapshot as of the start of that statement's execution.

**Connection B — report transaction:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account
WHERE account_id = 'A';
-- 600.00
```

Keep transaction B open.

**Connection A — transfer transaction:**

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

Return to **Connection B**:

```sql
SELECT balance
FROM account
WHERE account_id = 'B';
-- 500.00

COMMIT;
```

If the application adds the results of the two queries, it gets 600 + 500 = 1,100. B's two `SELECT` statements used two different snapshots: the first before A committed, the second after A committed.

Check the final state with a new transaction or a single query:

```sql
SELECT
    SUM(balance) AS total_balance
FROM account;
-- 1000.00
```

Aggregating from a consistent snapshot yields 1,000. This shows that read skew does not necessarily leave bad data in the database; it can simply make **the report transaction's reads and decisions** wrong.

### Experiment B: REPEATABLE READ Maintains a Transaction-Level Snapshot

Reset data before the experiment:

```sql
UPDATE account SET balance = 600 WHERE account_id = 'A';
UPDATE account SET balance = 400 WHERE account_id = 'B';
```

**Connection B:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM account
WHERE account_id = 'A';
-- 600.00
```

The first query establishes transaction B's snapshot in PostgreSQL.

**Connection A:**

```sql
BEGIN;

UPDATE account SET balance = balance - 100 WHERE account_id = 'A';
UPDATE account SET balance = balance + 100 WHERE account_id = 'B';

COMMIT;
```

Return to **Connection B**:

```sql
SELECT balance
FROM account
WHERE account_id = 'B';
-- 400.00 in B's old snapshot

SELECT SUM(balance) AS total_balance
FROM account;
-- 1000.00 in B's snapshot

COMMIT;
```

B still observes A = 600 and B = 400, so the total remains 1,000. A new transaction starting after A committed can see A = 500 and B = 500.

Point to remember: in PostgreSQL, `REPEATABLE READ` uses a transaction-level snapshot. The snapshot is normally established when the first statement requiring a snapshot executes, not necessarily at the exact instant the application sends `BEGIN`.

## 5. Statement-Level Snapshots vs. Transaction-Level Snapshots

The most important difference between the two commonly used isolation levels in PostgreSQL is when the snapshot is pinned.

### Statement-Level Snapshot

Under `READ COMMITTED`, each statement gets a fresh snapshot with respect to committed data from other transactions. Therefore:

```text
T2: SELECT A     → state at time t1
T1: transfer     → COMMIT at time t2
T2: SELECT B     → state at time t3
```

If t1 < t2 < t3, T2 can combine A from the earlier state and B from the later state. This is why a multi-statement SQL transaction can observe data changing between reads.

### Transaction-Level Snapshot

Under PostgreSQL's `REPEATABLE READ`, normal queries within the same transaction share the same snapshot with respect to changes from other transactions:

```text
T2: BEGIN
T2: SELECT A     → pins snapshot S
T1: transfer     → COMMIT
T2: SELECT B     → still uses snapshot S
T2: COMMIT
```

T2 sees all data according to snapshot S. That creates a consistent view of committed changes as of the snapshot, even if other transactions commit afterward.

**A consistent snapshot does not mean the data is always the freshest.** A report under `REPEATABLE READ` may see a state older than the current database. However, it can sum parts of data belonging to the same state, which is usually more important for a calculation requiring consistency.

Comparison table in PostgreSQL:

| Characteristic | READ COMMITTED | REPEATABLE READ |
|---|---|---|
| Snapshot of normal read queries | Each statement gets its own snapshot | Uses a transaction-level snapshot |
| Re-reading a row | May see newly committed value | Continues seeing version in snapshot, except changes made by the transaction itself |
| Reading multiple rows across statements | May combine different points in time | Normal read statements see the same snapshot |
| Read skew across SELECT statements | Can occur | Prevented by transaction-level snapshot view |
| Phantom read | Can occur | PostgreSQL prevents phantoms within the snapshot |
| Multi-row write skew | Can occur | Can still occur |
| Primary goal | Each statement reads the latest committed data as of the statement's snapshot | Stable snapshot within the transaction |

SQL isolation level names have minimum rules in the standard, but specific implementations vary across DBMSs. This table describes PostgreSQL; do not generalize every PostgreSQL implementation detail as an internal rule of MySQL, SQL Server, or Oracle.

## 6. A Single SELECT May Be Enough to Avoid Read Skew Between Reads

If the goal is solely to read the total balance, we can combine the calculation into a single SQL statement:

```sql
SELECT SUM(balance) AS total_balance
FROM account;
```

In PostgreSQL `READ COMMITTED`, a normal `SELECT` statement uses one snapshot for the entire statement. Rows read by the same statement are seen under the same snapshot. Thus, when the transfer transaction commits atomically, `SUM` observes either the pre-transaction or post-transaction state (depending on the snapshot), rather than one old row and one new row.

Similarly, a report can use `JOIN` or subqueries to consolidate related reads into the same statement:

```sql
SELECT
    customer.customer_id,
    customer.name,
    COALESCE(SUM(payment.amount), 0) AS paid_total,
    COALESCE(SUM(refund.amount), 0) AS refunded_total
FROM customer
LEFT JOIN payment
    ON payment.customer_id = customer.customer_id
LEFT JOIN refund
    ON refund.customer_id = customer.customer_id
GROUP BY customer.customer_id, customer.name;
```

However, verify the correctness of the `JOIN` and aggregations. Joining two one-to-many tables can multiply rows and cause sums to double-count; solving join fan-out errors is a separate query-modeling problem, not a read skew problem. A consistent snapshot will not automatically fix a broken SQL formula.

### When One Statement Is Not Enough

A complex report may require multiple distinct queries:

1. Read the list of accounts and balances.
2. Read transactions within the period.
3. Read limit information.
4. Aggregate by customer or organizational unit.
5. Compare against audit figures.

If those statements must collectively describe a single point in time, splitting them into multiple statements under `READ COMMITTED` can still produce an inconsistent report. There are two common approaches:

- Place the queries inside a transaction using an appropriate transaction-level snapshot, such as PostgreSQL `REPEATABLE READ`.
- If decisions depend on conditions spanning multiple rows and must protect correctness under concurrent writes, use a stronger mechanism such as `SERIALIZABLE` or a locking protocol designed for that invariant.

## 7. A Consistent Read Is Not Enough to Protect Every Business Decision

Distinguish **reading a consistent report** from **making a write decision based on a snapshot**.

Suppose a system has the rule: the total credit limit of an account group must not exceed 10,000. Two concurrent transactions both read the current total as 9,000. Each transaction wants to increase a different account's limit by 700.

```text
T1: reads total = 9000
T2: reads total = 9000
T1: increases account A limit by 700
T2: increases account B limit by 700
T1: COMMIT
T2: COMMIT

New total = 10400  (violates limit 10000)
```

Both transactions can read a consistent snapshot, yet each relies on that snapshot to write a different row. This is a form of **write skew**: each individual decision looks valid, yet combining both commits breaks the shared invariant.

Therefore:

- A transaction-level snapshot keeps a transaction's data reads from skewing across queries.
- It does not automatically prevent other transactions from making decisions on an old snapshot and writing different rows.
- If invariants must be guaranteed under concurrent writes, choose an appropriate conflict-control mechanism: database constraints, a locked coordinator row, proper range locks, or Serializable.

### One Design Approach: An Aggregate Row as a Synchronization Point

If the business model allows representing the group limit in a shared row, transactions can lock/update that row before deciding:

```sql
BEGIN;

SELECT total_limit
FROM account_group
WHERE group_id = :group_id
FOR UPDATE;

-- After acquiring the lock, check total_limit + new increment.
-- Update account and total_limit in the same transaction.

COMMIT;
```

Another transaction needing to update the same group must wait on the coordinator row lock. Once it acquires the lock, it reads the latest updated state according to transaction semantics and re-evaluates the condition.

This is an application protocol: **every relevant write path must adhere to the same locking rule**. If a code path bypasses the coordinator row, synchronization guarantees are no longer complete.

### Another Approach: SERIALIZABLE

At the `SERIALIZABLE` level, the database guarantees that successfully committed transactions have an effect equivalent to a serial execution order. If two transactions both read total 9,000 and write different rows that would exceed the limit, the database can abort one transaction due to detecting a serialization conflict. The application must handle the error and re-run the entire transaction if the operation remains valid on the fresh data.

In PostgreSQL, serialization errors typically have SQLSTATE `40001` (*serialization_failure*). Do not merely re-run the final `UPDATE`: the retry must re-read the total, check the limit, and make the decision from scratch.

## 8. Reading Consistent Data Across Report Types

Read skew can appear beyond account examples. Some real-world scenarios:

### 8.1. Inventory and Order Reports

A fulfillment workflow may deduct inventory and change order status in the same transaction. A report reading stock quantity in the first query and shipped orders in a later query under two different snapshots may show inventory and orders out of sync.

If the goal is displaying a consistent report snapshot, read both datasets from the same snapshot. If the goal is deciding whether further shipments are permitted, add locking/atomic updates and constraints ensuring inventory stays non-negative.

### 8.2. Revenue Dashboards

A dashboard may compute:

- Paid revenue.
- Completed order count.
- Refund amount.
- Net revenue.

If each metric runs in a separate query under `READ COMMITTED`, an order could transition status or record a refund between queries. The dashboard risks combining order counts from the old state with refunds from the new state.

The solution depends on freshness expectations:

- Dashboards accepting approximate/continuously updated data: separate snapshots may be acceptable, provided it is understood that figures do not represent one shared point in time.
- Financial/reconciliation reports needing a consistent point in time: use a transaction-level snapshot or a finalized reporting data version.
- Needing to decide state changes directly inside a transaction: use appropriate write-control and invariant mechanisms.

### 8.3. Multi-Service or Multi-Database Reports

If data is read from multiple independent databases or multiple services, an SQL transaction on one database cannot automatically create an atomic snapshot spanning all sources. Even when each source provides its own consistent snapshot, those two snapshots may be pinned at different points in time.

In distributed architectures, clearly define the report's semantics: eventually consistent data, synchronization versions/sequence numbers, watermarks, cutoff timestamps, or a dedicated snapshot coordination mechanism. Do not promise "the entire dashboard reflects the exact same instant" when the system has no mechanism guaranteeing it.

## 9. Handling Strategies and Trade-offs

| Strategy | Suitable When | Cost / Limitations |
|---|---|---|
| Combine reads into one SQL statement | Data parts can be fetched in one query and need the same statement snapshot | Query can become complex; must verify fan-out, performance, and semantics |
| Transaction-level snapshot | Multi-statement report must observe the same state | Long transactions hold snapshots open; may delay old version cleanup and increase resource usage |
| Pessimistic locking | Need to coordinate read-then-write with a clear lock point | Lock waiting, reduced concurrency, deadlock risk; all write paths must follow the protocol |
| Atomic updates / constraints | Invariant can be expressed by one `UPDATE` or constraint | Does not solve every rule spanning multiple rows |
| `SERIALIZABLE` | Complex invariants depending on multiple rows/conditions requiring serial equivalence | Can abort transactions on conflict; requires full retry and measuring overhead |
| Finalized snapshot/reporting dataset | Large reports needing a stable data milestone and able to run offline | Must manage creation timing, freshness, and snapshot refresh workflows |

### Keep Read Transactions Short

A long reporting transaction using a transaction-level snapshot can view an old state for a long time. With MVCC, the database may have to retain old versions still needed by that snapshot. In PostgreSQL, long-running open transactions can increase vacuum pressure and storage consumption.

Therefore:

- Only open the transaction right before the group of queries needing the snapshot.
- Do not hold a transaction open while waiting on user input, calling external APIs, or processing large files.
- Read the necessary results, end the transaction, and only then perform non-database work.
- Monitor long-running transactions and idle-in-transaction states.

## 10. JDBC: Reading Multiple Parts in One Snapshot

JDBC allows placing multiple queries in the same transaction via `setAutoCommit(false)`. Example of reading two account balances in a PostgreSQL `REPEATABLE READ` snapshot:

```java
public BigDecimal readTotalBalance(
        DataSource dataSource,
        String firstAccount,
        String secondAccount) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        connection.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);

        try {
            BigDecimal first = readBalance(connection, firstAccount);
            BigDecimal second = readBalance(connection, secondAccount);

            BigDecimal total = first.add(second);

            connection.commit();
            return total;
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
                throw new SQLException("Account not found: " + accountId);
            }
            return result.getBigDecimal("balance");
        }
    }
}
```

In the example:

1. Obtain a connection and disable autocommit.
2. Select the isolation level before running queries.
3. Execute both read statements on the same connection and in the same transaction.
4. Commit/close the transaction after reading completes; roll back when a handleable error occurs.

Note that `Connection.TRANSACTION_REPEATABLE_READ` maps according to driver/database capabilities. Isolation levels and snapshot semantics are not identical across all DBMSs. Confirm that the database in use actually provides the guarantee required by the business logic.

If only the total balance is needed, a single query is usually simpler and less risky:

```sql
SELECT COALESCE(SUM(balance), 0) AS total_balance
FROM account;
```

Do not open a multi-statement transaction if a single query can return the needed result under one statement-level snapshot.

## 11. Spring: @Transactional Scope for Reports

With Spring, multiple reads can be placed inside a single transaction:

```java
@Service
public class AccountReportService {

    private final AccountRepository accountRepository;

    public AccountReportService(AccountRepository accountRepository) {
        this.accountRepository = accountRepository;
    }

    @Transactional(
        readOnly = true,
        isolation = Isolation.REPEATABLE_READ
    )
    public AccountSummary loadSummary(String firstId, String secondId) {
        BigDecimal first = accountRepository.findBalance(firstId)
            .orElseThrow();

        BigDecimal second = accountRepository.findBalance(secondId)
            .orElseThrow();

        return new AccountSummary(first, second, first.add(second));
    }
}
```

Points to distinguish:

- `readOnly = true` expresses read-only transaction intent and may help the framework/driver optimize. It **does not automatically mean** a transaction-level consistent snapshot on every database.
- `isolation = Isolation.REPEATABLE_READ` asks the transaction manager to configure the corresponding isolation level when starting a new physical transaction.
- If the method joins an existing transaction, the actual isolation may be determined by the outer transaction. Control transaction boundaries rather than looking solely at an annotation on a sub-method.
- Connection pool, transaction manager, and database configurations must be consistent; isolation changes on a connection must be properly reset when returning the connection to the pool.

For critical reports, verify the actual transaction isolation via configuration and database behavior, not just source code annotations.

## 12. Report Consistency and Data Capture Timing

There are three distinct questions when reading metrics:

1. **Is the data consistent?** Do the aggregated parts belong to the same valid state under the business invariant?
2. **How fresh is the data?** Was the snapshot pinned before or after the latest transaction?
3. **Is the report reproducible?** Can re-running the same report retrieve the exact data version used previously?

A transaction-level snapshot mainly solves the first question within the scope of that database and transaction. It neither automatically ensures the snapshot is always the latest, nor automatically saves the snapshot so a report can be reproduced days later.

For audit or financial reports requiring reproducibility, you may need to store the cutoff timestamp, data version, batch ID, or a materialized snapshot. That metadata lets operators know which data the report reflects instead of trying to reconstruct it from a continuously changing database.

## 13. How to Reason About a Read Skew Scenario

When encountering a report or operation reading multiple data parts, follow this sequence:

1. **Write down the invariant:** e.g., A + B must equal 1,000 after a transfer; total overlapping bookings must not exceed the limit.
2. **List data sources:** Which rows, tables, row sets, and relationships contribute to the result?
3. **Draw the execution schedule:** Which `SELECT` runs first, and which transaction commits between reads?
4. **Identify the snapshot:** Does each statement use its own snapshot or does the whole transaction share one snapshot? Do queries run on a replica or across multiple sources?
5. **Distinguish reading from write decisions:** Do you only need a consistent report, or is the read result used to decide another transaction's data writes?
6. **Choose the guarantee:** Single `SELECT`, transaction-level snapshot, locks, atomic updates, constraints, or `SERIALIZABLE`.
7. **Account for operations:** How long is the transaction, are there retries, are there external side effects, and how fresh must the report be?

## 14. Practice Exercises

### Exercise 1: Sum of Two Accounts

Two accounts have A = 700 and B = 300. T1 transfers 200 from A to B. T2 reads A before T1 commits and reads B after T1 commits.

- Does T2 perform a dirty read?
- What total does T2 compute?
- Why was this total never a committed state of the two accounts?
- How would a transaction-level snapshot change the result?

### Exercise 2: Multiple Queries for a Dashboard

A dashboard runs three `SELECT` queries: order revenue, total refund amount, and completed order count. Another transaction updates order status and records a refund in the same transaction.

- Under `READ COMMITTED`, can the three queries reflect three different snapshots?
- If switched to PostgreSQL `REPEATABLE READ`, how does the report change?
- Can the calculations be consolidated into one query? What must be checked regarding `JOIN`s?

### Exercise 3: Consistent Snapshot, Yet Decision Is Still Wrong

Two transactions both read the total limit as 9,000, and then each increases a different row by 700. Both use `REPEATABLE READ`.

- Why does a consistent snapshot not prevent both transactions from committing?
- Is this read skew or write skew?
- How can a locked coordinator row or `SERIALIZABLE` protect the total-limit invariant?

### Exercise 4: Report from Two Databases

Account data resides in Service A; transaction info resides in Service B. Each service provides its own consistent snapshot. Why might aggregating results from those two snapshots still fail to represent the same point in time? Propose a watermark or data cutoff milestone that the report can publish.

### Exercise 5: Query Optimization

A report reads 20 rows using 20 separate `SELECT` statements in a `READ COMMITTED` transaction. Explain how read skew can affect the result, then compare consolidating into one `SELECT` with using `REPEATABLE READ`. State one operational trade-off of long snapshot transactions.

## Conclusion

Read skew occurs when an aggregation operation combines data from different snapshots or points in time. Each read value may be committed and individually valid, yet their combination can violate a business invariant or fail to represent any consistent state of the database.

In PostgreSQL, `READ COMMITTED` creates statement-level snapshots, so multiple `SELECT` statements in one transaction can see different commits. `REPEATABLE READ` provides a transaction-level snapshot and helps multi-statement reports observe the same state. A single aggregate `SELECT` is also often sufficient if all required data can be read in the same statement.

When read data is used to make write decisions, a consistent snapshot does not necessarily protect invariants spanning multiple rows. In those cases, consider constraints, atomic updates, coordinator locks, or `SERIALIZABLE` with full-transaction retries. Choosing the right mechanism must depend on what the system needs to guarantee: **a consistent report, a safe write decision, or a reproducible snapshot**.
