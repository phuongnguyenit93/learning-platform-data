# Why MVCC Still Needs Locks and Can Still Encounter Deadlocks

MVCC (Multi-Version Concurrency Control) allows multiple transactions to access data concurrently by maintaining multiple versions of a row. When a transaction reads data, the DBMS determines which version is visible to that transaction's snapshot. Consequently, a standard read operation can normally continue viewing a committed version while another transaction is updating a new version.

However, MVCC does not eliminate all conflicts. When two transactions modify the same row, contend for a `UNIQUE` value, check foreign key relationships, or need to protect a range of data, the DBMS must still coordinate write privileges and enforce constraints. Locks are used for those purposes. If multiple transactions hold locks in different orders, they can still form a wait cycle and cause a deadlock.

To understand MVCC properly, separate two questions:

- **Which transaction gets to see which version of the data?** This is a question of snapshots and version visibility.
- **Which transaction is allowed to modify data or protect a condition?** This is a question of locks, conflict checks, and concurrency control.

MVCC primarily improves how transactions read data versions. Locks remain necessary to coordinate write operations and consistency rules that snapshots alone cannot protect.

## 1. What Problem Does MVCC Solve?

### 1.1. Reading a Version Matching a Snapshot

Suppose the `account` table has one row:

~~~sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO account (id, balance)
VALUES (1, 1000.00);
~~~

Transaction A begins and reads the balance:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE id = 1;
~~~

While A remains open, transaction B updates the balance and COMMITs:

~~~sql
BEGIN;

UPDATE account
SET balance = 900.00
WHERE id = 1;

COMMIT;
~~~

If A performs a consistent read against its old snapshot, A can continue seeing the version with `balance = 1000.00`. Transaction B created a new version with `balance = 900.00`, but that version is not necessarily visible to the snapshot A is using.

This is a major benefit of MVCC: a read transaction can keep reading the version matching its snapshot without blocking every transaction writing that data.

Details on when snapshots are created depend on the isolation level and DBMS:

- In PostgreSQL under `READ COMMITTED`, each normal read statement gets its own snapshot as of when the statement starts. Two `SELECT` statements in the same transaction can see two different committed states.
- In PostgreSQL under `REPEATABLE READ`, a transaction uses a stable snapshot established from the first statement according to that isolation level's rules.
- In InnoDB under `REPEATABLE READ`, standard consistent reads within the same transaction normally use the same read view once the read view is created.
- Locking reads and write operations follow different rules from standard consistent reads; they may have to wait and inspect the row's current state.

You should not take a snapshot example from one DBMS and apply it verbatim to every database.

### 1.2. Multiple Versions Do Not Mean Multiple Transactions Can Overwrite Arbitrarily

MVCC allows storing multiple versions, yet the DBMS must still decide which transaction can create the new version.

If A and B both read `balance = 1000` and both want to update that row, the DBMS needs to coordinate them so two conflicting writes do not overwrite each other's updates or violate isolation rules.

Example:

~~~sql
-- Transaction A
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 1;

-- Not yet COMMITted
~~~

~~~sql
-- Transaction B
BEGIN;

UPDATE account
SET balance = balance - 200
WHERE id = 1;

-- May have to wait for transaction A
~~~

Even though the DBMS keeps old versions to serve active reading snapshots, two transactions still cannot arbitrarily confirm two conflicting changes on the same row concurrently. One transaction may have to wait for the other to finish; at some isolation levels, a transaction may receive a conflict or serialization error and have to rerun.

### 1.3. Snapshots Only Describe Visible Data

A snapshot answers which versions a transaction can see. It does not by itself protect every future business condition.

For example, an application wants to ensure at most one active record per user. Two transactions can both read snapshots showing no active record and both insert a record. Without a `UNIQUE` constraint, an appropriate lock, or a serialization mechanism, both can complete and violate the rule.

Similarly, a transaction's snapshot might not include a row just created by another transaction, yet that does not mean the current transaction is allowed to delete a parent row that the new row will reference.

## 2. Why Does MVCC Still Need Locks?

MVCC and locks solve different parts of the concurrency problem. A DBMS can use both within the same statement.

### 2.1. Coordinating Two Transactions Writing to the Same Row

When a transaction `UPDATE`s or `DELETE`s a row, the DBMS must protect that change against conflicting write operations.

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 1;
~~~

Another transaction attempting to update or delete the same row normally has to wait for the lock held by the first transaction. Only after the first transaction `COMMIT`s or `ROLLBACK`s can the second transaction proceed according to the DBMS and isolation level rules.

This is a write-write conflict. MVCC can retain old versions for readers, but it cannot let two transactions concurrently confirm incompatible changes on the same row without a coordination mechanism.

### 2.2. Protecting Reads Intended for Updates

Not every `SELECT` merely wants to read a snapshot. Sometimes an application wants to read a row and ensure no other transaction modifies that row before the application updates it.

Example:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE id = 1
FOR UPDATE;

-- Application computes and updates based on the locked row.

UPDATE account
SET balance = balance - 100
WHERE id = 1;

COMMIT;
~~~

`FOR UPDATE` requests row locks according to the DBMS's mechanism. Another transaction wanting to update or acquire a conflicting lock on that row may have to wait.

Some DBMSs support read lock levels such as `FOR SHARE` or `FOR KEY SHARE`. These allow multiple compatible locking reads to coexist while still conflicting with certain types of updates or deletes.

Locking reads are very useful when business logic needs a protected read step, though they reduce concurrency. If you only need to read data for display, a standard `SELECT` is usually more appropriate.

### 2.3. Protecting UNIQUE Constraints and Unique Indexes

Suppose the `account` table has a unique email:

~~~sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);
~~~

Two transactions concurrently insert the same email:

~~~sql
-- Transaction A
BEGIN;

INSERT INTO account (id, email)
VALUES (101, 'linh@example.com');

-- Not yet COMMITted
~~~

~~~sql
-- Transaction B
BEGIN;

INSERT INTO account (id, email)
VALUES (102, 'linh@example.com');

-- May have to wait for A's outcome
~~~

Transaction B must determine whether the unique index entry created by A will persist or be discarded. If A `COMMIT`s, B must not insert the duplicate value. If A `ROLLBACK`s, B can proceed with inserting that value.

An old snapshot is insufficient to check uniqueness, because transaction B must account for concurrent uncommitted changes as well. Consequently, the DBMS needs synchronization and conflict waiting on the unique index.

Exact handling depends on the database product. Lock waits, waiting for another transaction to finish, or a `UNIQUE` violation error after the competing transaction completes may occur.

### 2.4. Protecting Foreign Keys

Consider two tables:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customer(id)
);
~~~

When inserting an order, the DBMS must confirm that the referenced customer row exists:

~~~sql
INSERT INTO orders (id, customer_id)
VALUES (5001, 42);
~~~

The check must coordinate with transactions deleting or modifying the key of customer 42. If relying solely on the order-inserting transaction's snapshot, another transaction could delete the parent row while the child row is being inserted, breaking referential integrity.

Therefore, the DBMS typically acquires a protective lock on the parent row during foreign key verification. Conversely, deleting a parent row must check referencing child rows. Those operations can wait on each other or form a deadlock if they hold resources in opposite orders.

### 2.5. Protecting Ranges and Search Conditions

Some business rules do not apply only to a single specific row, but to a set of rows or a range of values.

For example, an application wants to prevent two overlapping appointments in the same room. Two transactions can both check their snapshots, find no conflicting appointment, and then both insert data. Without an appropriate constraint or concurrency mechanism, both could succeed.

Depending on the DBMS, range protection may use:

- Range locks or next-key locks, as in certain cases in InnoDB.
- Predicate locks or dependency tracking, such as PostgreSQL's Serializable Snapshot Isolation.
- Specialized constraints, such as PostgreSQL's exclusion constraints.
- Explicit locks on a representative row or business resource.
- `SERIALIZABLE` transactions and retry handling when the DBMS detects a non-serializable execution schedule.

Not every range protection mechanism is a blocking lock. Predicate locks in PostgreSQL SSI primarily record dependencies to detect serialization anomaly risks; they do not behave like ordinary row locks.

### 2.6. Table Locks, Schema Locks, and Internal Synchronization

Even when row data is managed by MVCC, the DBMS can still use other types of locks:

- Table locks to coordinate operations requiring compatibility at the table level.
- Metadata locks or schema locks to prevent structural changes from conflicting with running queries.
- Locks on objects such as sequences, advisory locks, or application-managed resources, depending on the DBMS.
- Latches or internal synchronization primitives to protect in-memory structures such as index pages.

Transaction locks must be distinguished from latches. Transaction locks can be held across multiple statements until `COMMIT` or `ROLLBACK`. Latches normally protect internal structures for brief durations and do not necessarily appear as transaction lock waits in standard monitoring tools.

## 3. MVCC Reduces Read Blocking but Does Not Eliminate Write Blocking

A major benefit of MVCC is reducing situations where a read transaction must wait for a write transaction and vice versa. However, that does not mean every read query is non-blocking or every write operation runs independently.

### 3.1. Standard Reads vs. Locking Reads

In PostgreSQL, a standard `SELECT` at common isolation levels reads the version matching its snapshot and normally does not wait for a row lock held by another transaction's `UPDATE`. The `UPDATE` can proceed while the `SELECT` reads the old version.

In InnoDB, a standard consistent read also reads the version matching its read view, normally without waiting for a row lock from a transaction updating that row.

However, statements such as `SELECT ... FOR UPDATE` and `SELECT ... FOR SHARE` intend to acquire locks. They may have to wait for another transaction holding a conflicting lock.

Therefore, when analyzing a wait, determine whether the `SELECT` is a standard consistent read or a locking read. Two statements reading the same table can pass through entirely different concurrency mechanisms.

### 3.2. Two Writers on the Same Row

Suppose two transactions concurrently update an account:

~~~sql
-- Transaction A
BEGIN;
UPDATE account
SET balance = balance - 100
WHERE id = 1;
~~~

~~~sql
-- Transaction B
BEGIN;
UPDATE account
SET balance = balance - 200
WHERE id = 1;
~~~

B may have to wait for A to finish. When A `COMMIT`s, B proceeds according to the DBMS's update rules. At some isolation levels, if the version B intended to modify no longer matches B's snapshot, the DBMS may abort B with a serialization or concurrent update error.

Having multiple versions lets older read transactions keep seeing valid data. It does not allow two transactions to overwrite the same version in an uncontrolled manner.

### 3.3. A Read Transaction May Not Block Yet Still Be Aborted

At the `SERIALIZABLE` level, the DBMS must ensure results equivalent to a serial execution order. With PostgreSQL, Serializable Snapshot Isolation (SSI) tracks read/write dependencies. Two transactions might never wait on each other's row locks yet still form a dangerous dependency cycle.

In that situation, PostgreSQL can abort one transaction with a serialization failure. This is how the DBMS protects serializability by rejecting an unsafe execution schedule.

This differs from a traditional deadlock. A deadlock is a lock wait cycle; a serialization failure is a transaction aborted because the execution schedule fails to satisfy the required isolation level. A system can encounter serialization failures even when no transaction is waiting on a lock.

## 4. Why Can MVCC Still Encounter Deadlocks?

A deadlock occurs when transactions form a wait cycle. Each transaction holds a resource another needs, leaving every transaction in the cycle unable to proceed.

MVCC does not prevent this cycle, because transactions can still acquire row locks, index locks, range locks, table locks, or application locks. Snapshots only determine which versions are visible; they do not order how locks are acquired.

### 4.1. Lock Wait Pattern

A transaction can:

1. Acquire a lock on resource A.
2. Perform some work while continuing to hold lock A.
3. Request a lock on resource B.
4. Wait because another transaction holds B.

If the second transaction holds B and in turn waits for A, we have a cycle:

~~~text
Transaction A holds lock on row 1
        |
        v
Transaction A waits for row 2
        ^
        |
Transaction B holds lock on row 2
        |
        v
Transaction B waits for row 1
~~~

The DBMS detects the cycle in the wait-for graph. To break the deadlock, it picks one transaction as a victim and aborts it. The remaining transaction can proceed once the resources are released.

### 4.2. Deadlock When Updating Two Rows in Opposite Orders

Suppose the `account` table has two rows `id = 1` and `id = 2`.

Transaction A updates row 1 first:

~~~sql
-- Session A
BEGIN;

UPDATE account
SET balance = balance - 10
WHERE id = 1;

-- Not yet COMMITted
~~~

Transaction B updates row 2 first:

~~~sql
-- Session B
BEGIN;

UPDATE account
SET balance = balance - 20
WHERE id = 2;

-- Not yet COMMITted
~~~

Then A wants to update row 2:

~~~sql
-- Session A
UPDATE account
SET balance = balance + 10
WHERE id = 2;
~~~

A must wait because B holds the lock on row 2. B then wants to update row 1:

~~~sql
-- Session B
UPDATE account
SET balance = balance + 20
WHERE id = 1;
~~~

B must wait because A holds the lock on row 1. At this point:

- A holds the lock on row 1 and waits for row 2.
- B holds the lock on row 2 and waits for row 1.

This is a deadlock. Both transactions may be using MVCC to read versions, yet the `UPDATE`s still require locks to coordinate writes. MVCC cannot break this lock cycle.

A way to reduce the risk is to standardize update ordering, such as every flow updating rows in ascending `id` order:

~~~sql
-- Shared convention: process smaller id first, larger id second.
UPDATE account
SET balance = balance - 10
WHERE id = 1;

UPDATE account
SET balance = balance + 10
WHERE id = 2;
~~~

If multiple rows are updated in one statement, inspect the execution plan and ensure actual processing follows a consistent order whenever business logic depends on lock ordering. Writing `ORDER BY` in a query alone does not always guarantee lock ordering across every update execution plan.

### 4.3. Deadlock Between Child Row Inserts and Parent Row Deletes

Consider the `customer` and `orders` relationship with a foreign key.

Transaction A inserts an order for customer 42:

~~~sql
-- Session A
BEGIN;

INSERT INTO orders (id, customer_id)
VALUES (7001, 42);

-- Not yet COMMITted
~~~

Transaction B is processing customer 42 and some related `orders` rows:

~~~sql
-- Session B
BEGIN;

UPDATE orders
SET status = 'CANCELLED'
WHERE customer_id = 42;

-- Continue processing customer row
UPDATE customer
SET name = 'Customer updated'
WHERE id = 42;
~~~

While A checks the foreign key and needs to protect the customer row, B may hold locks on child rows and then need a lock on the parent row. Under certain execution schedules and implementations, the operations can wait on each other's resources and form a cycle.

A common variant is a transaction deleting a parent row with `CASCADE`. The DBMS must process child rows, indexes, and related constraints. If another transaction modifies child rows and then needs a resource on the parent table, the two execution paths can produce opposing lock orders.

You cannot conclude a deadlock exists merely because one child-table `INSERT` and one parent-table `DELETE` coexist. You must check exactly which rows are locked, which locks are requested, and the operation order of both transactions.

### 4.4. Deadlocks Through Unique Indexes

A write statement may need to lock or wait on a unique index to check for conflicts. A transaction can simultaneously hold row locks and locks on other index entries.

For example, the `employee` table has two unique constraints:

~~~sql
CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) UNIQUE,
    badge_code VARCHAR(50) UNIQUE
);
~~~

Two transactions updating related rows or values in different orders can contend on rows and unique index entries. If each transaction already holds one resource and then needs the resource held by the other, a deadlock can occur.

You should not infer that having two `UNIQUE` constraints automatically causes deadlocks. The necessary condition is that concurrent operations form an actual wait cycle. Deadlock logs and the DBMS's lock diagnostics reveal the exact cycle.

### 4.5. Deadlocks Caused by Range Locks in InnoDB

InnoDB has record locks, gap locks, and next-key locks. Under suitable conditions, a range-locking query can protect both the found records and the surrounding index gaps.

Suppose an index on the `amount` column has values 10, 20, 40. One transaction locks a range:

~~~sql
-- Session A, InnoDB
START TRANSACTION;

SELECT *
FROM payment
WHERE amount >= 20 AND amount < 40
FOR UPDATE;
~~~

Another transaction may need to insert or update a value falling inside the protected range. If concurrent transactions already hold locks on different ranges or records and then request locks in opposite orders, they can form a deadlock.

The extent of gap locking depends on the isolation level, query type, indexes, and InnoDB version/configuration. Under `READ COMMITTED`, InnoDB normally reduces gap locking for many standard search operations, though exceptions remain such as foreign key checks and duplicate-key checks.

### 4.6. Deadlocks from Explicit Locks or Application Locks

Applications may use `SELECT ... FOR UPDATE`, `LOCK TABLE`, advisory locks, or a custom application-built locking mechanism.

If two flows acquire locks in different orders, deadlocks can still happen even while standard `SELECT` statements use MVCC.

For example, one business flow locks an account first and then locks inventory; another flow locks inventory first and then locks the account. The two transactions can wait on each other. Application locks must also follow clear ordering conventions and hold-time limits.

## 5. MVCC, Deadlocks, and Other Concurrency Errors

Concurrency issues can look similar on the application side, yet their root causes and remedies differ.

| Situation | What Happens? | Common Handling Approach |
|---|---|---|
| Lock wait | Transaction needs a lock currently held by another transaction | Identify blocker, shorten lock hold time, inspect access scope |
| Deadlock | There is a cycle in the wait-for graph | DBMS aborts one transaction; retry the entire transaction if safe |
| Unique violation | Value or combination of values was already used by another transaction | Handle duplicate data or business conflict branch |
| Foreign key violation | Parent row does not exist or child rows still reference it per constraint rules | Fix data or adjust business flow |
| Serialization failure | Execution schedule fails to meet the required isolation level | Retry the entire transaction per policy |
| Lock timeout | Transaction waited longer than the configured limit | Investigate blocker, decide to retry or return an error |

### 5.1. Deadlock Differs from Lock Timeout

A lock timeout occurs when a transaction waits for a lock past the allowed duration. It does not prove a wait cycle exists.

For example, A holds a row lock for 30 seconds. B needs a lock on that row and waits. If B's timeout is 5 seconds, B can hit a timeout even though A is not waiting on B and there is no deadlock.

A deadlock requires a cycle. The DBMS normally proactively detects the cycle and aborts one transaction instead of letting all transactions wait until timeout.

### 5.2. Deadlock Differs from Serialization Failure

PostgreSQL `SERIALIZABLE` uses SSI to detect read/write dependencies that could produce a non-serializable schedule. A transaction can be aborted with SQLSTATE `40001` (`serialization_failure`) even with no lock wait cycle.

Conversely, a traditional deadlock is normally reported with SQLSTATE `40P01` in PostgreSQL.

In MySQL/InnoDB, deadlocks are normally reported with error `1213` and SQLSTATE `40001`. Lock wait timeouts normally have error code `1205`. Applications should distinguish cases based on the driver and DBMS in use.

### 5.3. Predicate Locks Do Not Necessarily Block Other Transactions

In PostgreSQL SSI, predicate locks (typically shown as `SIReadLock` in `pg_locks`) are used to track data regions that were read. They help the DBMS identify read/write dependencies that could cause a serialization anomaly.

These tracking locks are not like row locks or table locks that block other transactions. Therefore, you should not see an `SIReadLock` and conclude a transaction is being blocked by that lock.

Consequently, a transaction can be aborted for a serialization failure without any deadlock at all. This is how MVCC protects serializability at the `SERIALIZABLE` level.

## 6. Notable Differences Between PostgreSQL and InnoDB

Both PostgreSQL and InnoDB use MVCC, yet locking details and conflict checks differ.

### 6.1. PostgreSQL

PostgreSQL stores multiple tuple versions and uses snapshots to determine visible versions. A normal `SELECT` usually does not block or get blocked by `UPDATE` or `DELETE` merely because a write transaction holds a row lock.

Key characteristics:

- `UPDATE` and `DELETE` require lock coordination on target rows.
- `SELECT ... FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, and `FOR KEY SHARE` provide row lock modes with different compatibility levels.
- Foreign key checks can acquire a row lock equivalent to `KEY SHARE` on the referenced row.
- `UNIQUE` constraints must coordinate with concurrent transactions, including uncommitted changes.
- PostgreSQL has table lock modes to coordinate table-level operations; even a normal `SELECT` acquires a lightweight table lock compatible with many other operations.
- Under `SERIALIZABLE`, SSI tracks dependencies with predicate locks and can abort transactions to prevent non-serializable schedules.

A PostgreSQL transaction may wait on another transaction's transaction ID rather than showing a row lock in an obvious way. This typically happens when needing to determine the `COMMIT`/`ROLLBACK` status of a competing version or operation.

### 6.2. MySQL InnoDB

InnoDB stores old versions in the undo log to serve consistent reads and rollbacks. Write operations use record locks and, in appropriate cases, gap/range locks.

Key characteristics:

- Standard consistent reads use a read view to read matching versions.
- `UPDATE`, `DELETE`, and locking reads require locks on affected records.
- `UNIQUE` and `FOREIGN KEY` checks can acquire locks on related index entries.
- Under `REPEATABLE READ`, range-locking queries can use next-key locks to protect both records and gaps.
- Under `READ COMMITTED`, gap locks are generally reduced for many standard lookup queries, though exceptions remain.
- InnoDB's deadlock detector can identify cycles and roll back a victim transaction.

InnoDB relies heavily on the index used to locate rows. A query condition lacking an appropriate index can cause the engine to scan and lock a much wider range than expected.

### 6.3. Reading the Same Scenario Across Both DBMSs

| Topic | PostgreSQL | MySQL InnoDB |
|---|---|---|
| Standard read | Reads version per snapshot | Consistent read per read view |
| Writing same row | Uses row locking and version checks | Uses record locks and versioning |
| Range locking | Does not use gap locks like InnoDB | Has gap locks/next-key locks in relevant cases |
| `SERIALIZABLE` | SSI tracks dependencies, can raise serialization failure | InnoDB locking and checks per isolation level |
| Foreign key check | Can acquire row lock on referenced row | Can lock related index records |
| Deadlock diagnostics | Deadlock logs, `pg_stat_activity`, `pg_locks` | `SHOW ENGINE INNODB STATUS`, Performance Schema |

This table outlines key differences, not a one-to-one lock equivalence mapping. When investigating a real system, use documentation for the exact version and observational data from that DBMS itself.

## 7. Observing Deadlocks and Lock Waits

When an application reports hung queries or deadlocks, collect information on both the waiting transaction and the lock-holding transaction. The blocked session's SQL statement might only be the final step in a transaction opened long ago.

### 7.1. PostgreSQL: Finding Waiting and Blocking Sessions

You can inspect sessions, wait events, and current queries:

~~~sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

The `pg_blocking_pids` function helps identify PIDs blocking a session:

~~~sql
SELECT
    pid AS blocked_pid,
    pg_blocking_pids(pid) AS blocking_pids,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
~~~

You can inspect lock details:

~~~sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation,
    page,
    tuple,
    transactionid,
    pid
FROM pg_locks
ORDER BY pid, granted;
~~~

To understand deadlocks that have already occurred, enable and check appropriate logs. PostgreSQL can log details of involved transactions and resources when detecting a deadlock; `log_lock_waits` and `deadlock_timeout` are also useful for diagnosing prolonged lock waits.

Not every MVCC dependency shows up as a simple row lock. Combining `pg_stat_activity`, `pg_locks`, `pg_blocking_pids`, and server logs provides a fuller picture.

### 7.2. MySQL InnoDB: Inspecting Locks and the Latest Deadlock

You can query lock info in Performance Schema:

~~~sql
SELECT *
FROM performance_schema.data_locks;
~~~

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

To inspect the InnoDB status report:

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The `TRANSACTIONS` and `LATEST DETECTED DEADLOCK` sections typically show which transaction held which locks, which waited, and the statements involved when the detector found the deadlock.

Also check:

- Current isolation level.
- Indexes used by the query.
- `EXPLAIN` plan.
- Transaction size and number of scanned rows.
- Order of statements inside each transaction.

A query targeting one row by business criteria yet missing a suitable index can scan many records. A wide locking scope increases the likelihood of colliding with other transactions.

### 7.3. Reconstructing the Wait-For Graph

When multiple transactions are involved, record which resources each transaction holds and which resources it is waiting for.

Example:

| Transaction | Holding | Waiting For |
|---|---|---|
| T1 | Row A | Row B |
| T2 | Row B | Row C |
| T3 | Row C | Row A |

The cycle T1 -> T2 -> T3 -> T1 shows a deadlock. The DBMS can pick one transaction as a victim to break the cycle.

When analyzing logs, do not look only at the error line. Identify the resources, lock modes, lock-holding transactions, and earlier statements that acquired the locks. A lock-holding transaction may have run many statements before getting blocked by another transaction.

## 8. Designing to Reduce Deadlocks in MVCC Systems

You cannot guarantee every deadlock disappears in a system with concurrent writes, yet you can substantially lower the probability and help the application recover properly.

### 8.1. Standardize Lock Acquisition Order

This is one of the most effective measures.

If a business flow needs to update multiple accounts, establish a shared order, such as ascending `account_id`. Every business flow must follow that convention.

~~~text
Shared rule:
1. Sort the account_id list in ascending order.
2. Lock and update each account in that order.
3. Complete related operations.
4. COMMIT.
~~~

When all transactions acquire the same group of resources in the same order, the risk of creating cycles from opposite ordering drops sharply.

This rule must apply across all business layers. If one service updates `customer` then `orders`, while another service updates `orders` then `customer`, deadlocks can still arise.

### 8.2. Keep Transactions Short

Transaction locks are typically held until `COMMIT` or `ROLLBACK`. Therefore, reducing how long transactions stay open reduces how long other transactions must wait.

Avoid:

- Making HTTP or RPC calls while holding row locks.
- Waiting for user input inside a transaction.
- Processing large files or running computations not needing atomicity inside a transaction.
- Opening a transaction long before database access is needed.
- Forgetting `COMMIT`/`ROLLBACK` in exception handling.

Prepare data outside the transaction whenever possible, open the transaction close to write time, perform operations needing atomicity, and finish early.

### 8.3. Create Appropriate Indexes

Proper indexes help the DBMS find exact rows faster and narrow scan scope. Pay special attention to:

- Foreign key columns on child tables.
- Frequent `UPDATE` and `DELETE` `WHERE` conditions.
- Columns used in locking reads.
- Column combinations used to locate and update a small set of rows.

Indexes do not eliminate locks. They reduce access duration and scope, thereby reducing the chance of other transactions touching conflicting resources.

Also avoid creating indexes indiscriminately. Every index adds write overhead, storage usage, and maintenance work.

### 8.4. Avoid Check-Then-Write Using Stale Snapshots

The following pattern can be unsafe:

~~~sql
BEGIN;

SELECT COUNT(*)
FROM reservation
WHERE room_id = 10
  AND start_time < '2026-12-01 11:00:00'
  AND end_time > '2026-12-01 10:00:00';

-- If no row found, INSERT
INSERT INTO reservation (...);

COMMIT;
~~~

Two transactions can both read snapshots showing no conflicting reservation and both insert a row. To protect the rule, use an appropriate database constraint, lock a row representing the room, or use `SERIALIZABLE` with serialization failure handling. The right mechanism depends on the data model and DBMS.

### 8.5. Limit Unnecessary Locking Reads

`FOR UPDATE` is a useful tool when you need to read and then update a row with concurrency protection. However, using it for every `SELECT` creates more locks, lowers concurrency, and raises deadlock risk.

Lock only rows that genuinely need protection. Pick the narrowest lock level satisfying business logic and avoid locking a large set of rows merely as a general precaution.

### 8.6. Watch Batch Operations and CASCADE

A bulk update or delete statement can affect many rows, indexes, and foreign key relationships. If other transactions process the same data in a different order, deadlock risk increases.

For bulk operations:

- Batch work if compatible with business requirements.
- Use a stable processing order.
- Have indexes for filter conditions.
- Determine `CASCADE` impacts beforehand.
- Keep each transaction's data scope reasonably sized.

Batching reduces duration and the number of resources one transaction holds, though you must ensure business logic tolerates partial completion.

### 8.7. Design Ordered, Bounded Application Locks

If using advisory locks or distributed locks, define lock acquisition order, timeouts, and release rules. Avoid acquiring an application lock and waiting for a database lock while another flow acquires a database lock and waits for an application lock.

The DBMS cannot always see the entire wait-for graph if part of the locking lives in application code or distributed systems. In that case, a business-level deadlock can exist even if the database reports no deadlock.

## 9. Handling Deadlocks Properly in Applications

Deadlocks can occur even with sound design. Applications must treat them as recoverable concurrency errors, provided transactions are designed to retry safely.

### 9.1. Retry the Entire Transaction

When the DBMS aborts a transaction due to a deadlock, changes in that transaction have usually been rolled back. The application should rerun the entire atomic unit of work rather than merely resending the last statement.

Example handling structure:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    begin transaction
    try:
        perform all database operations
        commit
        return success
    catch deadlock or retryable serialization error:
        rollback if transaction is still open
        wait with bounded backoff
        continue
    catch other error:
        rollback
        return failure

return retryable failure
~~~

This pseudocode must be adapted to your framework and driver. Some libraries automatically mark a transaction as rollback-only after an error; in that case, start a new transaction for the next retry attempt.

### 9.2. Cap Retries and Use Backoff

Do not retry infinitely. If many requests retry immediately together, load can spike and transactions keep colliding.

Best practices:

- Limit the number of retries.
- Use backoff with increasing delay.
- Add jitter so requests do not retry at the exact same instant.
- Log retry count and error type.
- Return a retryable error to the caller when the limit is exceeded.

Retry only errors known to be recoverable. A `UNIQUE` violation caused by duplicate input data is typically a business error, not an error to retry repeatedly.

### 9.3. Keep External Side Effects Safe

Retrying an entire transaction can rerun application code. If the transaction sends emails, calls a payment gateway, or emits irreversible events, external actions can be duplicated.

Mitigation approaches:

- Use idempotency keys for operations that may be invoked again.
- Write events to a transactional outbox in the same transaction, then publish events after `COMMIT`.
- Move external calls outside the lock-holding transaction region.
- Design consumers to process events idempotently.

Do not assume a database rollback automatically undoes an HTTP request or a payment already confirmed by an external system.

### 9.4. Log Sufficient Information for Investigation

Application logs should record:

- Business transaction ID or correlation ID.
- Operation name and involved resource types.
- Isolation level if observable.
- Transaction start and end timestamps.
- Error type, SQLSTATE, or driver error code.
- Retry count and final outcome.

Do not log sensitive data or full SQL statements containing secrets. The goal is to correlate application errors with database deadlock logs.

## 10. Example: Transferring Funds in an MVCC System

Suppose an application needs to transfer 100 from account A to account B. Both accounts must be updated in one transaction:

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

UPDATE account
SET balance = balance + 100
WHERE id = 20;

COMMIT;
~~~

Another transaction transfers money in the opposite direction:

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 50
WHERE id = 20;

UPDATE account
SET balance = balance + 50
WHERE id = 10;

COMMIT;
~~~

If the first transaction locks account 10 and waits for account 20, while the second locks account 20 and waits for account 10, a deadlock can occur.

MVCC can still let standard read transactions see committed versions matching their snapshots. Yet the two write transactions need locks to protect updates. The wait cycle arises from lock acquisition order.

You can standardize lock order by `id`:

~~~sql
BEGIN;

SELECT id, balance
FROM account
WHERE id IN (10, 20)
ORDER BY id
FOR UPDATE;

-- After locking rows in a shared convention,
-- check balance and update both accounts.

UPDATE account
SET balance = balance - 100
WHERE id = 10;

UPDATE account
SET balance = balance + 100
WHERE id = 20;

COMMIT;
~~~

This example illustrates the concept. Actual lock ordering guarantees must be verified against the DBMS and execution plan. For a fund transfer workflow, the application also needs to verify balances, bound retries, and ensure the transaction produces no duplicate side effects.

## 11. Common Misconceptions

**"MVCC has multiple versions, so locks are unnecessary."**

False. Multiple versions enable snapshot-based reads. Conflicting writes, `UNIQUE` checks, foreign keys, and locking reads still need coordination via locks or equivalent checking mechanisms.

**"If normal SELECTs don't wait, the system has no deadlocks."**

False. A normal `SELECT` can read a snapshot without waiting for row locks, while `UPDATE`, `DELETE`, locking reads, or constraint checks can still create wait cycles.

**"Deadlocks only happen when using FOR UPDATE."**

False. `UPDATE`, `DELETE`, `INSERT` into unique indexes, foreign key checks, `CASCADE` operations, table locks, or application locks can all participate in deadlocks.

**"If two transactions modify two different rows, they cannot deadlock."**

False. Two transactions can modify different rows yet contend on an index entry, parent/child rows, index gaps, or application resources.

**"An old snapshot guarantees data is not modified while the transaction runs."**

False. A snapshot determines which versions are visible. It does not freeze the entire database or stop other transactions from writing new versions.

**"Serialization failure and deadlock are the same error."**

False. A deadlock is a lock wait cycle. A serialization failure is a transaction aborted because the execution schedule fails to meet the isolation level. PostgreSQL SSI can raise serialization failures without any deadlock.

**"Increasing timeouts will fix deadlocks."**

False. Timeouts only cap wait time. Deadlocks require breaking the cycle by aborting a transaction; increasing timeouts does not remove the lock ordering causing the cycle.

**"Adding indexes will eliminate all deadlocks."**

False. Indexes can narrow scan scope and lock hold duration, yet operations on `UNIQUE` indexes and foreign key relationships can still conflict.

## 12. How to Reason About Deadlocks in an MVCC System

When receiving a deadlock alert, start from the wait-for graph and specific resources:

1. Identify transactions involved in the deadlock from logs or diagnostic tools.
2. List the locks each transaction holds and the lock it is requesting.
3. Identify which earlier statements acquired those locks within the same transaction.
4. Check involved `UNIQUE` constraints, `FOREIGN KEY`s, indexes, and `CASCADE` actions.
5. Check isolation level, read query type (consistent read vs. locking read), and scanned index range.
6. Compare resource access order across business flows.
7. Choose measures to reduce cycles: standardize lock order, shorten transactions, narrow scan scope, or adjust constraint design.
8. Add full-transaction retries with caps and backoff if the error is recoverable.

When distinguishing a deadlock from a serialization failure, inspect the error code and DBMS diagnostic details. An aborted transaction did not necessarily participate in a lock wait cycle.

MVCC lets multiple transactions read versions matching their snapshots, thereby reducing many types of blocking between reads and writes. Still, data must be updated consistently, constraints must be upheld, and lock-acquiring operations must coordinate with each other. Therefore, MVCC and locks always coexist in concurrency control; understanding the boundary between version visibility and resource access rights is the key to explaining why an MVCC system can still experience lock waits and deadlocks.
