# Reading Then Updating Without Protecting the Read Data

A very common concurrency bug occurs when an application reads data, makes a decision based on the value just read, and then updates it later without protecting the relationship between the two steps. In the intervening time, another transaction can modify the data. The application continues using the stale read result and may overwrite the newer change, perform an action that is no longer valid, or break a business invariant.

This antipattern is commonly referred to as **read-then-write**, **check-then-act**, or **stale-read update**. The SELECT statement itself is not wrong; the problem is that the decision at the write step does not verify whether the data is still in the state the application read.

For example, a warehouse has 5 items in stock. Two requests both read a quantity of 5, and each wants to sell 4 items. Both see sufficient stock. If each request writes back a quantity calculated from the old value, the system may record an incorrect result or oversell inventory. One transaction may have committed after the other request read the data but before it performed the update.

This article explains the race window between reading and writing, common failure modes, and how to protect read data using atomic update statements, version checks, pessimistic locking, constraints, or an appropriate isolation level.

## 1. The antipattern: read, check, then update

Application code often looks like this:

~~~java
ProductStock stock = repository.findByProductId(productId);

if (stock.getQuantity() >= requested) {
    stock.setQuantity(stock.getQuantity() - requested);
    repository.save(stock);
}
~~~

When there is only a single request, the code appears correct:

1. Read the current quantity.
2. Check for sufficient stock.
3. Subtract the quantity to sell.
4. Save the result.

However, when two requests run concurrently, both may read the same value before either one writes.

Suppose the initial stock is 5, and both A and B want to sell 4:

~~~text
Time            Request A                    Request B
----------------------------------------------------------------
T1              SELECT quantity -> 5
T2                                           SELECT quantity -> 5
T3              check 5 >= 4: true
T4                                           check 5 >= 4: true
T5              compute new quantity = 1
T6                                           compute new quantity = 1
T7              UPDATE quantity = 1
T8              COMMIT
T9                                           UPDATE quantity = 1
T10                                          COMMIT
~~~

The final state is 1, even though the two orders sold a total of 8 items. One deduction was lost. If the system only looks at the `quantity` column, it may fail to detect that it accepted two orders exceeding available inventory.

This is a lost update combined with a check-then-act race. The problem is not solved merely by wrapping the SELECT and UPDATE inside a transaction at the default isolation level.

## 2. Why doesn't a transaction automatically protect SELECT results?

A transaction groups statements into a single commit/rollback unit. It does not mean that all read data is automatically locked until the transaction finishes.

In many DBMSs, READ COMMITTED allows one transaction to read a committed value, then another transaction to update and commit, and then the first transaction to continue running. If the first transaction's UPDATE only filters by ID and writes a precomputed absolute value, it can overwrite the newer data.

~~~text
Transaction A                         Transaction B
BEGIN                                  BEGIN
SELECT quantity = 5
                                       SELECT quantity = 5
                                       UPDATE quantity = 1
                                       COMMIT
UPDATE quantity = 1
COMMIT
~~~

Transaction A can still commit after B because the UPDATE statement does not state that it is only allowed to write if `quantity` is still 5 or if the version still matches the value A read.

### Plain SELECT vs. locking SELECT

A plain SELECT typically reads according to the DBMS's isolation/MVCC semantics. It does not necessarily hold a lock that prevents other transactions from updating the row after the SELECT finishes.

A locking read such as `SELECT ... FOR UPDATE` can request a row lock within the transaction so that other transactions cannot update that resource until the lock is released. However, syntax and semantics vary by DBMS; the lock must be acquired before making the decision and must be in the same transaction as the write operation.

### Autocommit makes the race window more obvious

If each statement runs in its own autocommit transaction, SELECT and UPDATE can be two completely separate transactions:

~~~text
Transaction 1: SELECT quantity -> COMMIT
                  unprotected time window
Transaction 2: UPDATE quantity -> COMMIT
~~~

Disabling autocommit and wrapping the two statements in a single transaction is still insufficient if isolation/locking does not protect the data that was read. A specific mechanism suited to the invariant must be chosen.

## 3. Distinguishing the failure modes

Read-then-update without protecting the read data can lead to several phenomena:

| Phenomenon | Description | Example |
|---|---|---|
| Lost update | Overwriting another transaction's change | Two users edit the same record; the later save writes the entire stale object |
| Check-then-act race | A condition was true at read time but is no longer true at write time | Two requests both see stock available and both sell |
| Stale state overwrite | Writing old data over a newer state | A form is left open for a long time, and the user saves all the old fields |
| Duplicate creation | Both check that no record exists and both INSERT | Two requests simultaneously create the same username/email |
| Invalid state transition | Deciding a state transition based on a stale state | Two workers simultaneously process a PENDING order |
| Write skew | Two transactions read the same multi-row invariant and write to different rows | Two doctors simultaneously turn off their on-call status, leaving no one on call |

Not every case requires the same fix. A single row being overwritten can be protected by a version or an atomic UPDATE; uniqueness typically requires a unique constraint; a multi-row invariant may require a guard row or SERIALIZABLE.

## 4. First fix: move the condition into the UPDATE statement itself

If the decision can be expressed as a condition on the row being updated, combine the check and the modification into a single atomic DML statement.

Instead of reading `quantity` and computing an absolute value in the application:

~~~sql
SELECT quantity
FROM product_stock
WHERE product_id = :product_id;

-- Application checks and computes new quantity.

UPDATE product_stock
SET quantity = :quantity_calculated_in_application
WHERE product_id = :product_id;
~~~

Use:

~~~sql
UPDATE product_stock
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND :requested > 0
  AND quantity >= :requested;
~~~

The DBMS evaluates the condition on the current `quantity` and subtracts the amount in the same update operation. If two requests contend on the same row, the DBMS coordinates the writes; the request that runs later evaluates the condition against the value according to the DBMS's update semantics.

### Interpreting the affected row count

The application must check affected rows:

- **1 row:** update succeeded; stock was reserved/deducted.
- **0 rows:** the product does not exist, stock is insufficient, or another condition is no longer true.

If the API needs to distinguish between "product not found" and "out of stock," an additional query can be executed after the UPDATE matches no rows. However, the final decision on deducting inventory must reside in the conditional UPDATE.

Do not assume every driver reports affected rows identically in all cases, especially for an UPDATE that assigns the same value or under certain client options. With the statement above, `quantity` changes whenever `requested` is positive, though you should still verify the semantics of your driver.

### Adding a CHECK constraint as a final safeguard

~~~sql
ALTER TABLE product_stock
ADD CONSTRAINT ck_product_stock_nonnegative
CHECK (quantity >= 0);
~~~

CHECK ensures no transaction commits a negative `quantity`. It does not replace the `quantity >= requested` condition in the UPDATE: if the application mistakenly writes a positive value, the constraint does not know which order was accepted or how much should have been deducted.

## 5. Relative addition/subtraction vs. writing an absolute value

The two update patterns below have different concurrency semantics.

**Writing an absolute value from a stale snapshot:**

~~~sql
UPDATE account
SET balance = :balance_calculated_before
WHERE account_id = :id;
~~~

The new value is computed from data the application read earlier. If the data changed between the read and the write, the statement can overwrite that change.

**Relative update on the current value:**

~~~sql
UPDATE account
SET balance = balance + :delta
WHERE account_id = :id;
~~~

The DBMS applies the addition to the current value at the time the UPDATE executes. With two independent additions, both can be preserved rather than one absolute assignment overwriting the other.

However, relative updates do not automatically enforce every rule. If the balance must not become negative, add a condition:

~~~sql
UPDATE account
SET balance = balance - :withdrawal
WHERE account_id = :id
  AND :withdrawal > 0
  AND balance >= :withdrawal;
~~~

If an operation must modify multiple rows—such as transferring money from A to B—both UPDATEs must be in the same transaction, and the application must check the affected row count of each step. If the second step fails, roll back the entire transaction.

## 6. Fix via optimistic locking: verify the version that was read

When the application needs to read data, perform business-layer calculations, and then save, optimistic locking is often suitable. Each row has a `version` column that increments after every successful update.

Example table:

~~~sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

The application reads:

~~~sql
SELECT product_id, name, price, version
FROM product
WHERE product_id = :id;
~~~

Suppose it reads version 7. When saving, it must include the read version in the WHERE clause and increment the version in the same statement:

~~~sql
UPDATE product
SET name = :new_name,
    price = :new_price,
    version = version + 1
WHERE product_id = :id
  AND version = :expected_version;
~~~

If another transaction already updated the row and bumped the version to 8, the UPDATE with `expected_version = 7` affects 0 rows. The application knows the data has changed since the read and can return a conflict, reload, and merge.

### Two-session schedule

Initial state: product 10 has price 500000, version 7.

| Step | Session A | Session B |
|---|---|---|
| 1 | Reads price 500000, version 7 | |
| 2 | | Reads price 500000, version 7 |
| 3 | Updates price 520000, version 8; affected rows = 1 | |
| 4 | Commit | |
| 5 | | Updates based on version 7; affected rows = 0 |

Session B does not get a false success. It must decide whether to re-read the new data and reapply the business intent or return a conflict error to the user.

### Version must be updated by every write path

If an ORM uses `@Version` but a batch job or native SQL modifies the row without incrementing the version, an entity holding the old version can still overwrite newer data. Every business-relevant write path must honor the version contract, including:

- ORM-managed entity updates.
- JPQL/HQL bulk DML.
- Native SQL and JDBC.
- Batch imports.
- Stored procedures or triggers.
- Operational scripts and background jobs.

Bulk DML usually bypasses ORM dirty checking and automatic optimistic locking. To preserve version semantics, bulk statements must explicitly add a version predicate when comparing against a specific snapshot, or increment the version on modified rows so that previously read entities become stale.

## 7. Fix via pessimistic locking: lock before reading for a decision

When conflicts are frequent or business rules require that only one transaction makes a decision on a row at a time, pessimistic locking can be used.

Example using PostgreSQL/MySQL syntax:

~~~sql
BEGIN;

SELECT quantity
FROM product_stock
WHERE product_id = :product_id
FOR UPDATE;

-- Check quantity within the transaction holding the lock.

UPDATE product_stock
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;

COMMIT;
~~~

`SELECT ... FOR UPDATE` requests a lock on the row until the transaction ends. Other transactions attempting to update that row must wait or receive an error depending on the query and timeout settings. Once the first transaction commits, the next transaction proceeds and can read the updated value.

### The lock must be acquired before checking

The following pattern does not protect the decision:

~~~sql
BEGIN;

SELECT quantity
FROM product_stock
WHERE product_id = :product_id;

-- Wait or perform lengthy application processing.

SELECT quantity
FROM product_stock
WHERE product_id = :product_id
FOR UPDATE;

-- The data read in the first SELECT is no longer a reliable basis.
~~~

If locking is needed, acquire the lock before reading the value used for the decision. After acquiring the lock, perform the check and write within the same transaction.

### Trade-offs of pessimistic locking

- Other transactions may have to wait, increasing latency.
- Long-running transactions hold locks for a long time and can cause lock timeouts or deadlocks.
- If threads acquire locks in different orders, deadlocks can occur.
- If the query lacks a suitable index, the lock scope may be broader than expected depending on the DBMS.
- Holding locks while calling external APIs or waiting on user input is a risky design.

Standardize lock acquisition order, keep transactions short, and lock only the necessary scope. If a hot row experiences constant contention, consider atomic DML or a different data model.

## 8. Using SERIALIZABLE when decisions depend on a predicate or multiple rows

A version on a single row cannot protect all multi-row invariants. For example, suppose the rule is "each department must have at least one doctor on call." Two transactions can both read two doctors currently on call, and then each turns off a different row. Each row's version still matches, yet the aggregate result is broken.

When a decision depends on a predicate or a set of rows, you may need SERIALIZABLE, a guard row, or a specialized constraint.

Logic example:

~~~text
BEGIN SERIALIZABLE
  count doctors currently on call in the department
  if the change reduces the on-call count to 0:
      reject
  update doctor status
COMMIT
~~~

The DBMS guarantees that the accepted schedule is equivalent to a valid serial order. A transaction may be blocked or aborted with a serialization failure. The application must roll back and retry the entire transaction on a fresh snapshot if the operation is safe to re-run.

### Guard row

An explicit coordination technique is to create a row representing the business scope, such as one row per department. Every transaction that changes the on-call schedule locks the guard row before counting and updating.

~~~sql
BEGIN;

SELECT department_id
FROM department_guard
WHERE department_id = :department_id
FOR UPDATE;

SELECT COUNT(*)
FROM doctor_duty
WHERE department_id = :department_id
  AND on_call = TRUE;

-- Check the invariant and update.

COMMIT;
~~~

A guard row turns multiple related changes into a single shared coordination point. Every write path affecting the invariant must follow the same protocol. If any write path bypasses the guard, protection is incomplete.

## 9. What constraints protect and what they do not

Constraints are database-level guardrails and are usually the best place to enforce rules that can be expressed directly.

| Rule | Common mechanism |
|---|---|
| Unique ID | PRIMARY KEY |
| Unique Email/SKU | UNIQUE |
| Non-negative quantity or price | CHECK |
| Child row must have a parent row | FOREIGN KEY |
| Two bookings cannot overlap in time | Exclusion/range constraint if supported by DBMS, or appropriate predicate coordination |
| Sum across multiple rows does not exceed a limit | Atomic aggregate/guard/serializable or appropriate data model |

Do not write a SELECT to check non-existence followed by an INSERT and assume the transaction guarantees uniqueness. Two transactions can both observe no existing row. A UNIQUE constraint must be the final guardrail; one transaction wins, and the other receives a unique violation or a conflict result depending on the UPSERT syntax.

Standard CHECK constraints evaluate expressions on the current row, not as a general-purpose tool to run COUNT or SUM across other rows. Using triggers without proper locking or concurrency checks can still introduce race conditions.

## 10. Status updates: check the old status directly in WHERE

Another read-then-update bug occurs when multiple workers concurrently pick up an item in the PENDING state.

Error-prone pattern:

~~~text
SELECT status
if status == PENDING:
    execute business logic
    UPDATE status = PROCESSING
~~~

Two workers can both read PENDING and both start processing.

Turn claiming the work into a conditional update:

~~~sql
UPDATE job
SET status = 'PROCESSING',
    worker_id = :worker_id,
    started_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id
  AND status = 'PENDING';
~~~

Only the worker receiving `affected rows = 1` is considered to have claimed the job. A worker receiving 0 rows must treat the job as already claimed by another worker or having changed status.

If the processing claim has an expiration time, add `lease_until`, a claim token, a heartbeat, and an ACK condition matching the current token. A status-changing UPDATE alone does not handle a dead worker or an old worker waking up after its lease has expired.

## 11. DBMS differences in reading and locking

Do not assume the same SELECT-then-UPDATE schedule will block or return the same results across all DBMSs. Document the database engine, isolation level, storage engine, and configuration.

| DBMS | Behavior to note |
|---|---|
| PostgreSQL | READ COMMITTED creates a new snapshot per statement; plain SELECT does not lock rows against UPDATE; `SELECT FOR UPDATE` acquires a row lock. REPEATABLE READ uses a stable snapshot and can allow write skew; SERIALIZABLE uses SSI and can return SQLSTATE 40001. |
| MySQL/InnoDB | Default is typically REPEATABLE READ; consistent SELECT and `SELECT ... FOR UPDATE` have different semantics. Locking reads read according to current locking rules. Gap/next-key locks can protect ranges in certain queries and isolation levels. |
| SQL Server | READ COMMITTED can use locking or row versioning depending on the `READ_COMMITTED_SNAPSHOT` setting. `UPDLOCK` requests an update lock; `HOLDLOCK` has semantics equivalent to SERIALIZABLE for the table reference within its scope. |
| Oracle | Plain SELECT uses read consistency and does not lock rows to block writers. `SELECT FOR UPDATE` locks rows; SERIALIZABLE can raise `ORA-08177` when a transaction cannot serialize. |

### SQL Server example with update lock

~~~sql
BEGIN TRANSACTION;

SELECT quantity
FROM dbo.ProductStock WITH (UPDLOCK, ROWLOCK)
WHERE product_id = @product_id;

-- Check the value while holding the update lock.

UPDATE dbo.ProductStock
SET quantity = quantity - @requested
WHERE product_id = @product_id
  AND quantity >= @requested;

COMMIT TRANSACTION;
~~~

This is an illustrative pattern. If you need to protect a predicate/range or non-existent rows, you may need SERIALIZABLE/HOLDLOCK and an appropriate index. `ROWLOCK` is a hint, not an absolute guarantee that the engine will use only row locks in all situations.

### Oracle example

~~~sql
SELECT quantity
FROM product_stock
WHERE product_id = :product_id
FOR UPDATE;
~~~

Oracle holds the row lock until the transaction ends. If the application needs `NOWAIT` or `WAIT n` seconds, locking clauses can be added depending on the version. Do not hold locks while calling external services.

## 12. ORMs do not automatically protect every statement

An ORM can automatically append a version predicate when updating a managed entity if optimistic locking is configured in the mapping, such as JPA `@Version` or an EF Core concurrency token.

However, the following write paths typically bypass automatic dirty checking and version checks:

- JPQL/HQL bulk UPDATE or DELETE.
- Native SQL.
- JDBC/Dapper.
- EF Core `ExecuteUpdate`/`ExecuteDelete`.
- Batch jobs or scripts outside the ORM.

Example of a native UPDATE filtering only by ID:

~~~sql
UPDATE product
SET price = :price
WHERE product_id = :id;
~~~

This statement does not check the old version even if the entity has `@Version`. If an optimistic check is needed, you must write:

~~~sql
UPDATE product
SET price = :price,
    version = version + 1
WHERE product_id = :id
  AND version = :expected_version;
~~~

After bulk DML, the persistence context/change tracker may still hold stale entities. Flush pending changes before running bulk operations if needed, then clear/reload/refresh affected entities within the appropriate scope. Do not continue saving an old object without understanding its state.

## 13. A transaction does not make external side effects atomic

If code reads data, updates the database, and then calls an external API within the same transactional method, a database rollback cannot undo an API call that already succeeded.

Example:

~~~text
BEGIN database transaction
  read inventory
  check sufficient stock
  update inventory
  call Payment API
  Payment succeeds
  DB transaction hits deadlock and rolls back
END
~~~

The database can roll back inventory while Payment has already charged the customer. On retry, the application risks charging again.

Keep DB transactions short and use an idempotency key for external APIs. If you need to publish messages after commit, use a transactional outbox. If a workflow spans multiple services, consider a saga and compensation. Do not treat a framework's transaction annotation as a distributed transaction.

## 14. Testing unprotected read-then-update bugs

A good test must reproduce a specific interleaving using two independent connections.

### Scenario A: proving stale overwrite

Initial state:

| product_id | quantity |
|---:|---:|
| 101 | 5 |

Schedule:

1. Session A reads `quantity = 5`.
2. Session B reads `quantity = 5`.
3. A writes `quantity = 1` and commits.
4. B writes `quantity = 1` using the value computed from its stale read and commits.
5. Read the final state.

Expected result: `quantity = 1` even though the two requests sold a total of 8. This proves that an absolute write from a stale snapshot lost an update.

### Scenario B: proving conditional UPDATE prevents overselling

Reset `quantity` to 5. Both sessions run:

~~~sql
UPDATE product_stock
SET quantity = quantity - 4
WHERE product_id = 101
  AND quantity >= 4;
~~~

Expected result:

- One session updates 1 row and deducts stock from 5 to 1.
- The other session updates 0 rows because `quantity >= 4` is no longer true.
- The final state is 1; only one request is accepted.

Which session wins may vary. What must be asserted is that the total number of successful requests equals one and `quantity` is non-negative.

### Scenario C: proving optimistic version check

1. A and B both read version 7.
2. A runs UPDATE with `WHERE version = 7` and increments version to 8; affected rows = 1.
3. B runs UPDATE still with `WHERE version = 7`; affected rows = 0.
4. B returns a conflict or reloads the data according to business logic.

Expected result is no silent update from a stale version.

### Scenario D: proving pessimistic locking

1. A executes BEGIN and `SELECT ... FOR UPDATE` on the inventory row.
2. B attempts `SELECT FOR UPDATE` or UPDATE on the same row.
3. B must wait or receive an error depending on timeout/lock mode.
4. A checks, updates, and COMMITs.
5. B proceeds, reads the appropriate state, and makes its decision.

Record lock waits and final state. Do not merely assert that B was blocked; verify that B did not use a value read prior to acquiring the lock.

## 15. Avoid sleep-dependent tests

Do not rely on fixed sleeps hoping two requests will read at the same time. CI machines, OS schedulers, and database load can alter execution timing.

In integration tests, use a barrier/latch:

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowUpdate = new CountDownLatch(1);

// Each transaction:
var state = readStock();
bothRead.countDown();
bothRead.await(timeout);
allowUpdate.await(timeout);
performUpdateUsingReadState(state);
~~~

This pseudocode illustrates synchronization. Real tests must include a timeout on every barrier to avoid hanging. Use two separate connections and verify the DBMS/transaction state after the test.

## 16. Signs that an application has a stale-read bug

Common symptoms:

- Balances or quantities are overwritten back to old values.
- Two requests both receive success when only one should have been allowed.
- An order reverts from a newer status back to an older status.
- Duplicate records are created even though the code ran a SELECT check beforehand.
- Data behaves unexpectedly when a user leaves a form open for a long time before clicking Save.
- The ORM throws optimistic lock exceptions on some write paths while native SQL silently overwrites data.
- Batch jobs running concurrently with APIs cause changes to be lost.

When investigating, correlate request logs with transactions/sessions, inspect the initial SELECT and the final UPDATE, and check WHERE conditions, version tokens, and affected row counts. Looking only at the final UPDATE may not reveal that a stale value was read and used in calculations.

## 17. Incomplete fixes

| Approach | Why it is insufficient |
|---|---|
| Wrapping SELECT and UPDATE in BEGIN/COMMIT only | Default isolation may not hold locks protecting the read data |
| Adding another checking SELECT right before UPDATE | Another transaction can still write between the new SELECT and the UPDATE |
| Checking in the UI | Multiple requests can simultaneously pass client-side checks |
| Only adding a version column | Not every UPDATE automatically checks that column |
| Only using ORM `@Version` | Native/bulk SQL can bypass version semantics |
| Increasing timeouts | Does not prevent stale overwrites or check-then-act races |
| Retrying the final UPDATE | May reuse values and decisions from a stale snapshot |
| Adding application-level locks bypassed by some write paths | The protocol does not protect all data |
| Using only `CHECK quantity >= 0` | Does not prevent overselling/overbooking rules if wrong data remains non-negative |

## 18. Choosing a mechanism by decision type

| Business question | Mechanism to consider first |
|---|---|
| Can it be updated with an addition/subtraction on the current value? | Atomic UPDATE |
| Is there a simple condition on the row being written? | Conditional UPDATE and affected-row check |
| Do users read and edit an entity over a long period? | Optimistic version check |
| Are conflicts frequent on a single row and operations need serialization? | `SELECT FOR UPDATE` or equivalent locking mechanism |
| Is there an invariant involving multiple rows or a predicate? | Appropriate constraint, guard row, or SERIALIZABLE |
| Need to prevent two requests from creating the same business key? | UNIQUE constraint and appropriate INSERT/UPSERT |
| Do workers compete to claim a job status? | Conditional claim, lease/token, and conditional ACK |
| Are there side effects outside the database? | Idempotency, outbox, or saga alongside local transactions |

Multiple mechanisms can be combined. For example, deduct inventory using a conditional UPDATE, keep `CHECK quantity >= 0` as a final guardrail, and write the order together with the inventory change in one transaction. If the operation also emits an event, write to the outbox in the same transaction.

## 19. Checklist before saving read data

Before writing code using the SELECT-then-UPDATE pattern, answer these questions:

1. Can the read value be changed by another transaction before the write occurs?
2. Does the business decision still hold if the value changes?
3. Can the condition and update be combined into a single atomic UPDATE?
4. If not, is there a version token for compare-and-swap?
5. If locking is needed, is the lock acquired before reading and held in the same transaction?
6. Does the invariant depend on multiple rows or a predicate?
7. Are there database constraints enforcing the rule across all write paths?
8. Do bulk/native SQL and background jobs obey the same mechanism?
9. When `affected rows = 0` or an optimistic conflict occurs, how does the application respond?
10. Does a retry re-run the entire transaction with fresh data?
11. Are there external side effects requiring idempotency/outbox?
12. Do integration tests reproduce two interleaved sessions?

## 20. Closing principle

Reading data and updating it afterward is a normal application pattern; bugs arise when the write decision still relies on the read data without verifying that it remains valid. A transaction alone does not protect every SELECT result. You need to move conditions into the UPDATE statement, use version checks, lock before reading, or use constraints or SERIALIZABLE depending on the invariant's scope.

Let the database evaluate conditions at write time and check the affected row count. For long-lived entity edits, use optimistic locking; for frequent contention, consider pessimistic locking; for multi-row invariants, protect the predicate or business scope; for external side effects, add idempotency and an outbox. The goal is to prevent a decision based on a stale state from silently overwriting or corrupting a newer state.
