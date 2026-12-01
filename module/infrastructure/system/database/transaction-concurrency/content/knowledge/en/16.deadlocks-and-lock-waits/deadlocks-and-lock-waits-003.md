# Deadlocks Caused by Acquiring Locks in Different Orders

In a system with many concurrent transactions, a transaction may have to wait for a lock held by another transaction. Waiting is normal: the DBMS must ensure that conflicting operations do not corrupt data. However, if transactions hold different locks and wait for one another, the system can fall into a **deadlock**.

A very common cause is transactions acquiring the same set of locks in different orders. For example, transaction A locks account 1 and then needs account 2, while transaction B locks account 2 and then needs account 1. A must wait for B, and B must wait for A. Neither side can proceed to release its lock.

A key preventive measure is enforcing a consistent lock acquisition order across all code paths that may contend on the same resources. If multiple accounts must be locked, every transaction locks them in ascending `account_id` order. If there are multiple resource types, the system needs a total order across lock types and their identifiers.

## 1. How Does a Deadlock Form?

A transaction typically holds locks until it ends or until the point when the DBMS releases locks according to that lock type's semantics. If another transaction requests a conflicting lock, it must wait.

A single waiting condition is not yet a deadlock. A deadlock occurs when transactions form a wait cycle: each transaction holds a resource needed by the next transaction, and the last transaction waits for a resource held by the first transaction.

Example with two account rows:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
);

INSERT INTO accounts (account_id, balance)
VALUES
    (1, 500.00),
    (2, 300.00);
~~~

Transaction A transfers money from account 1 to account 2. Transaction B transfers money in the reverse direction.

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Locks row for account 1 | |
| 2 | | Locks row for account 2 |
| 3 | Requests lock on account 2 and must wait for B | |
| 4 | | Requests lock on account 1 and must wait for A |
| 5 | Waits for B | Waits for A |

Neither transaction can make progress on its own. A cannot release the lock on account 1 before finishing; B cannot release the lock on account 2 before finishing either. The DBMS must detect the wait cycle and choose one transaction as the victim to break the deadlock.

### Wait-For Graph

The DBMS can represent wait conditions using a wait-for graph:

~~~text
Transaction A  ---- waits for lock ---->  Transaction B
      ^                                         |
      |                                         |
      +------------ waits for lock -------------+
~~~

An edge A → B means A is waiting for a resource held by B. When a cycle exists, such as A → B → A, the system has a deadlock.

With more transactions, the cycle can be longer:

~~~text
A -> B -> C -> D
^               |
|_______________|
~~~

The core condition remains an unresolvable circular wait dependency. The DBMS typically tracks lock requests and detects cycles within its lock management structures.

## 2. Why Does Different Lock Acquisition Order Cause Deadlocks?

Suppose two transactions both need to update two accounts:

- A acquires account 1 first, then account 2.
- B acquires account 2 first, then account 1.

Each transaction holds its first lock while waiting for the second lock. When the two requests overlap at the right moment, a wait cycle forms.

If both A and B acquire account 1 first and then account 2, one transaction acquires the lock on account 1 first. The other transaction must wait right at the first lock, before it holds any lock in the required resource set. The winning transaction can acquire account 2 next, finish, and commit; only then does the waiting transaction proceed.

Illustration:

~~~text
Inconsistent order:

A: lock(1) -> lock(2)
B: lock(2) -> lock(1)

Can form a wait cycle A <-> B.


Consistent order:

A: lock(1) -> lock(2)
B: lock(1) -> lock(2)

One side waits right at lock(1); no wait cycle forms between these two transactions.
~~~

Consistent ordering does not eliminate every deadlock in the system. A transaction may still lock tables, indexes, parent rows, child rows, or other resources in inconsistent orders. However, a global ordering rule eliminates a very common class of deadlock causes.

## 3. Prevention Through Consistent Lock Ordering

The fundamental approach is to define a total order over lockable resources. Every transaction must request locks in that order.

Example with accounts:

~~~text
Locking order:
ascending account_id

Need to lock account 17 and account 42:
1. Lock account 17
2. Lock account 42
3. Perform transfer
4. Commit
~~~

If a transaction processes a dynamic set of IDs, normalize and sort the list before acquiring locks. Do not rely on input order from HTTP requests, JSON arrays, HashSets, or collections that do not guarantee ordering.

### Safer Money Transfer Example

One illustrative approach in PostgreSQL is locking both rows in ascending `account_id` order:

~~~sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- After both rows are locked:
-- check source account balance,
-- compute transfer amount, and update both accounts.

UPDATE accounts
SET balance = balance - 50.00
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 50.00
WHERE account_id = 2;

COMMIT;
~~~

A transaction transferring in the opposite direction must also lock account 1 before account 2, even though account 1 is the destination and account 2 is the source. Lock order is determined by resource identifiers, not by the business direction of the transfer.

Row-locking syntax and how the DBMS enforces ordering differ across engines. The example above uses PostgreSQL syntax; for other database engines, verify locking reads, `ORDER BY`, and lock acquisition behavior against the engine's documentation. If strict guarantees are needed in cross-DBMS code, you can acquire locks one ID at a time in sorted order using separate statements within the same transaction.

### Do Not Confuse Update Order with Lock Acquisition Order

Writing two UPDATE statements in ascending `account_id` order may help, but it does not always prove the internal lock order inside the DBMS. The optimizer may choose its own access path and processing order for a multi-row update statement.

If the correctness of the protocol depends on lock order, explicitly lock the rows in the predefined order, or use a DBMS mechanism with a clear contract for locking reads. Then verify the behavior on the actual DBMS and execution plan.

## 4. Lock Order Must Be Consistent Across All Code Paths

A rule is only effective if every transaction that can contend on the same resources obeys it.

Suppose the transfer API locks accounts in ascending order, while a reconciliation batch job locks accounts in the order read from a file. The batch job can still deadlock with the API.

Code paths that must share the same convention may include:

- Transfer, refund, or balance adjustment APIs.
- Aggregation or reconciliation batch jobs.
- Message-processing workers.
- Stored procedures and triggers.
- Data administration tasks.
- Other services sharing the database.
- Transactions updating multiple related resource types.

You should not fix only the first piece of code where a deadlock was observed and assume the problem is solved. Trace all code paths that acquire locks on the same resource set.

### Defining Order Across Multiple Resource Types

When a transaction locks multiple object types, you can define an order first by type, then by ID:

~~~text
1. Lock tenant row
2. Lock account rows in ascending account_id order
3. Lock invoice rows in ascending invoice_id order
4. Lock ledger rows in ascending ledger_id order
~~~

Every processing path must follow the same order. If one transaction needs to lock `account` then `invoice`, while another transaction locks `invoice` then `account`, deadlocks can still happen even if each ID group is sorted.

The rule must cover all resources that may be locked inside the transaction, including locks acquired indirectly via foreign keys, unique indexes, triggers, or auxiliary statements.

## 5. Locking Multiple Rows from a Dynamic List

Many business operations do not know in advance which rows need updating. For example, merging two user groups may need to lock multiple accounts, or a job may need to update all orders belonging to a group.

You should:

1. Determine the set of IDs to operate on.
2. Deduplicate the IDs.
3. Sort by a stable identifier key.
4. Acquire locks in that order within the same transaction.
5. Verify the number of rows actually found and their current states.
6. Apply changes and commit.

Pseudocode:

~~~text
ids = findResourceIdsForOperation()
ids = distinct(ids)
ids = sortAscending(ids)

begin transaction

for id in ids:
    row = select row by id for update
    if row does not exist:
        handle missing resource
    else:
        keep lock and continue

validate business rules
apply all changes
commit
~~~

This is pseudocode describing the protocol, not SQL syntax. In an application, locking rows one by one can introduce many round trips. If the DBMS supports a locking read with an explicit ordering guarantee, you can lock multiple rows in one statement to reduce round trips. Measure the cost and verify actual lock ordering.

If the ID set is computed from a query whose results can change while the transaction runs, consider the isolation level and predicate protection. Sorting the already-found IDs does not by itself prevent a new row from appearing within the query range.

## 6. Indexes and Access Paths Can Affect Deadlocks

Indexes help the DBMS locate rows faster, but the execution plan also affects how the engine accesses and locks resources.

For example, two UPDATE statements operate on the same set of rows, yet the optimizer picks two different access paths. One traverses index A then index B; the other traverses index B then index A. In some cases, locks on rows, index records, or pages are acquired in different orders and form a wait cycle.

Several points to watch:

- UPDATE/DELETE without an appropriate index may scan and inspect more rows than expected.
- Secondary indexes must be maintained when indexed column values change.
- Foreign keys and unique constraints can cause the DBMS to inspect or lock additional resources.
- Triggers can update other tables and expand the transaction's lock set.
- Changes in statistics or indexes can cause execution plans to change.
- Index hotspots can cause latch contention; latch contention and transaction deadlocks are two different issues.

Appropriate indexes usually reduce lookup work and contention scope, but they do not replace lock ordering rules. Do not rely on whatever execution plan happens to be chosen today as a business synchronization protocol.

## 7. Deadlocks Can Occur Outside Row Locks

Two-account examples typically illustrate row locks, but the resources causing a deadlock can be:

- Row/key locks.
- Table locks or partition locks.
- Index records or key ranges.
- Gap/next-key locks in InnoDB.
- Key-range locks in SQL Server.
- Advisory/application locks.
- Resources related to foreign keys or unique indexes.
- Various other internal resources managed by the DBMS.

Consistent lock ordering should be understood at the business resource level, while also inspecting deadlock graphs to see which resources the DBMS actually recorded.

Not every waiting state is a deadlock. A transaction can wait a long time because another transaction holds a lock for a long time, yet without a wait cycle that is merely a lock wait. Conversely, a deadlock can be detected and broken so quickly that the user only sees a transaction error.

## 8. How the DBMS Detects and Handles Deadlocks

Database engines typically detect deadlocks by checking the wait-for graph or an equivalent mechanism. When a cycle is detected, the DBMS selects one transaction as the victim to break the wait cycle.

Typically, the DBMS considers factors such as:

- Amount of work the transaction has performed.
- Estimated rollback cost.
- Transaction priority.
- Number of locks held.
- Engine-specific victim selection policy.

Do not rely on assumptions that the earlier-started transaction always wins or that the smaller transaction is always aborted. Victim selection rules depend on the DBMS and configuration.

### After Being Chosen as the Victim

The chosen transaction receives a deadlock error. The application needs to:

1. Identify the error using the driver's error code/SQLSTATE.
2. Return the transaction to a valid state via rollback as required by the DBMS.
3. If business logic permits, start a new transaction and retry the entire operation.
4. Bound retry attempts and add backoff/jitter.
5. Log occurrences to detect recurring deadlock patterns.

Rollback scope on deadlock varies across DBMSs. PostgreSQL marks the transaction as failed after a deadlock and requires rolling back the transaction; InnoDB typically selects and rolls back the entire victim transaction; SQL Server typically rolls back the victim transaction; Oracle may roll back the statement causing the deadlock and return ORA-00060, so applications must follow Oracle's transaction state and guidance. A portable handling pattern is to roll back the current transaction and decide whether to retry the entire business operation in a new transaction.

### Some Common Error Codes

| DBMS | Common Error Code | Meaning |
|---|---|---|
| PostgreSQL | SQLSTATE 40P01 | Deadlock detected |
| MySQL InnoDB | Error 1213 / SQLSTATE 40001 | Deadlock found; transaction rolled back |
| SQL Server | Error 1205 | Transaction was chosen as the deadlock victim |
| Oracle | ORA-00060 | Deadlock detected while waiting for resource |

Drivers may present errors in various formats. Classify errors using stable error codes provided by the DBMS/driver, rather than matching message strings alone.

## 9. How Does a Deadlock Differ from a Lock Timeout?

Both deadlocks and lock timeouts can prevent a SQL statement from completing, but their causes differ.

| Criterion | Deadlock | Lock Timeout |
|---|---|---|
| Cause | A wait cycle exists between transactions | A transaction waits for a lock beyond the configured limit |
| Wait cycle exists? | Yes | Not necessarily |
| DBMS handling | Detects cycle and picks a victim | Cancels or errors the operation/transaction depending on DBMS and config |
| Mitigation | Fix lock acquisition order, reduce scope/hold time, handle retries | Reduce lock hold time, reduce contention, tune timeout purposefully |
| Retryable? | Usually yes if operation is safe and entire transaction is retried | Depends on error, transaction state, and business logic |

Increasing lock timeout does not solve deadlocks. It only changes how long a session waits before erroring in timeout scenarios. Deadlocks can be detected as soon as the DBMS identifies a wait cycle.

## 10. Money Transfer Example with Consistent Lock Ordering

A transfer transaction must ensure:

- The source account exists.
- The target account exists.
- The source balance is sufficient.
- Total money is not lost during the transfer.
- Both rows are updated in the same transaction.

PostgreSQL pattern:

~~~sql
BEGIN;

-- Lock both rows in ascending account_id order.
SELECT account_id, balance
FROM accounts
WHERE account_id IN (:source_id, :target_id)
ORDER BY account_id
FOR UPDATE;

-- Application verifies both rows exist and checks source balance.
-- Then performs conditional updates.

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Verify affected row count is 1.
-- Otherwise, roll back and return business error.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :target_id;

COMMIT;
~~~

If `source_id` is greater than `target_id`, the lock order is still the smaller `account_id` first, then the larger one. Do not lock the source first merely because it is the debited account.

In production code, handle cases where `source_id` and `target_id` are identical, `amount` is non-positive, an account does not exist, or the source update affects zero rows. If any statement or check fails, roll back the entire transaction.

If multiple transaction types also update ledger, limit, or audit rows, extend the lock ordering to cover all those resources. If a trigger or stored procedure locks unexpected resources, include it in the deadlock analysis.

## 11. When You Cannot Control All Lock Ordering

Some systems have multiple services, stored procedures, or third-party components sharing the database. Enforcing a global lock order immediately may be difficult. In such cases, consider:

### Reducing the Number of Simultaneously Locked Resources

Split large operations into smaller parts if business logic allows. Fewer rows held concurrently can reduce the chance of forming wait cycles. However, do not split a transaction if doing so breaks required business atomicity.

### Using a Guard Row or Business-Resource Lock

If multiple operations always affect the same logical resource, a guard row can serve as a synchronization point. Every transaction acquires the guard lock first before locking detail rows. This protocol must be followed by all write paths.

### Using Atomic Operations

If the business logic can be expressed as a single conditional UPDATE, the DBMS can process it directly without the application reading and locking multiple rows in complex ways.

Conditional balance deduction example:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

Check the affected row count to know whether the operation succeeded. You can add a CHECK constraint protecting non-negative balances. This approach does not solve every multi-row workflow, but it can eliminate separate read/write steps and shorten lock hold time.

### Keeping Transactions Short

Do not make HTTP calls, send emails, wait on message brokers, or wait on users while holding locks. Perform computations that do not depend on locked state before opening the transaction whenever possible; inside the transaction, only read/verify the data needing protection, update, and commit.

### Accepting Controlled Deadlocks

Even systems with well-designed lock ordering can encounter deadlocks due to internal resources, triggers, foreign keys, plan changes, or unanticipated write paths. Applications need bounded retries and deadlock graph monitoring.

## 12. Testing Deadlocks with Two Sessions

You can reproduce the issue in a test environment using two independent connections.

Setup data:

~~~sql
CREATE TABLE deadlock_demo (
    id INT PRIMARY KEY,
    value INT NOT NULL
);

INSERT INTO deadlock_demo (id, value)
VALUES (1, 100), (2, 200);
~~~

**Session A**

~~~sql
BEGIN;

UPDATE deadlock_demo
SET value = value + 1
WHERE id = 1;

-- Pause here, do not commit yet.
~~~

**Session B**

~~~sql
BEGIN;

UPDATE deadlock_demo
SET value = value + 1
WHERE id = 2;

-- Session B holds the lock on id = 2.
~~~

Continue Session A:

~~~sql
UPDATE deadlock_demo
SET value = value + 1
WHERE id = 2;

-- A waits for B.
~~~

Continue Session B:

~~~sql
UPDATE deadlock_demo
SET value = value + 1
WHERE id = 1;

-- B waits for A; the DBMS can detect the deadlock.
~~~

One transaction will receive a deadlock error and be chosen as the victim. The remaining transaction can proceed once locks are released.

### Testing After Standardizing the Order

Re-run with both sessions acquiring `id = 1` first, then `id = 2`:

~~~sql
BEGIN;

SELECT id, value
FROM deadlock_demo
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- Perform required updates.

COMMIT;
~~~

Use two separate connections and control execution order manually or with barriers in a test harness. If you run all statements sequentially on a single connection, you will not create contention.

For DBMSs that do not support the same `ORDER BY ... FOR UPDATE` syntax, acquire locks in sorted ID order using an engine-appropriate mechanism. Record which transaction waits, which resource is locked, and what error is returned. Afterward, verify that the final state remains correct.

## 13. Observing Deadlocks in Production Environments

When a deadlock occurs, a generic error message is usually insufficient to find the root cause. Collect information on:

- The transaction chosen as the victim.
- Other transactions in the cycle.
- The currently running SQL statement and earlier SQL statements that acquired locks.
- Resource type and resource identifier.
- Involved index or key.
- Isolation level.
- Transaction start time and lock hold duration.
- Execution plan if access paths may influence access order.

Monitoring tools vary by DBMS:

| DBMS | Commonly Used Observation Tools |
|---|---|
| PostgreSQL | Deadlock logs, `pg_stat_activity`, `pg_locks`, and wait event info |
| MySQL InnoDB | `SHOW ENGINE INNODB STATUS`, Performance Schema, and deadlock output |
| SQL Server | Extended Events, deadlock graph, and `system_health` session |
| Oracle | Trace files and deadlock details in diagnostic data |

View names and access privileges depend on version/configuration. Do not blindly enable full SQL logging in production if statements may contain sensitive data. Prefer correlation IDs, error codes, operation names, and sufficient resource metadata for diagnosis.

## 14. Lock Ordering Design Checklist

Before deploying a multi-resource update workflow to production, confirm:

- [ ] Have all rows/resources that the transaction may lock been listed?
- [ ] Is there a stable total order across resource types and IDs?
- [ ] Do APIs, workers, batch jobs, procedures, and triggers follow the same order?
- [ ] Are dynamic ID lists deduplicated and sorted before locking?
- [ ] Are you mistakenly relying on UPDATE statement order or execution plans to infer lock order?
- [ ] Does the transaction hold locks while calling external services or waiting on users?
- [ ] Has the flow been tested with multiple independent sessions to reproduce deadlocks?
- [ ] Does the application classify deadlocks, timeouts, and serialization failures by error code?
- [ ] Are retries bounded and do they re-run the entire transaction?
- [ ] Are external side effects protected from repeated execution?
- [ ] Are deadlock graphs or equivalent diagnostic details captured when errors occur?

Consistent lock ordering is a design rule that must be applied uniformly across all data access paths. When every transaction requests resources in the same order, they are unlikely to form wait cycles simply from acquiring locks in opposite directions. Combined with short transactions, appropriate indexes, multi-session testing, and controlled retries, the system will significantly reduce deadlocks from inconsistent lock ordering while preserving business atomicity.
