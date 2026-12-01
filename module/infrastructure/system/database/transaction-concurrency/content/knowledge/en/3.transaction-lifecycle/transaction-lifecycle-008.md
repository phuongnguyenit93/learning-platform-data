# Read-Only Transactions and the Limits of the No-Mutation Guarantee

In a transactional application, some operations need to **read a related set of data** without intending to update business state: viewing account balances, aggregating revenue, generating inventory reports, checking order progress, or exporting data for reconciliation. These operations are often structured as **read-only transactions**.

The name "read-only" easily invites overly broad expectations: that the transaction will not modify data, results are always the latest, multiple queries always see the same point in time, and reading has zero impact on other transactions. In reality, **the guarantee not to mutate data has a specific scope**. It does not decide the isolation level by itself, does not freeze the data, does not guarantee freshness, and does not eliminate the cost or operational impact of a query.

This lesson places read-only transactions inside the **transaction lifecycle**, from starting, configuring the read policy, and executing queries to `COMMIT` or `ROLLBACK`. Primary SQL examples use PostgreSQL to clearly demonstrate behavior; when working with other DBMSs, apply their corresponding syntax and mechanics.

## 1. What Is a Read-Only Transaction?

A normal transaction contains queries, data checks, or data modifications. A read-only transaction specifies that **the transaction is used for reading and is not permitted to perform changes within the scope the DBMS defines as prohibited writes**.

For example:

~~~sql
-- PostgreSQL
BEGIN READ ONLY;

SELECT id, balance_cents
FROM accounts
WHERE id = 101;

COMMIT;
~~~

`BEGIN READ ONLY` declares the transaction mode, `SELECT` executes the query, and `COMMIT` ends the transaction. Even when no rows were updated, the transaction must still be ended to release resources and transaction state.

We can distinguish three statements often used interchangeably:

| Statement | Practical meaning |
| --- | --- |
| "This code only calls read methods." | **Application intent**: the developer does not intend to write, though it is not an independent data barrier. |
| "The transaction is marked `readOnly = true` in the framework." | **Configuration/hint for the transaction and persistence layers**: may optimize flushing, pass a read flag to the connection, or coordinate other mechanisms; enforcement level depends on the stack. |
| "The DBMS confirms the transaction is `READ ONLY`." | **Database-enforced mode**: writes prohibited under engine rules can be rejected; the exact prohibited scope still depends on the DBMS and object type. |

Therefore, when a strict guarantee is needed, you must know **who enforces the promise**, **which kinds of changes are forbidden**, **what state can still change**, and **how errors will be handled**.

### A read-only transaction is still a transaction

It still has a lifecycle: start, establish isolation level, acquire a snapshot or required locks, run one or more queries, handle errors, and end. Concepts such as timeouts, query cancellation, rollback, snapshot lifetime, and connection management still apply.

~~~mermaid
flowchart TD
    A["Receive read request"] --> B["Start transaction"]
    B --> C["Set READ ONLY and isolation"]
    C --> D["Read data under snapshot/lock mechanism"]
    D --> E{"Succeeded?"}
    E -- "Yes" --> F["COMMIT or end transaction"]
    E -- "Error / cancel / timeout" --> G["ROLLBACK"]
    F --> H["Release snapshot, locks, and connection"]
    G --> H
~~~

Saying "there are no changes to commit" **does not mean** you can leave the transaction open indefinitely. `COMMIT` in a read-only transaction primarily confirms the end of the transaction scope and releases associated resources. `ROLLBACK` can also end a read transaction when cancellation or error handling is needed.

## 2. Single-Statement Reads vs. Reading Inside a Transaction

In many applications, each `SELECT` executes in *autocommit* mode (or is wrapped by the database in an implicit transaction for that statement). For a single query, this is usually sufficient for normal reads.

Example:

~~~sql
SELECT status
FROM orders
WHERE id = 5001;
~~~

A single `SELECT` typically observes a valid view under the statement's isolation level. However, complex read needs may involve multiple steps:

1. Read order header info.
2. Read the order's line items.
3. Read payments already recorded.
4. Compute the remaining balance due.
5. Build the response for the user.

If these queries do not share the same observed state, the report may combine **mismatched versions of the data**. Moving multiple `SELECT` statements into one transaction is a step to consider, though the outcome still depends on **isolation level**.

### When is a read-only transaction genuinely useful?

- **Multi-query reports:** needing consistency between header/detail or summary and detail tables.
- **Reconciliation:** multiple reads must rely on the exact same observable point in time.
- **Batch pagination/scanning in one run:** wanting to avoid changes between pages, if snapshot retention cost is acceptable.
- **Dependent multi-step business queries:** reading input data and computing a result without making writes in that transaction.
- **Persistence-layer optimization:** frameworks/DBMSs may skip or reduce certain write-oriented bookkeeping depending on configuration.

Not every read operation needs a transaction spanning multiple commands. Keeping a transaction open while displaying a list to a user for several minutes usually imposes unnecessary overhead on the system.

## 3. Promising "No Writes" Does Not Mean "Reading the Same Snapshot"

This is the single most important limitation in an environment with concurrent transactions.

Suppose the system has two accounts:

| Account | Initial balance |
| --- | ---: |
| A | 100 |
| B | 100 |
| **Total** | **200** |

Another transaction transfers 30 units from A to B, so after it commits: A = 70, B = 130, and the total remains 200.

A read-only reporting transaction executes two `SELECT` statements under `READ COMMITTED`:

~~~text
Time          Reporting Transaction (READ ONLY)     Transfer Transaction
--------------------------------------------------------------------------------
T1            SELECT balance(A) -> 100
T2                                                  BEGIN
T3                                                  A = A - 30
T4                                                 B = B + 30
T5                                                 COMMIT
T6            SELECT balance(B) -> 130
T7            Total in report = 230
T8            COMMIT
~~~

Neither transaction wrote "half a transfer": the transfer remained atomic. Yet in PostgreSQL `READ COMMITTED`, **each statement is allowed to take a fresh snapshot**. The report can read A from before the transfer and B from after the transfer; the total 230 was never the sum at any committed state in the example.

This is a form of **read skew** or *inconsistent analysis* caused by combining reads from different points in time. `READ ONLY` mode does not prevent this anomaly.

### PostgreSQL example: READ COMMITTED + READ ONLY

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SET TRANSACTION READ ONLY;

SELECT balance_cents FROM accounts WHERE id = 101;
-- Another transaction may commit here.
SELECT balance_cents FROM accounts WHERE id = 202;

COMMIT;
~~~

The two `SELECT` statements can observe two different snapshots. Even though the DBMS rejects prohibited writes from this transaction, **the data is still modified by other transactions**.

### PostgreSQL example: REPEATABLE READ + READ ONLY

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SET TRANSACTION READ ONLY;

SELECT balance_cents FROM accounts WHERE id = 101;
SELECT balance_cents FROM accounts WHERE id = 202;

COMMIT;
~~~

With PostgreSQL's `REPEATABLE READ`, normal queries in the same transaction share a single snapshot established when the transaction first needs one. The values of A and B in the example will correspond to one consistent observed state: either 100 + 100 or 70 + 130, depending on when the snapshot was taken.

This demonstrates that **read/write mode and isolation level are two separate choices**:

- `READ ONLY` defines the scope of modifications the transaction is allowed to make.
- `READ COMMITTED`, `REPEATABLE READ`, or `SERIALIZABLE` defines how the transaction observes concurrent work and the corresponding guarantees.

Note that identical isolation-level names do not guarantee identical behavior across PostgreSQL, MySQL, SQL Server, or Oracle. When a consistent report is required, verify the semantics of **the engine you are using**.

## 4. Why Is the Snapshot the Decisive Factor in Report Consistency?

In DBMSs using **Multi-Version Concurrency Control (MVCC)**, multiple versions of a row can coexist in the system for a time. Rather than always reading the latest version just written by another transaction, the database can pick the version matching the reading transaction's snapshot.

Example:

~~~text
Initial version:                A = 100, B = 100
Write transaction commits:      A = 70,  B = 130

Snapshot before commit:         sees A = 100, B = 100
Snapshot after commit:          sees A = 70,  B = 130
Two SELECTs on two snapshots:   may see A = 100, B = 130
~~~

A pinned snapshot lets multiple queries read the same logical picture. However:

- A snapshot is a picture of **data inside the database** at a point consistent with engine semantics; it does not freeze clocks, caches, external APIs, or the state of other services.
- A consistent snapshot can be **older than the moment the response is returned**.
- Long-running reads can force the database to retain old row versions longer, increasing storage and cleanup overhead.
- If the application opens multiple transactions or uses different connections per query, you cannot assume the queries share the same snapshot.

Report consistency is not merely each row having valid types or each `SELECT` succeeding. It lies in **the relationships among the facts being read**.

### Reading at one point is not completely equivalent to SERIALIZABLE

In PostgreSQL, `REPEATABLE READ` fits many reports needing a consistent snapshot. `SERIALIZABLE` aims for a stronger guarantee: transaction outcomes must match a valid serial execution order. The DBMS may detect conflicts and abort a transaction with a serialization error to preserve that promise.

For read-only transactions, the goal is usually producing a stable report. When a report needs serializable semantics because its result depends on relationships with concurrent write transactions, consider:

~~~sql
-- PostgreSQL: read-only transaction, SERIALIZABLE level.
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
SET TRANSACTION READ ONLY;

SELECT COUNT(*) FROM reservations WHERE event_id = 10;
SELECT SUM(amount_cents) FROM payments WHERE event_id = 10;

COMMIT;
~~~

The application still needs a retry policy if the transaction is aborted due to a serialization failure. PostgreSQL also supports `SERIALIZABLE READ ONLY DEFERRABLE` for reporting tasks that can wait to acquire a safe snapshot:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
SET TRANSACTION READ ONLY;
SET TRANSACTION DEFERRABLE;

-- The transaction may wait on its initial snapshot acquisition.
SELECT COUNT(*) FROM reservations WHERE event_id = 10;

COMMIT;
~~~

In this mode, the engine can wait until a safe snapshot is available and then avoid some of the overhead and conflicts typical of serializable processing. `DEFERRABLE` is only meaningful for PostgreSQL's supported read-only serializable mode; it is not a general safety switch for all transactions.

## 5. What Does a Read-Only Transaction Forbid?

The answer depends on **the DBMS, the enabled mode, and the type of object accessed**.

In PostgreSQL, a `READ ONLY` transaction rejects statements that could modify persistent data objects within the prohibited scope, such as `INSERT`, `UPDATE`, `DELETE`, or `MERGE` on regular tables; many DDL commands and some row-locking commands are also disallowed in this mode.

~~~sql
-- PostgreSQL
BEGIN READ ONLY;

SELECT COUNT(*) FROM orders;
-- Valid: reads data.

UPDATE orders
SET status = 'CANCELLED'
WHERE id = 5001;
-- Error: cannot execute UPDATE on a regular table
-- in a READ ONLY transaction.

ROLLBACK;
~~~

After an SQL error inside a PostgreSQL transaction, the transaction usually enters a failed state and requires `ROLLBACK` before continuing on that connection. Hence the example above does not run further queries and `COMMIT`.

**Intentional exceptions exist.** For example, PostgreSQL permits certain data operations on temporary tables inside a read-only transaction; thus saying `READ ONLY` "cannot change any state in the session" is inaccurate. Modifying session variables, cursors, buffers, statistics, and internal operations does not necessarily fall under the same restriction as modifying persistent business data.

### Never equate SQL starting with SELECT to a pure read operation

A `SELECT` statement can invoke a user-defined function, read from external sources, or trigger other side effects within system limits.

~~~sql
SELECT some_application_function(:input);
~~~

Seeing the word `SELECT` alone does not prove `some_application_function` is pure and side-effect-free. If the function tries to write to a regular table inside a PostgreSQL read-only transaction, the database can reject that write. Yet the database's read-only mode **cannot recall an HTTP request, email, or external change** made by an extension function or application layer.

When zero side effects must be guaranteed, inspect the entire **actual call path**: stored procedures, foreign data wrappers, extensions, callbacks, caches, external APIs, and application code.

### "No business data writes" does not mean "zero disk write I/O"

Reading data can cause the database to update buffers, statistics, operational traces, transaction metadata, or spill temporary files to sort/hash large datasets. Application logs, audits, or query logs may also be written. Specific mechanics vary by engine and configuration.

Thus, a read-only guarantee governs **which data mutations are allowed inside the transaction**, not a hardware promise that no disk writes occur.

## 6. Read-Only Does Not Mean Lock-Free

A common misconception: "A read-only transaction doesn't modify rows, so it definitely takes no locks and blocks nobody." That is false.

In PostgreSQL, a plain `SELECT` acquires a relation lock (`ACCESS SHARE`) on the accessed table. This lock is compatible with normal row reads and writes, yet conflicts with certain DDL commands requiring `ACCESS EXCLUSIVE`, such as some forms of `ALTER TABLE`.

Conceptual example:

~~~text
Session A:
BEGIN READ ONLY;
SELECT * FROM large_table LIMIT 100;
-- Transaction remains open.

Session B:
ALTER TABLE large_table ADD COLUMN note TEXT;
-- May wait on the lock Session A has not released.

Session A:
COMMIT;
-- Releases Session A's lock.
~~~

Session A needs no `UPDATE` to create blocking. What matters is that a transaction can **hold locks until it ends**.

Beyond relation locks, read-only transactions indirectly affect MVCC systems:

- A long-lived snapshot can delay reclamation of old row versions, increasing storage size or cleanup work.
- A heavy query can consume substantial CPU, memory, I/O, and execution resources, competing with write operations.
- On a read replica, long-running read-only queries can conflict with applying changes from the primary or be subject to replica query-cancellation policies.

Therefore, "read-only" does not mean "free," "lockless," "zero latency impact," or "safe to hold open arbitrarily long."

## 7. Read-Only Does Not Freeze Data

While a reporting transaction is open in read-only mode, **other transactions can still write** if isolation and locking permit. Data "currently being viewed" can be stale compared to reality milliseconds later.

Distinguish three concepts:

| Concept | Question it answers | What must not be inferred |
| --- | --- | --- |
| Read-only | Is this transaction allowed to write data in the prohibited scope? | Says nothing about changes made by other transactions. |
| Consistent snapshot | Are the reads observing the same logical state? | Does not mean that state is the latest at response time. |
| Freshness | How close is the read data to current real-world state? | Does not automatically guarantee multiple reads share one snapshot. |

For instance, a `REPEATABLE READ READ ONLY` transaction started at 10:00:00 can still read the same snapshot at 10:00:10. Its report is consistent with the snapshot time, yet 10 seconds behind write transactions that committed in the meantime.

A system reading from an asynchronous replica can also see data older than the primary due to replication lag. A read-only configuration **does not turn a replica into an immediately up-to-date data source**.

### Choosing freshness or a stable snapshot?

Many cases do not require both at maximum strength. For example:

- Order detail page: usually wants near-current data; a simple query on an appropriate read source may suffice.
- Multi-query statistical table: may prioritize internal consistency across numbers over absolute recency.
- Credit approval or inventory deduction decision: must never rely solely on a read-only read and assume data stays valid at write time; the write decision step needs dedicated concurrency control.

You cannot solve everything by always using read-only. Clarify **when correctness is needed** and **whether you are reading to display or reading to decide a data mutation**.

## 8. Reading to Decide a Write: A Boundary You Cannot Skip

Suppose an application checks stock availability in a read transaction, closes that transaction, and opens a new transaction to create an order:

~~~text
T1 (READ ONLY):
    Read stock = 5
    Conclude 4 items can be sold
    COMMIT

T2 (READ WRITE, another session):
    Sell 4 items
    COMMIT

T3 (READ WRITE, first session):
    Based on T1's conclusion, sell another 4 items
    COMMIT if no safeguard exists
~~~

T1's read transaction wrote nothing, yet its "in stock" conclusion **expired** by T3. Nothing in read-only mode reserves those 4 items for the subsequent transaction.

A safe design turns **check + change** into a conditional operation within the same write transaction:

~~~sql
-- PostgreSQL example, an actual write transaction.
BEGIN;

UPDATE inventory
SET stock = stock - 4
WHERE sku = 'SKU-1'
  AND stock >= 4
RETURNING stock;

-- Create the order line only if UPDATE returns exactly one row.
-- If zero rows returned, reject the order or ROLLBACK.

COMMIT;
~~~

Here, the write operation bears responsibility for resolving contention. A `CHECK (stock >= 0)` constraint can further protect the inventory invariant. Results read in a prior read-only transaction are helpful for display or hints, **not a substitute for validation at write time**.

This is also why you should never use a read-only transaction as a way to "reserve" a resource. If business logic requires holding a seat, quota, or funds, there must be a write operation designed to record that reservation.

## 9. How Does Read-Only Differ Across Database, Driver, and Framework?

Java/Spring applications commonly use this annotation:

~~~java
@Service
public class AccountReportService {
    private final JdbcTemplate jdbc;

    public AccountReportService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(
        readOnly = true,
        isolation = Isolation.REPEATABLE_READ
    )
    public long totalOfTwoAccounts(long firstId, long secondId) {
        Long first = jdbc.queryForObject(
            "SELECT balance_cents FROM accounts WHERE id = ?",
            Long.class, firstId
        );
        Long second = jdbc.queryForObject(
            "SELECT balance_cents FROM accounts WHERE id = ?",
            Long.class, secondId
        );

        if (first == null || second == null) {
            throw new IllegalStateException("Account has no balance");
        }
        return Math.addExact(first, second);
    }
}
~~~

This snippet illustrates the goal of **multiple reads inside one transaction**. In PostgreSQL, `REPEATABLE READ` provides one transaction snapshot for normal queries within that transaction scope.

However, `@Transactional(readOnly = true)` must be understood layer by layer:

1. **Spring transaction abstraction:** propagates read-only intent to the transaction manager and managed resources. Some transaction managers treat this as a *hint*, not a barrier blocking all write methods.
2. **Persistence provider/ORM:** for instance, a Hibernate integration may adjust flush mode or dirty-checking policy to optimize reads; exact mechanics and scope depend on version/integration.
3. **JDBC driver:** when configured by the transaction manager, `Connection.setReadOnly(true)` passes a hint or mode flag to the driver; how the driver applies it is implementation-specific.
4. **Database server:** only if read-only mode is actually activated on the server's session/transaction will the engine itself reject writes prohibited by its mode.

Therefore, **a read-only annotation cannot be treated as an access-control mechanism or absolute proof that SQL writes will be rejected**. It can aid performance and convey intent, yet behavior must be verified against your specific DBMS and transaction manager.

### Proxy boundaries and actual transactions

With standard Spring transaction proxies, directly calling a `@Transactional` method from another method **on the same object** (*self-invocation*) can bypass the proxy. The annotation may then fail to open a new transaction as intended.

~~~java
@Service
public class ReportService {
    public void runJob() {
        // Internal call may bypass the @Transactional proxy.
        readSnapshot();
    }

    @Transactional(readOnly = true)
    public void readSnapshot() {
        // ...
    }
}
~~~

Ensure the method is invoked through the actual transaction management mechanism; otherwise, multiple queries may execute in separate implicit transactions. This proxy behavior is why an annotation that looks right in source code is not sufficient proof that reads share one snapshot.

### What if already inside a write transaction?

If a read-only method joins an **existing transaction** (e.g., `REQUIRED` propagation), the inner method's read-only attribute does not necessarily convert the already-open write transaction into read-only. The outer transaction's policy and the active transaction manager determine the effective scope. Never deduce that every separately annotated method is protected by the database as an independent transaction.

Conversely, a slow read method calling other services can inadvertently extend the transaction's lifetime, holding snapshots and locks longer than desired.

## 10. Read Lifecycle in an Application: Begin, Use, End

A read-only transaction must be managed like a resource with a clear lifetime.

### Starting

Establish the transaction boundary before queries that need the same snapshot. Choose `READ COMMITTED` if each query may read fresh state; choose an appropriate pinned snapshot if a report requires multiple mutually consistent reads.

~~~sql
-- PostgreSQL: establish one consistent snapshot for multiple queries.
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SET TRANSACTION READ ONLY;

SELECT id, status FROM orders WHERE id = 5001;
SELECT order_id, product_id, quantity
FROM order_items
WHERE order_id = 5001;

COMMIT;
~~~

`SET TRANSACTION` commands must be issued before the transaction runs queries or data operations that restrict changing transaction settings. When using a framework, configure via the transaction manager instead of sending ad-hoc `SET` commands mid-flight.

### During reading

A query may take several seconds or return millions of rows. During that interval, the session may hold a transaction, snapshot, cursor, or execution resources. Configure timeouts and result-size limits appropriately; batched reads and export designs must account for snapshot age.

### Ending on success

Send `COMMIT` and ensure resources are closed/returned to the pool. For a read-only transaction, `COMMIT` does not imply data changes were written, yet it cleanly terminates the transaction. In Java, use a transaction manager or `try/finally` at the JDBC layer to ensure the connection and required state are restored.

### Ending on error

If an SQL statement fails, the transaction is aborted, or a timeout triggers, roll back and release the connection. For example, in PostgreSQL after an error inside a transaction, subsequent queries generally cannot run normally until the failed transaction is rolled back.

### Never hold a transaction open across user think time

Avoid opening a transaction when rendering a page and keeping it open while waiting for the user to click "Confirm." By the time the user responds, the snapshot is stale, resources are tied up, and the decision may no longer be valid. Close the read transaction once data is fetched, then re-verify inside a proper write transaction when the user actually triggers the action.

## 11. How Does Reading from a Read-Only Replica Differ from a Read-Only Transaction?

Both mechanisms use the phrase "read-only," yet they operate at different scopes.

A **read-only transaction** is a transaction-scoped mode. It defines what that transaction may do on the connected server, and can be used right on the primary if supported by the DBMS.

A **read-only replica** is a node or endpoint operated to serve queries rather than accept business writes the way the primary does. A replica applies logs or change streams from the primary, so its state continues advancing over time.

| Question | READ ONLY transaction on primary | Reading from an async replica |
| --- | --- | --- |
| Can it block writes from the running transaction? | Yes, per DBMS mode | Usually yes, by role/endpoint configuration |
| Is data guaranteed as fresh as the primary? | Depends on snapshot and read timing | No; the replica can lag |
| Do multiple queries definitely share one snapshot? | Only when isolation/snapshot mechanism guarantees it | Also must select appropriate isolation |
| Are there query and snapshot costs? | Yes | Yes, plus potential conflicts with log/change replay |
| Does it replace concurrency checks in write transactions? | No | No |

For example, right after a payment succeeds on the primary, immediately querying a replica to check transaction status might temporarily show `PENDING` if the replica has not yet received the new commit. A read-only transaction on a replica does not guarantee *read-your-writes* from the primary.

When business logic requires **immediately reading back what was just written**, use an appropriate routing/consistency mechanism: reading from the primary, waiting for the replica to catch up to a known log position, or another system-supported mechanism. You cannot infer that guarantee from a read-only label.

## 12. DBMSs Do Not Share One Universal Read-Only Syntax

The SQL shown in this lesson primarily targets PostgreSQL. Other DBMSs have different mechanisms; never copy commands without checking the dialect.

| DBMS | Representative syntax/mechanism | Notes |
| --- | --- | --- |
| **PostgreSQL** | `BEGIN READ ONLY` or `SET TRANSACTION READ ONLY` | Enforced by database per its rules; isolation determines snapshot. |
| **MySQL/InnoDB** | `START TRANSACTION READ ONLY` | Can optimize read transactions; temporary-table exceptions and snapshot details depend on InnoDB/configuration. |
| **Oracle Database** | `SET TRANSACTION READ ONLY` | Aims for a consistent snapshot across queries in the transaction; syntax and timing follow Oracle rules. |
| **SQL Server** | Combine isolation like `SNAPSHOT` (when enabled), permissions, and DB/replica settings | No direct `BEGIN READ ONLY` transaction syntax identical to PostgreSQL; separate non-write enforcement from snapshot needs. |
| **SQLite** | Open connection in read-only mode or configure `PRAGMA query_only` for appropriate operations | Locking, snapshot, and journal/WAL mechanics differ from PostgreSQL; `BEGIN` has no universal read-only modifier. |

In MySQL/InnoDB, `REPEATABLE READ` is commonly used for consistent nonlocking reads, yet interactions with locking reads, autocommit, and other query forms differ; check exact workload behavior. In Oracle, read-only transactions also have distinct semantics. The table above contrasts **mechanisms**—it does not claim all engines give identical guarantees from one SQL statement.

## 13. Read-Only Is Not a Security Mechanism Replacing Access Control

A service using `@Transactional(readOnly = true)` may still run with a database account granted `INSERT`, `UPDATE`, and `DELETE`. If another code path opens a write transaction or bypasses the annotation, that account can write.

If the system requirement is **"the reporting service must never be able to modify business tables,"** add privilege-level controls:

~~~sql
-- PostgreSQL: illustrative example for privilege configuration.
-- A DBA must audit existing privileges, schemas, views,
-- routines, and default privileges before applying.

GRANT CONNECT ON DATABASE reporting_db TO report_reader;
GRANT USAGE ON SCHEMA public TO report_reader;
GRANT SELECT ON TABLE accounts, orders TO report_reader;
~~~

These `GRANT` statements **only illustrate permitted read privileges**; they do not automatically revoke write privileges already granted directly or inherited from other roles. Enforcing true read-only privileges also requires auditing role memberships, ownership, routines, default privileges, and related schemas. Never deploy this example verbatim into production without reviewing your privilege policy.

A layered defense model may combine:

1. **Application design:** reporting methods never invoke unintended write paths.
2. **Framework hint/read-only mode:** reduces unintended flushes and optimizes access paths.
3. **DB read-only transaction:** rejects prohibited writes at the transaction level.
4. **Least-privilege role:** restricts write capability even if transaction mode is misconfigured.
5. **Appropriate reporting endpoint/replica:** separates query load when architecture and data requirements allow.

These control layers complement one another, yet do not replace holistic security design—especially when stored procedures or external system access are involved.

## 14. Performance: Reading Without Writing Still Has Costs

Read-only transactions can help a DBMS or ORM apply optimizations, yet **there is no guarantee every query will be faster**.

### Potential benefits

- Some engines can reduce write-transaction bookkeeping when they know upfront the transaction will not modify data.
- ORMs may skip flushes or dirty checking in suitable configurations.
- A consistent snapshot avoids having the application stitch together unsynchronized read results.
- Reading from a dedicated node/endpoint can offload part of the query traffic from the primary.

### Costs that still remain

- CPU for filtering, joins, sorting, aggregation, JSON encoding, and network transfer.
- Read I/O and potential write I/O for temp files or operational logs.
- Memory for intermediate results, hash joins, sorts, and buffers.
- Relation locks, snapshots, and metadata to manage.
- Holding MVCC row versions longer if the read transaction runs long.
- Latency from resource contention or replication conflicts.

A read-only transaction scanning 10 million rows to export a report can impose far heavier load than a write transaction updating one row. Performance must therefore be evaluated by data volume, queries, indexes, execution plans, transaction duration, and server configuration—not merely by a read-only label.

### Long read-only transactions can indirectly slow down writes

In PostgreSQL, an old open snapshot can delay reclaiming certain dead row versions (*dead tuples*) that the transaction might still need to see. As update transactions keep creating new versions, tables and indexes can bloat, raising read/write costs.

This does not mean every read-only transaction causes noticeable bloat. Risk grows with long transactions, high update rates, large datasets, or suboptimal autovacuum tuning. Therefore, bounding transaction lifetime is part of reliable report design.

## 15. Design Example: Consistent Order Report

Suppose an endpoint must return:

- Order status.
- Total amount from order items.
- Total payments captured.
- Remaining balance due.

Values may be updated concurrently by other transactions. Designing the read-only report should answer three questions before coding:

**First: do the numbers need the same snapshot?** If this is merely a near-real-time dashboard, the application may accept values sampled slightly apart and display a timestamp. If it is a reconciliation report, consistent values from a single snapshot are usually required.

**Second: how fresh must the data source be?** A status view immediately after payment succeeds may need the primary to avoid replication lag; an hourly summary report may tolerate slightly older data.

**Third: does the report flow trigger any write?** If exporting must record "last exported at," that is a business state mutation. Separate it into an independent write transaction by design or redefine the workflow; never quietly assume it belongs inside the read-only transaction.

A consistent read transaction in PostgreSQL:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SET TRANSACTION READ ONLY;

SELECT id, status, customer_id
FROM orders
WHERE id = :order_id;

SELECT COALESCE(SUM(quantity * unit_price_cents), 0)
       AS total_items_cents
FROM order_items
WHERE order_id = :order_id;

SELECT COALESCE(SUM(amount_cents), 0)
       AS total_paid_cents
FROM payments
WHERE order_id = :order_id
  AND status = 'CAPTURED';

COMMIT;
~~~

In this case, the results observe the same PostgreSQL snapshot. Yet whether the totals are business-accurate still depends on pricing rules, discounts, refunds, taxes, currencies, and invariants enforced by the schema and write transactions. **A consistent snapshot does not replace accurate business definitions.**

A single aggregate query can be used if simpler and appropriate. With one statement, many DBMSs provide statement-level snapshot consistency under the corresponding isolation level, reducing the need to hold a transaction open across multiple round trips.

## 16. Easily Misunderstood Cases

### "Read-only needs no COMMIT or ROLLBACK"

Incorrect at the lifecycle management level. Even without durable writes, the transaction still holds resources and state. An unclosed transaction can exhaust the connection pool or delay cleanup.

### "Read-only always returns the same result when re-running SELECT"

Incorrect. In PostgreSQL `READ COMMITTED`, two `SELECT` statements in the same read-only transaction can see different commits. Use an appropriate isolation level/snapshot if repeatable results are required.

### "Read-only guarantees reading the latest data"

Incorrect. `REPEATABLE READ` can hold an older snapshot; an async replica can lag behind the primary. Freshness is a separate requirement.

### "Read-only cannot take locks or slow down writers"

Incorrect. A plain `SELECT` acquires relation locks, long snapshots hinder MVCC garbage collection, and heavy queries contend for CPU/I/O.

### "The application marked readOnly, so SQL writes are definitely blocked"

Not guaranteed. Framework hints, driver modes, and DBMS enforcement are distinct layers. When privilege restriction is mandatory, configure database-level permissions and verify actual behavior.

### "Not modifying business tables means no side effects"

Incorrect. Sending messages, writing logs, making HTTP calls, mutating caches, or operating on temporary objects can occur outside a read-only transaction's restrictions.

### "Data read in a read-only transaction can safely decide writes anytime later"

Unsafe. Once the read transaction ends, other transactions can update state. Write decisions must enforce conditions inside the corresponding write transaction, such as via unique constraints, conditional updates, locks, or serializable isolation when appropriate.

### "SERIALIZABLE READ ONLY is always fast and never needs error handling"

Incorrect as a general rule. Serializable can incur overhead and raise serialization failures; PostgreSQL's `DEFERRABLE` option is specifically for serializable read-only transactions willing to wait for a safe snapshot. You still must handle timeouts, query cancellations, connection errors, and other failures.

## 17. Choosing the Right Read Mode for Each Need

| Need | Reasonable starting point | Additional aspects to control |
| --- | --- | --- |
| Read one field of one record for display | One short `SELECT`; autocommit may suffice | Read source and appropriate freshness |
| Dashboard with several relatively independent metrics | Short read queries | Document lag / potential timestamp skew |
| Report needing multiple tables at one point in time | Read-only transaction with suitable transaction snapshot | Snapshot duration, timeouts, and data volume |
| Report needing strong serializability with write transactions | Serializable read-only per engine capabilities | Retries/deferrable and wait cost |
| Read from replica to offload primary | Connection routed to read-only replica | Replication lag, read-your-writes, failover |
| Check condition before deducting stock / transferring money | Verify directly inside the write transaction | Conditional update/lock/constraints; idempotency |
| Reporting service forbidden from mutating business data | Least-privilege DB role + appropriate read-only mode | Audit roles, stored routines, external call paths |
| Very large data export | Designed batching/cursors and clear execution bounds | Overly long snapshots, resources, cross-batch consistency |

### Pre-implementation thought process

1. **Define the read goal:** do you need the latest state, a consistent snapshot, or a read that informs a business decision?
2. **Choose the scope:** one statement, one multi-statement read transaction, or multiple batches with separate checkpoints.
3. **Select isolation per DBMS:** verify whether the isolation level pins snapshots per statement or per transaction.
4. **Enforce read-only at the right layers:** code intent, transaction manager, DB server, and access privileges if needed.
5. **Design the end point:** close the transaction immediately after fetching required data, handling errors, timeouts, and cancellations.
6. **Pick the right read source:** primary vs. replica and freshness guarantees if required by business rules.
7. **Never reuse stale read conclusions as guarantees for writes:** verify conditions inside the write transaction with proper concurrency control.

## Conclusion

**A read-only transaction is a constraint limiting the mutation rights of that running transaction itself; it is not a promise that the entire database stops changing.** Multi-query consistency depends on isolation and snapshots, freshness depends on read timing and data source, and operational impact depends on locks, MVCC, resources, and transaction lifetime.

From a lifecycle perspective, a read-only transaction still needs to **start with explicit configuration, execute queries within a bounded scope, and finish with commit or rollback**. For business correctness, combine read-only mode with database privileges, concurrency control, consistent data modeling, and side-effect boundaries. Only by understanding the exact scope of the "no-mutation" promise do you know what it guarantees and what else must be designed explicitly.
