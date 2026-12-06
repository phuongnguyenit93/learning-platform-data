# Designing Update Ordering to Reduce Lock Contention in JDBC

When multiple transactions modify data concurrently, performance and correctness depend not only on the `UPDATE` statement itself, but also on **the order in which records are read with locks and updated**. Two transactions operating on the same set of records in opposite orders can wait on each other in a cycle, causing a *deadlock*. Even when the database detects the deadlock and aborts one transaction to break the cycle, the application still pays the cost of re-execution, higher latency, and potential impact on user experience.

In **JDBC**, an application can proactively sort record keys before acquiring locks and updating them within the **same `Connection` and transaction**. This lesson belongs to the **Isolation and Locking** chapter and focuses on designing consistent update ordering, implementing it using `DataSource`, `PreparedStatement`, `ResultSet`, and standard transaction APIs, as well as the limitations that must be verified on the actual database management system (*DBMS*) and JDBC driver.

After this lesson, you will be able to:

- Explain why two transactions updating the same two rows in reverse order easily deadlock.
- Define a **shared, stable, deterministic** lock order, such as ascending primary key.
- Write JDBC methods that lock and update in that order while ensuring proper `commit`/`rollback` boundaries.
- Distinguish reducing deadlocks from reducing lock wait time and increasing throughput.
- Recognize limitations related to isolation levels, `SELECT ... FOR UPDATE`, indexes, batches, foreign keys, and transaction retries.

## 1. How Do Lock Contention and Deadlocks Arise?

Suppose an accounts table has two rows `account_id = 10` and `account_id = 20`. Two concurrent transfer transactions occur:

- Transaction **T1** transfers from account `10` to `20`.
- Transaction **T2** transfers from account `20` to `10`.

A naive implementation might update the source account first, then the target account:

```text
Time         T1: transfer 10 -> 20       T2: transfer 20 -> 10
---------    --------------------------  --------------------------
t1           Lock / update row 10        —
t2           —                           Lock / update row 20
t3           Wants to lock row 20: WAIT  —
t4           —                           Wants to lock row 10: WAIT

             T1 waits for T2             T2 waits for T1
                        → DEADLOCK
```

The wait cycle can be represented as:

```mermaid
flowchart LR
    T1[Transaction T1] -->|waits for lock on row 20| T2[Transaction T2]
    T2 -->|waits for lock on row 10| T1
```

A DBMS usually includes a deadlock detector and selects one transaction as a *victim* to abort or roll back. Depending on the DBMS, detection timing, error type, and rollback scope vary. In Java, the operation may throw a `SQLException` with a specific SQLState or vendor error code. Just because the DBMS can detect deadlocks **is no reason to deliberately create wait cycles**.

### Three Phenomena to Distinguish

| Phenomenon | Nature | What can update ordering help with? |
| --- | --- | --- |
| **Lock contention** | Multiple transactions need the same resource | Ordering may reduce certain waiting patterns but does not eliminate contention |
| **Deadlock** | Transactions wait on each other in a cycle, unable to progress | Consistent lock acquisition order can eliminate cycles over a known set of keys |
| **Lock timeout** | Waiting for a lock exceeds the system threshold | Can still occur when every transaction locks in order if one party holds a lock too long |

A transaction holding row `10` for two minutes will still block another transaction for two minutes even without a deadlock. Thus, lock ordering is one tool in transaction design, not a replacement for query tuning, indexing, and short transaction durations.

## 2. Core Principle: Same Resources, Same Order

For an operation that must lock multiple rows, define a **total order** over contended resources and require all code paths to follow it. For example, using ascending `account_id`:

```text
T1: transfer 10 -> 20     locks 10, then 20
T2: transfer 20 -> 10     locks 10, then 20

T1 holds 10 -> T2 waits on 10 -> T1 acquires 20 -> T1 commits
                                                -> T2 acquires 10, then 20 -> T2 commits
```

T2 may have to **wait** for lock 10, but between two transactions accessing only these rows under the unified rule, no "T1 waits for T2, T2 waits for T1" cycle forms as in the opening example.

Design steps:

1. Identify **all records** that may need to be modified or locked in an operation.
2. Choose a stable identifier key, typically an **indexed primary key**.
3. Normalize, deduplicate, and sort the identifier list before starting locked row access.
4. Acquire locks **row by row in ascending order** on the same connection and transaction when strict order control is needed.
5. Once all locks are acquired and business conditions checked, execute `UPDATE`s in consistent order; `commit` as soon as DB work finishes.

**The rule must apply across every write path touching the same resource type.** If the transfer flow locks rows by ascending ID while a balance-adjustment flow always updates the receiving account first, deadlocks can still occur between those two flows. A design document or shared repository method is the right place to codify the convention.

### For More Than Two Rows

Suppose a user selects IDs `[40, 10, 20, 10]`. The actual lock list to traverse is `[10, 20, 40]` after deduplicating and sorting. In Java:

```java
List<Long> orderedIds = requestedIds.stream()
        .distinct()
        .sorted()
        .toList();
```

If update values depend on each ID, maintain a separate `id → delta` mapping. **Change only execution order, never the semantics of amounts, quantities, or calculations attached to each row.** `distinct()` is suitable only for deduplicating lock acquisition; never discard distinct business operations sharing an ID if their effects must accumulate.

## 3. Data Model and Transfer Operation

An example with a clear effect is transferring an amount from a source account to a destination account:

```sql
CREATE TABLE bank_account (
    account_id BIGINT PRIMARY KEY,
    balance    DECIMAL(18, 2) NOT NULL CHECK (balance >= 0)
);
```

This schema illustrates `DECIMAL(18,2)` to preserve exact decimal currency and `CHECK` to prevent negative balances. `CHECK` syntax, row locking syntax, and constraint enforcement depend on the DBMS. In the Java example, `account_id` is supplied by the application; the topic here is **access ordering**, not primary key generation.

A valid transfer operation must ensure:

- Source and destination are **two distinct accounts**.
- The amount is positive and compatible with two decimal places.
- The source account exists and has sufficient balance.
- Both balances update in **one transaction**, or neither balance changes.
- Both accounts are always **locked in ascending `account_id` order**, regardless of transfer direction.

To read balances while holding intended write locks, some DBMSs support:

```sql
SELECT balance
FROM bank_account
WHERE account_id = ?
FOR UPDATE;
```

This example typically applies to PostgreSQL and MySQL/InnoDB; **not all DBMSs share identical syntax or semantics**. SQL Server, for example, uses its own lock-hint syntax instead of `FOR UPDATE` in this way. If the environment lacks equivalent row-locking support, adjust the SQL strategy for the target DB.

`SELECT ... FOR UPDATE` generally requests a lock for updating and holds related locks until transaction end, depending on implementation and isolation level. `PreparedStatement` safely passes IDs via `?` parameters. With `WHERE account_id = ?` on an indexed primary key, the query pinpoints the exact row in contention rather than scanning and locking an unintended large set.

## 4. JDBC Implementation: Lock by ID, Update by ID

The following Java 17 example can run directly on a DB/driver supporting `FOR UPDATE` and transactions on the sample table. The code uses `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `BigDecimal`, and `try-with-resources`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransferRepository {
    private static final String LOCK_ACCOUNT = """
            SELECT balance FROM bank_account
            WHERE account_id = ? FOR UPDATE
            """;

    private static final String UPDATE_BALANCE = """
            UPDATE bank_account SET balance = ?
            WHERE account_id = ?
            """;

    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public void transfer(long fromId, long toId, BigDecimal requestedAmount)
            throws SQLException {
        if (fromId <= 0 || toId <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Accounts must be distinct positive IDs");
        }

        BigDecimal amount = Objects.requireNonNull(requestedAmount, "amount")
                .setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0 || amount.precision() > 18) {
            throw new IllegalArgumentException("Invalid transfer amount");
        }

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement lock = connection.prepareStatement(LOCK_ACCOUNT);
                     PreparedStatement update = connection.prepareStatement(UPDATE_BALANCE)) {

                    // Every transaction locks the smaller account ID first.
                    BigDecimal firstBalance = lockBalance(lock, firstId);
                    BigDecimal secondBalance = lockBalance(lock, secondId);

                    BigDecimal fromBalance = fromId == firstId
                            ? firstBalance : secondBalance;
                    BigDecimal toBalance = toId == firstId
                            ? firstBalance : secondBalance;

                    if (fromBalance.compareTo(amount) < 0) {
                        throw new IllegalStateException("Insufficient funds");
                    }

                    BigDecimal nextFrom = fromBalance.subtract(amount);
                    BigDecimal nextTo = toBalance.add(amount);

                    // After holding both locks, still update in the same order.
                    BigDecimal firstNext = firstId == fromId ? nextFrom : nextTo;
                    BigDecimal secondNext = secondId == fromId ? nextFrom : nextTo;
                    updateBalance(update, firstId, firstNext);
                    updateBalance(update, secondId, secondNext);
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static BigDecimal lockBalance(PreparedStatement statement, long id)
            throws SQLException {
        statement.setLong(1, id);
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Account not found: " + id);
            }
            BigDecimal balance = result.getBigDecimal(1);
            if (balance == null) {
                throw new SQLException("NULL balance for account " + id);
            }
            return balance;
        }
    }

    private static void updateBalance(
            PreparedStatement statement, long id, BigDecimal balance)
            throws SQLException {
        statement.setBigDecimal(1, balance);
        statement.setLong(2, id);
        int affected = statement.executeUpdate();
        if (affected != 1) {
            throw new SQLException("Expected one account update for ID " + id);
        }
    }
}
```

Invoking the method:

```java
TransferRepository transfers = new TransferRepository(dataSource);

// These two calls may occur on two concurrent requests.
transfers.transfer(10L, 20L, new BigDecimal("25.00"));
transfers.transfer(20L, 10L, new BigDecimal("10.00"));
```

The two calls are written sequentially for readability; in an application, they may execute on **two different threads**. Despite opposite transfer directions, both acquire lock `10` before lock `20`. They may wait on each other, but will not create a two-row wait cycle like the opening example if all writers touching the same row set follow the convention.

### Why Acquire Both Locks Before Modifying?

`lockBalance` is called on `firstId` then `secondId`; both reads run inside the same transaction. Only after holding both locks does the code check the balance and compute the two new values. This keeps reading, checking, and writing on the same lock-protected state in a DB supporting those semantics.

`updateBalance` is also called with `firstId` then `secondId`, rather than reverting to "source first, target second". Keeping the same order makes verification easier if the application later adds other constraints or update statements.

`BigDecimal` preserves exact decimal values; `setScale(2, RoundingMode.UNNECESSARY)` avoids silently rounding invalid monetary inputs. The DB's `DECIMAL(18,2)` constraint can still reject an out-of-range sum; in that case, the entire transaction must roll back rather than retaining only the debited balance.

### Transaction Boundaries and Error Handling

`connection.setAutoCommit(false)` is called before acquiring locks. Locks are held within the transaction per DB mechanisms; `connection.commit()` runs only after **both** updates succeed. If an account is missing, balance is insufficient, or a lock error, data error, or `SQLException` occurs, the code attempts `rollback()` to undo uncommitted changes; any rollback exception is attached to the original failure via `addSuppressed`.

`try-with-resources` ensures `ResultSet`, `PreparedStatement`, and the connection are closed. If `DataSource` uses a connection pool, `Connection.close()` usually returns the connection to the pool. Do not open a new `Connection` between locking and updating: a lock on the first connection does not protect an independent transaction on the second connection.

**Scope assumption:** the method owns the transaction itself. If larger business logic already owns the `Connection` or uses a transaction manager, the repository should accept that connection from the caller and let the caller manage `commit`/`rollback`. Do not toggle `autoCommit` on a connection managed by someone else.

## 5. Does `ORDER BY` in SQL Guarantee Lock Order?

A seemingly cleaner approach is querying both rows at once:

```sql
SELECT account_id, balance
FROM bank_account
WHERE account_id IN (?, ?)
ORDER BY account_id
FOR UPDATE;
```

Query results may **be returned in `account_id` order**. However, result return order and **the order in which the DB actually acquires locks** are not necessarily identical, because the optimizer may choose a query plan that scans an index or locks rows before sorting. DBs/versions also differ in how `ORDER BY`, `LIMIT`, and `FOR UPDATE` interact. Therefore, never assume adding `ORDER BY` alone guarantees lock acquisition order across every DB.

The Java example above intentionally issues **two separate primary-key locking statements**: only after the first finishes does the second execute. This adds a round-trip compared to locking multiple rows at once, yet expresses the required ordering directly. When optimizing for hundreds or thousands of IDs, evaluate a batch-locking strategy tailored to the **specific DBMS** and verify lock ordering empirically rather than inferring correctness solely from `ResultSet` display order.

Similarly, `UPDATE ... WHERE id IN (...)` does not promise updating rows in the order of a Java `IN` list. `PreparedStatement.addBatch()` can reduce round-trip overhead, but the driver/DB may optimize or rewrite batches. If correctness requires controlled lock ordering, verify the behavior of such optimizations instead of blindly relying on `addBatch()` order.

## 6. Designing Ordering Across Multiple Tables and Resource Types

Ascending ID order within **one** table is a good starting point. For business logic touching multiple tables, ordering by ID alone is insufficient: an ordering across **resource types** and then IDs within each type is needed.

For example, a concurrent order-creation and inventory-deduction transaction involving:

```text
Resource order: 1. inventory(ascending product_id)
                2. reservation(ascending reservation_id)
                3. order_state(ascending order_id)
```

That is just **one example convention**, not a mandatory order for every system. The goal is for all code paths operating on those resources to share a consistent rule. If flow A locks inventory then order state, while flow B locks order state then inventory, deadlocks can still happen even though each flow sorts IDs within each table.

A general way to express ordering is locking keys of the form `(resource_type, primary_key)` using a documented comparator. In multi-tenant access, `tenant_id` can be included in the identifier if it is part of the actual key. **The convention must reflect the actual rows the DB locks**, not just the application-level objects being handled.

### Indirectly Acquired Locks

An `UPDATE` or `INSERT` can also interact with:

- **Foreign key** locks or parent table rows checked when modifying child tables.
- Secondary indexes, unique indexes, and value ranges (*range/gap locks*) depending on isolation level and DBMS.
- Triggers, stored procedures, and cascades modifying rows not directly visible in the SQL statement.
- Constraint checks or aggregate updates executed by the database.

Thus, sorting two accounts by `account_id` **reduces one source of deadlocks**, without proving that no transaction in the application can ever deadlock. If the DB uses page locks, table locks, index-range locks, or triggers updating other tables, other wait cycles can still form.

### Indexes Determine Contention Scope

`UPDATE bank_account WHERE account_id = ?` can pinpoint a single row via the primary key index. Conversely, updating on an unindexed column or querying a wide range predicate may scan many rows and hold broader locks than expected. Depending on the DB and isolation level, a statement may also lock index ranges to prevent phantoms.

Consistent ordering does not replace proper index design. When investigating contention, inspect the **execution plan** and actual DB lock state rather than guessing solely from SQL written in Java.

## 7. Lock Hold Duration Matters Just as Much as Ordering

Lock ordering prevents certain wait cycles; **short transactions** reduce how long other transactions wait. In a JDBC application, you should:

1. **Prepare and validate inputs** before opening a transaction, whenever checks are independent of current DB state.
2. **Query only needed columns**, using `WHERE` predicates that leverage indexes.
3. **Acquire locks as late as reasonable** while still before steps requiring concurrency correctness; commit promptly once updates finish.
4. **Never make HTTP API calls, send emails, wait on users, or run long CPU work** while holding DB locks.
5. **Do not keep `ResultSet` open long** after reading needed data; close statements and result sets with `try-with-resources`.
6. **Do not delay commit for logging or side work outside the transaction**; if reliable event emission tied to committed data is required, consider an outbox per system needs.

At high volume, a single transaction locking thousands of IDs can cause significant wait times even with consistent ordering. Balance business atomicity against transaction scope. Never split a **strictly atomic** operation into multiple independent commits just to reduce lock timeouts, because doing so breaks correctness on partial failures.

### Lock First or Update First?

When the ID set is known, you can run `UPDATE` directly in a stable order and let the DB take write locks during execution. However, if the update decision depends on **current values of multiple rows** (such as checking source balance before debiting and crediting both), concurrency between read and write must be controlled. `SELECT ... FOR UPDATE` or conditional-update/version-check mechanisms (*optimistic locking*) protect read–check–write per DB characteristics.

If transferring an amount without locking rows before reading, another option is a **conditional update**:

```sql
UPDATE bank_account
SET balance = balance - ?
WHERE account_id = ? AND balance >= ?;
```

Afterward, verify affected row count; `0` means the condition failed or the row was not found. If the destination account also needs updating, both updates must still run in the **same transaction**. Transfer direction may alter write order, so shared lock conventions, update order, and retry handling must still be considered. Do not treat `balance >= ?` as automatic proof that no deadlock can happen.

## 8. Isolation Levels, Lock Timeouts, and Handling Deadlocks

JDBC lets you query or set the isolation level via `Connection`:

```java
int currentLevel = connection.getTransactionIsolation();

// When changing is needed, do so before the transaction starts
// and only when the DB/driver supports the desired policy:
connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
```

Levels such as `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` can affect lock scope, lock hold time, repeatable reads/phantoms, and transaction aborts under contention. **There is no uniform mapping between JDBC isolation levels and internal locking mechanisms across all DBMSs.** For instance, one DB uses MVCC for consistent reads while another uses more read locks; `SELECT ... FOR UPDATE` also has product-specific behavior.

Do not arbitrarily lower the isolation level just to "reduce deadlocks" if doing so breaks business invariants. `DatabaseMetaData.supportsTransactionIsolationLevel(...)`, `supportsTransactions()`, and `supportsSelectForUpdate()` help check driver-reported capabilities, yet integration tests on the target database version remain essential.

### Deadlocks Still Need Handling

Even with a consistent ordering design, transactions can still hit deadlocks or serialization errors from other statements/triggers. The application should define **retry handling at the boundary of the entire transaction**, instead of re-running just the last `UPDATE` on a potentially broken transaction.

Basic rules:

- **Roll back** failed transactions or close/discard unusable connections; start a new transaction for each retry.
- Classify errors using `SQLException.getSQLState()`, vendor error codes, and DB-specific rules. `SQLTransactionRollbackException` and `SQLTransientException` can help, though not uniformly across all drivers.
- **Cap attempt counts**, use jittered backoff, and track conflict counts to avoid infinite loops.
- Retry only when the operation is **safe to re-execute**. For APIs creating entities, processing payments, or emitting external messages, require unique request/idempotency keys and decouple external effects from the transaction.
- When losing connection **right at `commit()`**, the commit outcome may be unknown: do not automatically treat it as a rollback and repeat a potentially duplicating operation.

Pseudocode example (not tied to a single DB's SQLState):

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        transferRepository.transfer(fromId, toId, amount);
        break; // Transaction committed successfully.
    } catch (SQLException ex) {
        if (!isKnownRetryableTransactionFailure(ex)
                || attempt == maxAttempts) {
            throw ex;
        }
        backoffBeforeRetry(attempt);
    }
}
```

`isKnownRetryableTransactionFailure` and `backoffBeforeRetry` are **application-defined helpers**, not JDBC APIs. Implement them using the list of errors truly safe to retry for your DB/driver, business idempotency policies, and environment-appropriate waits. `TransferRepository.transfer()` already owns its transaction and attempts rollback on error; the retry layer re-invokes the **entire method** without reusing the old `Connection`.

`Statement.setQueryTimeout(int seconds)` can bound statement execution time where supported by the driver, but **is not a standard lock-timeout API across all DBs**. Lock wait limits usually have DBMS-specific settings; do not confuse query timeout, lock timeout, and network timeout. A transaction can time out waiting for a lock even without a deadlock.

## 9. Common Design Mistakes

| Practice | Risk | Fix |
| --- | --- | --- |
| Always modifying source before target | Two opposing transfers lock two rows in opposite orders | Lock in ascending ID order regardless of business direction |
| Using `HashSet` and iterating directly | Iteration order has no stable contract | Copy to a list and sort explicitly |
| Adding `ORDER BY` alone to a multi-row `FOR UPDATE` query | Result order is not necessarily DB lock acquisition order | Use a DB-verified strategy or lock each ID sequentially |
| `UPDATE ... WHERE id IN (...)` assuming `IN` order is lock order | DB may choose a different execution plan | Do not rely on `IN` parameter order to prove deadlock freedom |
| Ordering locks in one repository while another flow locks in reverse | Deadlocks can still arise between code paths | Enforce a shared convention across all relevant write paths |
| Calling HTTP/sending email inside a transaction | Holds locks too long, increases wait times | Move external effects outside the transaction or use an outbox |
| Using multiple `Connection`s for two steps of one transaction | Loses shared lock and commit boundaries | Use the same `Connection` or appropriate transaction manager |
| Catching `SQLException` and continuing to commit | Transaction may be invalid; data partially updated | Roll back the entire operation and classify the error |
| Retrying one SQL statement mid-transaction after deadlock | Fails to restore consistent state; many DBs already aborted the transaction | Retry the **entire transaction** when confirmed safe |
| Missing index on row-lookup predicate | May scan/lock extra rows, raising contention | Design indexes and check execution plans |

## 10. Concurrency Testing and Empirical Observation

A single-threaded integration test only confirms arithmetic works; it is **insufficient** to prove that a lock-ordering strategy actually helps. Tests on the target DB/driver must launch concurrent transactions touching the same row set.

Example test plan:

| Scenario | How to run | What to verify |
| --- | --- | --- |
| Two opposing transfers | Concurrently run `10 → 20` and `20 → 10` repeatedly | No wait cycle arises from the two-row lock order; total balance stays constant |
| Multiple overlapping accounts | Transactions handle sets `{10, 20, 30}` with varied input orders | Code always locks in the same deterministic order |
| Insufficient balance | Two concurrent transactions debit the same account | Only eligible transaction(s) commit; balance stays non-negative |
| Failure on second statement | Trigger a constraint or data error after updating the first row | Rollback reverts both account balances to pre-transaction values |
| Prolonged lock hold | One transaction intentionally holds lock `10` before committing | Other transaction may wait or time out without necessarily deadlocking |
| Another flow locking in reverse | Pair with a test snippet locking `20` before `10` | Reproduces deadlock and validates mitigation |
| Retry after transient failure | Inject a recognized deadlock/serialization error | Uses a new transaction, caps retries, does not duplicate effects |

To verify monetary consistency, record the sum of balances across test accounts before starting. After all transactions are confirmed committed or rolled back, recompute the sum in a fresh query: if only transfers among those accounts occurred, total balance must remain unchanged. Also verify every balance is non-negative and each successful transaction applied only once.

**Note on test reproducibility:** deadlocks depend on execution timing, so you cannot declare "deadlock-free" simply because a few runs passed without error. Use two separate connections, synchronization barriers right after acquiring the first lock, and reasonable lock timeouts in test environments to observe wait paths. Use the DBMS's lock/transaction inspection tools and deadlock logs to see exactly which resources are locked; never guess solely from `UPDATE` counts.

## 11. Self-Check Exercises

**Exercise 1 — Finding the deadlock.** Transaction A locks row `7` then `9`; transaction B locks row `9` then `7`. Draw the wait-for graph once each side holds its first lock and waits for the other.

**Hint:** A waits on B for lock `9`; B waits on A for lock `7` → forms a wait cycle.

**Exercise 2 — Sorting identifiers.** An operation receives IDs `[80, 20, 50, 20]`. Compute the lock acquisition order and explain why two distinct business adjustments targeting ID `20` must not be dropped simply because lock acquisition deduplicates keys.

**Hint:** Lock order is `20, 50, 80`; aggregate adjustments for ID `20` per business contract before updating.

**Exercise 3 — `FOR UPDATE` reads.** Why is `SELECT ... WHERE account_id IN (?, ?) ORDER BY account_id FOR UPDATE` insufficient to prove the DB acquired locks in ascending ID order?

**Hint:** The optimizer may decide read and lock order before sorting results; execution semantics depend on the DBMS.

**Exercise 4 — Transaction boundaries.** In `TransferRepository`, what happens if updating the source succeeds but updating the destination hits a constraint error? Why can't two independent connections be used for the two updates?

**Hint:** `rollback()` must undo the first step too; two connections have two separate transaction boundaries.

**Exercise 5 — Deadlocks and timeouts.** All transactions acquire locks in ascending ID order, yet transaction X still hits a lock wait timeout. Is the ordering rule broken?

**Hint:** Not necessarily. Another transaction holding a lock too long also causes timeouts without any wait cycle.

**Exercise 6 — Multi-table design.** Flow A updates `inventory` then `order_state`, while flow B updates `order_state` then `inventory`. Even though both sort IDs within each table, what problem can still happen? Propose a shared resource order.

**Hint:** Both **table/resource** order and **ID** order must be unified, e.g., always `inventory` before `order_state`.

## Summary

In JDBC, **designing update ordering** is a way to eliminate a common source of deadlocks when multiple transactions modify overlapping rows. Identify the lock set, sort by a common identifier, and require all flows accessing related resources to follow the same convention. When values must be read before computing, use a DB-appropriate row-locking mechanism like `SELECT ... FOR UPDATE`, keep reads/writes on a single `Connection` with `autoCommit = false`, and `commit` or `rollback` the entire operation. Consistent ordering does not remove all contention; indexes, lock hold durations, isolation levels, DB-executed SQL, and retry handling still govern stability under real-world concurrency.
