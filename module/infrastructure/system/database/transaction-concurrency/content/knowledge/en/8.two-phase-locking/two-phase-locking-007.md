# Why Row Locks Do Not Automatically Protect Every Condition Across a Data Set

Row locks coordinate transactions that are reading or updating **existing rows**. However, many business rules are expressed as conditions over an entire data set, such as "no pending orders exceed the limit", "the number of booked seats must be less than capacity", or "no two records have overlapping time intervals". A query may return a set of rows matching a condition, yet locking each row in that result set does not necessarily protect the entire condition.

The reason is that row locks typically attach to the specific rows the query finds at the moment of execution. A query condition can also be affected by a row that does not yet exist, a row that does not currently satisfy the condition, or another row that is updated so that it starts satisfying the condition. If those rows are not covered by the lock scope, another transaction can still alter the result set.

To protect a condition over a data set, the system needs a mechanism that protects **a range or query predicate**, a shared coordinator lock point, an appropriate data constraint, or a sufficiently strong isolation level. Seeing `SELECT ... FOR UPDATE` in a statement is not enough to conclude that the entire business invariant is protected.

## 1. What Do Row Locks Protect?

Suppose the `orders` table stores orders. A transaction runs the query:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100
FOR UPDATE;
```

In DBMSs that support this syntax, `FOR UPDATE` typically requests write locks on the existing rows returned by the query. Other transactions wanting to update or acquire conflicting locks on those exact rows may have to wait until the locks are released.

However, the query consists of two distinct components:

- **Existing rows in the result:** for example, orders 1001, 1003, and 1005.
- **The condition defining the result:** `status = 'PENDING' AND amount >= 100`.

Locking rows 1001, 1003, and 1005 protects those rows according to the granted lock mode. That does not automatically mean the transaction has locked every possible future value matching the condition. A new order may be inserted; an order currently in `DRAFT` status may be updated to `PENDING`; or an order with `amount = 80` may be updated to `amount = 150`.

If these changes do not conflict with currently held locks, they can commit. The next query execution will observe a different result set. This is the basis of the **phantom read** phenomenon in isolation levels that permit it.

## 2. Example: A New Row Appears After Locking Matching Rows

Suppose transaction `T1` needs to inspect pending orders with amounts of 100 or more. Initially, only three orders match the condition. `T1` locks those three rows. While `T1` remains open, `T2` inserts a new order matching the same condition and commits.

| Time | Transaction T1 | Transaction T2 | Matching Row Set |
|---|---|---|---|
| 1 | Begins and queries condition | | 1001, 1003, 1005 |
| 2 | Locks found rows with `FOR UPDATE` | | 1001, 1003, 1005 locked by T1 |
| 3 | Continues holding locks | Begins transaction | |
| 4 | Continues holding locks | Inserts order 1008, `PENDING`, amount 150 | Row 1008 did not exist when T1 first queried |
| 5 | Continues holding locks | `COMMIT` | Committed dataset now includes 1008 |
| 6 | Re-runs query with same condition | Finished | 1001, 1003, 1005, 1008 |

`T1` still holds locks on the original three rows, but row 1008 was not among the rows existing when `T1` acquired its locks. If the DBMS's locking mechanism does not protect the range or query predicate, `T2` can insert the new row without waiting on those row locks.

### Two-Session Illustration in PostgreSQL at READ COMMITTED

The example below uses PostgreSQL's row-locking behavior at `READ COMMITTED`. Locking syntax and scope vary across DBMSs; do not treat this example as a universal rule for all databases.

**Session A — reads and locks existing rows:**

```sql
BEGIN;

SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100
FOR UPDATE;

-- Pause to let Session B insert and commit a new order.

-- Re-run the same query in transaction T1.
SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100
FOR UPDATE;

COMMIT;
```

**Session B — inserts a new row:**

```sql
BEGIN;

INSERT INTO orders (order_id, amount, status)
VALUES (1008, 150, 'PENDING');

COMMIT;
```

Run the first query in Session A, then run the transaction in Session B and commit it. Finally, run the second query in Session A. Under PostgreSQL `READ COMMITTED`, each read statement gets a fresh snapshot at statement start time. `FOR UPDATE` locks the returned rows; it does not create a range lock to block a new row matching the predicate from being inserted. Consequently, the second read can see order 1008.

## 3. The Case of Zero Matching Rows Is Even Easier to Miss

Suppose a system checks whether a booking record already exists for seat `A-12`:

```sql
SELECT booking_id
FROM bookings
WHERE event_id = 7
  AND seat_code = 'A-12'
FOR UPDATE;
```

If no matching record exists yet, the query returns an empty set. Under standard row locking, there are no result rows to lock. Two transactions can run this query concurrently, both receive an empty set, and each inserts a booking record for the same seat.

Sequence that can occur without a constraint or appropriate range lock:

```text
T1: SELECT ... WHERE seat_code = 'A-12' FOR UPDATE  -> 0 rows
T2: SELECT ... WHERE seat_code = 'A-12' FOR UPDATE  -> 0 rows
T1: INSERT booking for A-12
T2: INSERT booking for A-12
T1: COMMIT
T2: COMMIT
```

A row lock cannot lock a row that does not yet exist. This is especially important when a workflow follows a **check-then-insert** pattern. If the business rule requires uniqueness, the condition must be protected by a mechanism capable of handling the case where no row exists yet.

For example, a unique constraint can be created on `(event_id, seat_code)`:

```sql
ALTER TABLE bookings
ADD CONSTRAINT uq_booking_event_seat
UNIQUE (event_id, seat_code);
```

When two transactions concurrently insert the same seat for the same event, the unique constraint allows at most one operation to succeed. The other transaction must handle the duplicate-key error or conflict outcome according to the DBMS. Data type names, syntax, and error handling may need adjustment for the DBMS in use.

## 4. A Non-Matching Row Can Be Updated to Enter the Result Set

Phantoms do not necessarily come from `INSERT`. A row may already exist without matching the condition, so it is neither returned nor locked by the query.

For example, `T1` locks `PENDING` orders:

```sql
SELECT order_id
FROM orders
WHERE status = 'PENDING'
FOR UPDATE;
```

Meanwhile, `T2` updates a `DRAFT` order to `PENDING`:

```sql
UPDATE orders
SET status = 'PENDING'
WHERE order_id = 2001;
```

Because row 2001 was not in `T1`'s initial result set, `T1`'s row locks do not necessarily conflict with `T2`'s update. After `T2` commits, re-querying in `T1` can return row 2001 as well. The same situation occurs when a value is updated so that it begins satisfying a numeric, date, status, or time-range predicate.

The reverse is also true: a row can be deleted or updated so it no longer satisfies the condition, causing it to disappear from a subsequent read's result set. When analyzing concurrency, consider every operation that can change the filter predicate, not only row insertions.

## 5. Why Can 2PL with Row Locks Still Be Insufficient?

The Two-Phase Locking (**2PL**) protocol specifies that a transaction has a growing phase for acquiring locks and a shrinking phase for releasing locks. After releasing its first lock, a transaction must not acquire new locks. Given a data model and a fully protected lock set, a 2PL-compliant schedule is conflict-serializable.

However, 2PL only coordinates the locks the system actually acquires. If a transaction reads a condition over a set of rows while only acquiring locks on existing rows, inserting a new row may not conflict with any lock held by the reading transaction. In that case, the query predicate has not been represented as a protected lock resource.

In other words, **complying with the two-phase rule does not automatically mean the exact data scope your business logic depends on has been locked**. You must identify the logical unit needing protection:

- If the rule depends on a single known row, a row lock may suffice.
- If the rule depends on all rows whose keys fall within a range, consider range locking.
- If the rule depends on all rows matching a filter predicate, consider predicate locking or an isolation level that protects that predicate.
- If the rule depends on an aggregate limit, consider a coordinator row or an atomic update to a protected counter.

## 6. Distinguishing Row Locks, Range Locks, and Predicate Locks

DBMSs can use several different lock granularities. The three concepts below distinguish what scope is protected.

| Mechanism | Protected Scope | Example Effect |
|---|---|---|
| **Row lock** | A specific existing row | Prevents conflicting operations on that row while the lock remains held |
| **Range lock** | A key range or index value interval | Can prevent inserts or index key changes into the protected range |
| **Predicate lock** | A data set defined by a logical condition | Protects conditional reads, including changes that would cause a row to start matching the condition |

Range locks are typically tied to key ordering in an index. Predicate locks describe the logical condition of a query. Some DBMSs implement condition protection using range locks; other systems track read/write conflict dependencies and may abort a transaction to guarantee serializability.

Do not assume that creating an index on a filter column automatically enables range locking. An index can help the DBMS determine the range to lock, but whether range locking is applied depends on the isolation level, statement type, execution plan, and DBMS implementation.

## 7. Behavior Depends on the DBMS and Isolation Level

Identical syntax does not guarantee identical locking scope. Common differences include:

| DBMS / Mode | Relevant Behavior |
|---|---|
| **PostgreSQL — `READ COMMITTED`** | `SELECT ... FOR UPDATE` locks rows returned by the query. It does not lock ranges to prevent inserting new rows matching the condition. Subsequent statements can see rows committed after the previous statement. |
| **PostgreSQL — `SERIALIZABLE`** | Uses Serializable Snapshot Isolation (SSI) to track read/write dependencies that could produce non-serializable schedules. The system may abort a transaction with a serialization error for the application to retry. This mechanism does not simply lock all future rows and can detect conflicts rather than forcing inserting transactions to wait. |
| **MySQL InnoDB — locking read at `REPEATABLE READ`** | Can use gap locks or next-key locks for index-based range queries, thereby blocking certain inserts into the protected range. Actual scope depends on indexes, predicates, and execution plan. |
| **MySQL InnoDB — `READ COMMITTED`** | Most gap locking is disabled for standard index searches and scans, except in specific required cases such as foreign-key or duplicate-key checks. Therefore, one cannot assume the same statement protects ranges identically to `REPEATABLE READ`. |
| **SQL Server — `SERIALIZABLE`** | Can use index key-range locks to prevent new rows from being inserted into a range read by the query. Exact locking behavior depends on indexes and execution plan. |

These descriptions serve as an orientation for understanding differences, not a substitute for documentation for your exact deployed version and configuration. For any critical query, verify the actual isolation level, storage engine, index used, execution plan, and lock modes granted by the DBMS.

## 8. Ways to Protect Conditions Over a Data Set

There is no single solution for every condition. Choose the mechanism based on the business invariant that must be maintained.

### 8.1. Use `SERIALIZABLE` When Serial Order Must Be Guaranteed

`SERIALIZABLE` requires the outcome of concurrent transactions to be equivalent to a valid serial execution order. Depending on the DBMS, it may use range locks, predicate locks, dependency tracking, or a combination of mechanisms.

A transaction may have to wait or may be aborted due to serialization conflicts. The application must recognize retryable errors, bound the number of retries, and ensure retries are safe. Do not treat raising the isolation level as free: it can reduce throughput or increase retry rates.

### 8.2. Use Range Locks or Predicate Locks When Supported by the DBMS

If business logic requires keeping a key range or conditional row set stable, use the range/predicate locking mechanism suited to your DBMS. For example, querying a range of reservation codes may need to protect even index key gaps that currently have no rows at read time.

Check documentation on locking-read syntax and isolation levels. `FOR UPDATE` generally means locking found rows, though in some DBMSs and isolation levels, a locking read over an index may also acquire range locks. Lock scope can change if the query does not use the expected index or if the execution plan changes.

### 8.3. Use a Shared Coordinator Row (Guard Row)

When multiple transactions modify a data set governed by a shared rule, you can designate a row representing that parent resource. All related transactions lock that same representative row before checking and modifying child rows.

For example, the `events` table has one row per event. The booking workflow locks the event row before counting booked seats:

```sql
BEGIN;

SELECT event_id, capacity
FROM events
WHERE event_id = 7
FOR UPDATE;

SELECT COUNT(*)
FROM bookings
WHERE event_id = 7;

-- Application checks remaining seats.
-- If seats remain, insert a new booking.

COMMIT;
```

Because every booking transaction locks the same `events` row before counting and inserting, they are coordinated through a single shared lock point. This design protects the invariant only if **every write path** capable of affecting capacity follows the same protocol. An administrative job or another service inserting bookings while bypassing the event-row lock can break the guarantee.

### 8.4. Turn an Aggregate Condition into an Atomic Update

For capacity limits, another approach is storing the used count on the resource row and performing a conditional update in a single statement:

```sql
UPDATE events
SET reserved_count = reserved_count + 1
WHERE event_id = 7
  AND reserved_count < capacity;
```

The application checks the affected row count. If one row was updated, the seat was reserved successfully; if zero rows were updated, the event is full or does not exist. Transactions concurrently updating the same row are coordinated by the database according to its write locking/concurrency mechanism.

This approach requires `reserved_count` to remain consistent with actual bookings. Cancellations, refunds, data imports, and repair jobs must all update the counter synchronously. Foreign keys, `CHECK` constraints, and in-transaction updates can be combined for additional invariant protection.

### 8.5. Use Data Constraints to Block Invalid States

Rules such as unique codes, no duplicate seats, or non-overlapping keys can be expressed with `UNIQUE`, primary keys, foreign keys, `CHECK`, or exclusion constraints if supported by the DBMS.

Constraints are enforced directly inside the database, so they protect the rule even when multiple applications write concurrently. This is generally a strong choice for invariants expressible directly in the schema. However, a unique constraint cannot replace every aggregate rule—such as total bookings being less than capacity—if the schema cannot express that condition.

### 8.6. Use Table Locks When a Coarse but Explicit Solution Is Needed

A table-level lock or broader locking mechanism can block many types of concurrent modifications on a table. Its protection scope is easy to reason about, though it severely limits concurrency because unrelated transactions may also have to wait. Use it only when business scope and system load permit, and verify the exact lock mode in the DBMS.

## 9. Choosing a Solution by Invariant Type

| Business Requirement | Typically Appropriate Mechanism | What to Verify |
|---|---|---|
| Update a known single row | Row lock `FOR UPDATE` or atomic update | Are all conflicting write operations truly blocked or serialized? |
| Prevent duplicate business keys | `UNIQUE` or primary key | Are the columns forming the unique identifier complete? |
| Ensure no rows exist in a value range | Range/predicate lock or `SERIALIZABLE` | Does the DBMS protect gaps where no rows currently exist? |
| Limit total records or capacity | Guard row, atomic counter, or `SERIALIZABLE` | Do all write paths update the same counter/lock point? |
| Report requiring a consistent snapshot | Appropriate snapshot or `SERIALIZABLE` depending on need | Do you only need stable read data, or also serializable write transactions? |

## 10. How to Investigate When Row Locks Still Exhibit Phantoms

When a transaction uses `FOR UPDATE` yet a subsequent query still gains or loses rows, trace the following questions:

1. Which primary keys did the first query return? Was there a case where the result set was empty?
2. Did the actual mechanism lock rows, pages, tables, index ranges, or predicates?
3. Did another transaction `INSERT` a row matching the condition?
4. Did another transaction update a row from a non-matching state to a matching state, or vice versa?
5. When did the other writing transaction commit relative to the two reads?
6. What is the actual isolation level? Does the DBMS implement that level using locks or snapshot/SSI?
7. Did the execution plan use the expected index and lock scope assumed by the design?
8. Do all related write paths follow the same locking protocol or constraint?

To observe accurately, inspect the execution plan, lock monitoring views, or corresponding diagnostic tools of the DBMS. View names and interpretations vary by product. Do not rely solely on statement syntax to infer lock scope.

## 11. Key Takeaways

- Row locks typically protect specific existing rows found by a query.
- A query condition describes a data set that can change when new rows are inserted, old rows are deleted, or rows are updated into or out of the predicate.
- If a query finds zero rows, standard row locking may have no row to lock; this is a major risk for check-then-insert workflows.
- 2PL coordinates locks that have been acquired. It does not automatically protect a logical condition if the transaction has not acquired locks covering the proper data scope.
- Range locks, predicate locks, `SERIALIZABLE`, guard rows, and data constraints are distinct protection mechanisms; the choice depends on the business invariant and DBMS.
- `SELECT ... FOR UPDATE` does not have identical lock scope across all DBMSs and isolation levels. Verify via documentation, execution plans, and lock monitoring in your actual environment.

When designing a transaction, ask: **Does this business rule depend only on currently existing rows, or on every row that could match this condition—including rows that do not exist yet?** The answer determines whether row locks suffice or full query-scope protection is required.
