# Limitations of Reasoning About Correctness Solely from SQL Statement Order

When reading a block of SQL, we tend to scan statements from top to bottom and picture the database executing them strictly one by one in that exact way. This reading helps us understand **the author's intent**, yet is insufficient to prove program correctness in an environment with query optimization, concurrent transactions, isolation levels, locks, triggers, and data constraints.

A database management system (DBMS) processes SQL across multiple layers:

- **SQL semantics:** the results a statement is permitted to produce according to the language and DBMS.
- **Query optimizer:** selects an appropriate execution plan, potentially reordering joins, changing table scan methods, or pushing down filters.
- **Execution engine:** runs the plan against current data and resources.
- **Concurrency control:** coordinates multiple concurrently running statements and transactions.
- **Transaction and recovery mechanisms:** determine which changes are committed, rolled back, and visible at any moment.

Therefore, **the textual order of SQL statements does not by itself prove physical access order, result row order, visibility of data to other transactions, or business correctness**. To draw sound conclusions, you must consider statement semantics, transaction boundaries, constraints, isolation levels, and possible concurrent interactions.

## 1. Four kinds of “order” to distinguish

The phrase “SQL execution order” can refer to several different things. Before analyzing a scenario, identify which order is being discussed.

| Type of order | What does it describe? | Can it be inferred from SQL text alone? |
|---|---|---|
| **Statement order in a script** | Which statement is sent first and which later within the same application thread | Yes, if you know the application truly sends sequentially over the same connection; still must account for transactions and errors |
| **Logical order under SQL semantics** | Logical relationships among FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY... | Can be deduced from language rules, not physical execution order |
| **Physical execution order** | Which index/table the DBMS scans first, which join algorithm it picks, how it parallelizes | No; requires the execution plan and runtime state |
| **Inter-transaction order** | How operations from multiple sessions interleave, wait, or conflict | No; depends on scheduling, locks, isolation, and data |

Example:

```sql
SELECT *
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE c.status = 'ACTIVE'
ORDER BY o.created_at DESC;
```

Reading top-to-bottom does not mean the DBMS must read the entire `orders` table first, then read `customers`, and only afterward apply the filter. The optimizer can choose an index scan, hash join, nested loop, or another plan as long as it preserves the required result semantics.

Similarly, even if one transaction sends three statements sequentially, another transaction can still execute in between those intervals unless isolation and synchronization mechanisms genuinely prevent that interaction.

## 2. Logical order in a SELECT statement is not physical execution order

A `SELECT` statement has a familiar structure:

```sql
SELECT department_id, COUNT(*) AS employee_count
FROM employees
WHERE active = TRUE
GROUP BY department_id
HAVING COUNT(*) >= 5
ORDER BY employee_count DESC;
```

Its semantics can be understood in conceptual steps:

1. Determine row sources from `FROM` and `JOIN` operations.
2. Filter rows using `WHERE`.
3. Group rows using `GROUP BY`.
4. Filter groups using `HAVING`.
5. Compute the output expressions of `SELECT`.
6. Sort according to `ORDER BY`.

This is a model for understanding **query meaning**, not a guarantee that the DBMS physically executes each stage sequentially following that list. The optimizer can push filter predicates down closer to data reads, reorder joins, use indexes, or eliminate unnecessary calculations.

### 2.1. The query optimizer can change operation order

Two queries with a join:

```sql
SELECT o.id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE c.country = 'VN'
  AND o.total_amount > 1000;
```

```sql
SELECT o.id, c.name
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.total_amount > 1000
  AND c.country = 'VN';
```

With equivalent conditions and join type, both queries can have the same semantics even though the tables and conditions are written in a different order. The DBMS can choose join order based on statistics, indexes, estimated sizes, and cost.

This also means: **do not write SQL hoping a table will always be scanned first simply because it appears first in FROM**. If business logic requires a specific outcome or side effect, express it using constraints, predicates, expressions, transactions, or locking mechanisms with explicit contracts.

### 2.2. Evaluation order within an expression must follow language rules

Example:

```sql
SELECT
    price + tax * quantity AS total
FROM order_lines;
```

SQL applies operator precedence according to the DBMS/language rules; do not infer evaluation from left-to-right appearance when operator precedences differ. When expressions get complex, use parentheses to express intent:

```sql
SELECT
    (price + tax) * quantity AS total
FROM order_lines;
```

Distinguish expression precedence rules from physical execution schedules. Even when expression semantics are unambiguous, the DBMS retains freedom to choose equivalent evaluation strategies.

### 2.3. Do not rely on predicate evaluation order to avoid errors

Never assume the DBMS will always evaluate the left condition first and only then evaluate the right condition in `WHERE` or `AND`/`OR`.

Unsafe example:

```sql
SELECT *
FROM measurements
WHERE denominator <> 0
  AND numerator / denominator > 2;
```

If the first condition is meant to guard the division in the second condition, writing it first **must not be treated as a guaranteed evaluation barrier**. The optimizer may rewrite expressions; exact rules depend on the DBMS.

Write the division safely directly inside the expression:

```sql
SELECT *
FROM measurements
WHERE numerator / NULLIF(denominator, 0) > 2;
```

`NULLIF(denominator, 0)` returns NULL when the denominator is 0; division no longer divides by 0. Comparisons with NULL do not evaluate to TRUE, so that row is excluded in `WHERE`.

Another approach is using `CASE` when the DBMS guarantees appropriate branch-evaluation semantics for that expression:

```sql
SELECT CASE
         WHEN denominator = 0 THEN NULL
         ELSE numerator / denominator
       END AS ratio
FROM measurements;
```

Note: do not generalize one DBMS's expression evaluation behavior into an identical guarantee across all DBMSs; nor should you place a failing expression in one branch assuming every engine avoids evaluating it. Prefer safe functions like `NULLIF`, valid data types, and data constraints.

## 3. Returned row order is not guaranteed without ORDER BY

One of the most common mistakes is assuming query results preserve insertion order, primary-key order, or the order the DBMS happened to return in an earlier run.

Example:

```sql
SELECT id, created_at
FROM orders
LIMIT 10;
```

Without `ORDER BY`, the DBMS **does not guarantee row order**. Results can change due to execution plans, indexes, new data, vacuum/maintenance, parallelism, DBMS version, or other factors.

To retrieve the 10 newest orders:

```sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 10;
```

Adding `id` as a tie-breaker makes ordering deterministic when multiple rows share the same timestamp. Sorting only by a column with duplicate values leaves the order among tied rows unspecified.

### 3.1. ORDER BY must produce a sufficiently deterministic order

Example:

```sql
SELECT id, score
FROM exam_results
ORDER BY score DESC
LIMIT 5;
```

If multiple people share the same `score` at fifth place, the returned row set can vary across runs. If business rules define a tie-breaker, add criteria:

```sql
SELECT id, score
FROM exam_results
ORDER BY score DESC, submitted_at ASC, id ASC
LIMIT 5;
```

What matters is not just “having ORDER BY,” but whether **the ordering includes enough tie-breaking keys per business requirements**.

### 3.2. ORDER BY inside a subquery does not automatically guarantee outer order

```sql
SELECT *
FROM (
    SELECT id, created_at
    FROM orders
    ORDER BY created_at DESC
) recent_orders;
```

Do not rely on a subquery's `ORDER BY` to guarantee the outermost result retains the same order. The outer query must declare its own `ORDER BY` if output order matters.

### 3.3. Order inside a window function differs from result order

```sql
SELECT
    employee_id,
    department_id,
    salary,
    ROW_NUMBER() OVER (
        PARTITION BY department_id
        ORDER BY salary DESC, employee_id
    ) AS salary_rank
FROM employees;
```

`ORDER BY` inside `OVER(...)` determines the logical order for computing the window function, not the sort order of all output rows. To display rows ordered by department and rank, add:

```sql
ORDER BY department_id, salary_rank;
```

## 4. Statement order within a transaction is still not enough to prove correctness

A transaction is typically sent sequentially by an application over the same connection:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101;

INSERT INTO order_items(order_id, product_id, quantity)
VALUES (5001, 101, 1);

COMMIT;
```

The textual order shows the application intends to deduct inventory first and then write the order item. Yet the more important questions are:

- Is there actually stock remaining to deduct?
- Did `UPDATE` modify exactly one row?
- Could another request selling the same product update concurrently?
- If `INSERT` fails, is the inventory change rolled back?
- Could the transaction be marked rollback-only by the framework?
- Did another transaction modify the data between read and write?

The example above lacks a stock quantity check:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity >= 1;
```

The application must inspect the updated row count. If the result is not 1, it must not proceed to insert order items and commit the business operation.

### 4.1. Safer example with an atomic condition in the UPDATE statement

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity >= 1;

-- Application checks that exactly 1 row was updated.
-- If not, ROLLBACK and return an out-of-stock error.

INSERT INTO order_items(order_id, product_id, quantity)
VALUES (5001, 101, 1);

COMMIT;
```

Placing `quantity >= 1` directly inside the update lets the DBMS check the condition and modify the row in the same write operation. In relational transactional databases, competing transactions updating the same row are coordinated via DBMS locking and isolation.

Still, you must check the row count and handle insert failures. **Transaction atomicity does not automatically make business conditions hold** if the application ignores statement results.

## 5. Concurrent transactions create interleaved execution schedules

Statement order within a single session does not dictate the entire order of actions on the database. Suppose two customers try to buy the last remaining unit of a product whose initial stock is 1.

A naive implementation:

```sql
-- T1
BEGIN;
SELECT quantity FROM inventory WHERE product_id = 101;
-- Application sees 1.
UPDATE inventory SET quantity = 0 WHERE product_id = 101;
COMMIT;
```

T2 also runs:

```sql
-- T2
BEGIN;
SELECT quantity FROM inventory WHERE product_id = 101;
-- May also have read 1 before T1 committed.
UPDATE inventory SET quantity = 0 WHERE product_id = 101;
COMMIT;
```

If the two sessions interleave at the right moment, both can rely on the same stale read value. Writing a hardcoded `0` can also mask the fact that both believed their purchase succeeded.

An illustrative schedule:

| Time | T1 | T2 |
|---|---|---|
| t1 | BEGIN | |
| t2 | SELECT quantity → 1 | |
| t3 | | BEGIN |
| t4 | | SELECT quantity → 1 |
| t5 | UPDATE quantity = 0 | |
| t6 | | UPDATE quantity = 0 |
| t7 | COMMIT | |
| t8 | | COMMIT |

This illustrates a read–modify–write design flaw; actual runtime behavior also depends on isolation, locks, DBMS, and execution plan. A better approach is a conditional update:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity >= 1;
```

A request is only considered successful if the statement updates exactly one row and the associated transaction commits. The other competing request fails the condition and is not permitted to create an order.

## 6. Isolation levels determine what a transaction can observe

Isolation is the ACID property describing how strongly concurrent transactions are shielded from one another. It directly determines whether outcomes can be deduced from statement order.

| Isolation level | Core concept | Risks or limitations to understand |
|---|---|---|
| **READ UNCOMMITTED** | May read uncommitted data in DBMSs supporting this mode | Dirty reads; some DBMSs implement no practical difference from READ COMMITTED |
| **READ COMMITTED** | Each statement normally reads only committed data per statement snapshot/view | Statements within the same transaction can see different snapshots |
| **REPEATABLE READ** | Repeated reads are more stable within transaction scope | Phantom rules and write conflicts depend on the DBMS |
| **SERIALIZABLE** | DBMS guarantees outcomes equivalent to some valid serial order, or rejects unserializable transactions | Serialization failures may occur; applications need retries |

Identical isolation level names do not guarantee identical implementation details across PostgreSQL, MySQL/InnoDB, Oracle, and SQL Server. When analyzing a bug, verify the exact DBMS and configuration.

### 6.1. READ COMMITTED: two SELECTs can see two different results

Suppose T1 runs:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = 1;

-- Pause for processing...

SELECT balance
FROM accounts
WHERE id = 1;

COMMIT;
```

Meanwhile, T2 updates and commits the balance. In PostgreSQL `READ COMMITTED`, each read statement gets a fresh snapshot. Thus the second SELECT in T1 can see the new value committed by T2.

You cannot infer that “T1 selected value X at the start of the transaction, so every later SELECT will still see X” if the isolation level does not guarantee it.

### 6.2. REPEATABLE READ does not mean every schedule is simple

This level generally keeps a more stable snapshot within a transaction, yet how update conflicts and phantoms are handled depends on the DBMS. In PostgreSQL, `REPEATABLE READ` uses a transaction snapshot and can reject a write if another transaction modified the row after the snapshot was taken. MySQL/InnoDB has different consistent-read and locking-read behaviors.

Hence, you must understand both **the query type** (consistent read vs. locking read) and **DBMS mechanics**, not just read the isolation level name.

### 6.3. SERIALIZABLE does not mean “execute serially in written order”

Serializable requires outcomes equivalent to some valid serial order of transactions. The DBMS can execute transactions concurrently and track conflicts; if equivalence cannot be maintained, one transaction may be aborted with a serialization error.

Applications need a strategy to retry the entire transaction upon receiving this error. Serializable also cannot fix buggy business logic, such as a wrong formula or a missing condition check.

## 7. Write skew: each transaction looks valid yet the combined outcome is wrong

A classic example shows why looking only at statement order inside each transaction is insufficient.

Suppose a rule requires: at least one doctor must always remain on call. Table:

```sql
CREATE TABLE doctors (
    doctor_id INTEGER PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO doctors VALUES
    (1, TRUE),
    (2, TRUE);
```

Two transactions run concurrently, each wanting to go off call if the other doctor remains on call.

**T1:**

```sql
BEGIN;
SELECT COUNT(*) FROM doctors WHERE on_call = TRUE;
-- Sees 2, so takes doctor 1 off call.
UPDATE doctors SET on_call = FALSE WHERE doctor_id = 1;
COMMIT;
```

**T2:**

```sql
BEGIN;
SELECT COUNT(*) FROM doctors WHERE on_call = TRUE;
-- Also sees 2, so takes doctor 2 off call.
UPDATE doctors SET on_call = FALSE WHERE doctor_id = 2;
COMMIT;
```

If the isolation level permits this schedule (such as snapshot isolation in some DBMSs), both transactions update two different rows and can both commit. Outcome: no doctors remain on call.

This is **write skew**: each transaction makes a decision from a valid snapshot, yet their combined decisions violate a global invariant.

Fixes depend on the model:

- Use `SERIALIZABLE` and retry rejected transactions.
- Use explicit locking on a representative/guard row to serialize the decision.
- Redesign the schema or constraints so the invariant is expressed and enforced in the DBMS.
- Perform the check and update in a single operation that the DBMS can synchronize properly.

Locking only the row each transaction intends to modify is insufficient when the business condition depends on **multiple rows**.

## 8. Other behaviors that cannot be deduced from textual order

### 8.1. Triggers can generate additional operations

A statement:

```sql
INSERT INTO orders(order_id, customer_id)
VALUES (100, 5);
```

can fire triggers that write audit logs, update summary tables, or perform extra validations depending on DBMS configuration. Seeing only one `INSERT` in a script does not mean only one table is affected.

Triggers normally execute within the statement's transaction context; trigger errors can affect the statement and transaction according to DBMS rules. You must know which triggers exist and what side effects they fire.

### 8.2. Constraints can be checked at different times

A constraint can be checked immediately when a statement executes or deferred until commit time if the DBMS and declaration support it. Therefore, a write statement succeeding does not guarantee the transaction will commit successfully.

Example of deferred constraints:

```sql
-- PostgreSQL: illustrated only with an FK declared DEFERRABLE.
BEGIN;
SET CONSTRAINTS ALL DEFERRED;

-- Perform changes that may temporarily violate FK.
-- Must restore a valid state before COMMIT.

COMMIT;
```

If the condition is still violated when checked, `COMMIT` fails or the transaction is rejected. Never assume “every SQL statement before commit ran without error, so commit will surely succeed.”

### 8.3. Sequences/identities do not necessarily roll back with the transaction

Some number generators like PostgreSQL sequences are non-transactional in a way many developers overlook: values fetched from a sequence remain consumed even if the transaction rolls back. Hence gaps in IDs do not prove lost data or partial transaction commits.

### 8.4. Operations outside the database do not roll back with SQL

If a transaction writes an order and then calls a payment API or sends an email, a database `ROLLBACK` does not retract side effects that already occurred in external systems. A textually sequential script does not create an atomic distributed transaction.

Integrated systems must design outbox patterns, idempotency, or sagas/compensation scoped to the business workflow. These are cross-resource coordination mechanisms, not automatic properties of SQL transactions.

## 9. Using locks to express concurrency conditions explicitly

When business logic requires reading a row before deciding on an update, you can use a locking read when appropriate for the DBMS.

PostgreSQL example:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 101
FOR UPDATE;

-- Application checks quantity within the same transaction.
-- If sufficient stock, update; otherwise, ROLLBACK.

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101;

COMMIT;
```

`FOR UPDATE` requests locking the selected row according to DBMS rules, forcing competing transactions that need to update that row to wait or follow the corresponding conflict mechanism.

However, explicit locks must be used deliberately:

- Keep transactions as short as possible.
- Perform checks after acquiring locks.
- For multiple rows, standardize lock acquisition order to reduce deadlocks.
- Never wait on HTTP calls or user input while holding locks.
- Handle timeout/deadlock errors and retry appropriately.

For simple operations like deducting stock, `UPDATE ... WHERE quantity >= 1` often expresses the atomic condition more cleanly than manual SELECT-then-UPDATE.

## 10. Inspecting execution plans and transaction schedules

To understand what the DBMS is actually doing, use the right tools:

### 10.1. EXPLAIN / execution plan

PostgreSQL:

```sql
EXPLAIN
SELECT *
FROM orders
WHERE customer_id = 10;
```

`EXPLAIN ANALYZE` actually executes the query to measure runtime metrics (be careful with data-modifying statements):

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE customer_id = 10;
```

MySQL:

```sql
EXPLAIN
SELECT *
FROM orders
WHERE customer_id = 10;
```

Execution plans reveal access paths, joins, estimates, and execution metrics. However, an execution plan from one run **is not a permanent contract**: statistics, data, parameters, settings, and versions can change the plan.

### 10.2. Observing transactions and blockers

PostgreSQL:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start;
```

MySQL/InnoDB (depending on version and privileges):

```sql
SELECT * FROM performance_schema.data_locks;
SELECT * FROM performance_schema.data_lock_waits;
```

To understand a production issue, combine execution plans with transaction states, lock waits, statement start/end times, and transaction age. An execution plan does not explain inter-session schedules; lock views do not replace understanding query semantics either.

## 11. A better way to prove business correctness

Never use “statement A is written before statement B” as sole proof. Analyze across these layers instead.

### 11.1. State the business invariant

For example, with inventory:

> Quantity cannot be negative; an order is only confirmed if stock was successfully reserved.

With fund transfers:

> Total money stays constant in internal transfers; both source and target exist; source balance stays non-negative; both updates commit together.

A clear invariant guides selecting the right constraints, update operations, and isolation level.

### 11.2. Push conditions into write operations or constraints

Example:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

Check the updated row count. Use CHECK, UNIQUE, FOREIGN KEY, or other constraints whenever the invariant can be expressed in the schema.

### 11.3. Define transaction boundaries

Specify exactly which operations commit/roll back together, which connection is used, and whether the framework actually applies the transaction. Also identify exceptions such as implicit DDL commits, multiple datasources, and external service calls.

### 11.4. Identify isolation level and potential conflicts

List competing sessions: two users buying the last item, two withdrawals from the same account, two workers claiming the same job, two users editing the same record. Simulate interleaved schedules to spot race conditions, lost updates, non-repeatable reads, phantoms, or write skew.

### 11.5. Design error branches and retries

Define outcomes when `UPDATE` affects 0 rows, or on unique violation, deadlock, lock timeout, serialization failure, or lost `COMMIT` response. Retry the entire transaction when required by the DBMS, and protect business operations from duplicate execution with idempotency keys where needed.

## 12. End-to-end example: confirming an order and reserving inventory

A basic flow can be implemented in a transaction as follows. Table structures are illustrative only.

```sql
BEGIN;

-- Reserve one unit of stock only if stock remains.
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity >= 1;

-- Application must verify row count = 1.
-- Otherwise, ROLLBACK and return OUT_OF_STOCK.

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 5001
  AND status = 'PENDING';

-- Application must verify row count per business rules.
-- Otherwise, ROLLBACK.

INSERT INTO order_events(order_id, event_type)
VALUES (5001, 'CONFIRMED');

COMMIT;
```

Conditions for this flow to be sound:

- All statements share the same transaction and appropriate DB resources.
- Row counts are verified on **every mandatory operation**, not just the first statement.
- If any step fails, roll back before returning the connection to the pool.
- Constraints enforce data relationships.
- If events must be published to external systems, write an outbox record within the same transaction; a separate worker dispatches events after commit.
- Retry in a controlled manner on retryable errors, and use request keys to prevent duplicate confirmations.

The SQL snippet is a flow model; row-count checks and error branches must be implemented in the application or corresponding stored procedure before commit.

## 13. Common misconceptions

| Claim | Why it is wrong | Accurate understanding |
|---|---|---|
| The first table in FROM is always read first | The optimizer is free to choose join order | FROM describes logical relations |
| The first condition in WHERE is always evaluated first | There is no general evaluation-order guarantee like that | Write safe expressions using NULLIF/CASE/constraints |
| SELECT always returns rows in insertion order | SQL does not guarantee output order without ORDER BY | Specify explicit ordering and tie-breakers |
| Because an SQL statement ran earlier, another transaction cannot interleave | Other sessions have independent execution schedules | Account for isolation, locks, and snapshots |
| Calling BEGIN locks all relevant rows immediately | Locks are normally acquired when statements need them | Observe actual locked resources |
| An UPDATE that throws no error updated the intended data | 0 rows may have been updated | Check row counts and predicates |
| All statements finishing cleanly guarantees COMMIT succeeds | Deferred constraints or commit errors can occur | Check the commit result |
| Using a transaction rolls back external API calls too | SQL transactions only manage resources participating in that transaction | Use outbox/saga/idempotency |
| SERIALIZABLE means the DBMS runs transactions physically one-by-one | It can run concurrently and detect conflicts | Outcomes must be equivalent to a serial schedule |
| The current execution plan will never change | Plans can change with statistics and data | Re-measure under representative conditions |

## 14. Thinking exercises using execution schedules

### Exercise 1: LIMIT without ORDER BY

The query `SELECT id FROM orders LIMIT 5` ran today and returned the same first five IDs as last time.

**Question:** Can we build a stable pagination API relying on that order?

**Explanation:** No. There is no guaranteed order. You must sort by a stable key tuple and design proper pagination (e.g., keyset pagination with a unique key).

### Exercise 2: Two sessions buying the last item

T1 and T2 both read inventory equal to 1, then each writes quantity 0 and commits.

**Question:** Why is having each transaction run SELECT before UPDATE still insufficient?

**Explanation:** Both SELECTs can read the same snapshot before the other transaction commits. Two independent decisions are made on stale data. Use a conditional UPDATE and check the row count, or an appropriate locking mechanism.

### Exercise 3: WHERE with a division-guard condition

An SQL query checks `denominator <> 0 AND numerator / denominator > 2`.

**Question:** Can we be certain the division only runs after the denominator is checked?

**Explanation:** Do not rely on that evaluation order. Use `NULLIF(denominator, 0)` or a safe form supported by the DBMS.

### Exercise 4: Two doctors going off call together

T1 and T2 both read the count of on-call doctors as 2; each updates a different row to FALSE and commits.

**Question:** Why does locking the modified row not necessarily protect the “at least one person on call” condition?

**Explanation:** The condition depends on a multi-row set. Two transactions can modify two different rows without direct write–write conflict; you need serializable isolation, a guard row, appropriate range locking, or constraint design.

### Exercise 5: Execution plan changes after adding an index

A query that used to scan a table in a stable order returns rows in a different order after adding an index, even with identical data.

**Question:** Did the DBMS have a bug?

**Explanation:** Not necessarily. Queries without ORDER BY do not specify output order. Adding an index can cause the optimizer to pick a different access path.

### Exercise 6: UPDATE succeeds, COMMIT fails

The application executes an UPDATE with no error, yet receives a constraint error at COMMIT.

**Question:** Can business success be returned?

**Explanation:** No. You must handle the commit result; earlier statements succeeding does not prove the transaction was confirmed.

## Conclusion

SQL statement order is part of the story, yet it is not complete proof of correctness. **SQL semantics** determine logical results; the **query optimizer** chooses the physical plan; **transaction and isolation mechanisms** govern how sessions see, wait, and conflict; **constraints and update predicates** protect invariants; and **error handling and retries** determine whether the application reflects the true outcome.

When evaluating a database business flow, prove invariants, define transaction boundaries, analyze possible concurrent schedules, check row counts and constraints, choose an appropriate isolation level, and handle all commit/rollback outcomes. That is a far more reliable foundation than merely reading SQL lines from top to bottom.
