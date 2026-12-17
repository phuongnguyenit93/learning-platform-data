# Lost Updates and Check-Then-Act Operations

A warehouse has **10 units** of a product left. Two staff members process orders simultaneously, each needing to take 7 units. Both read the inventory as 10, both conclude "enough stock," and each writes the new inventory as 3. If the system does not coordinate the two transactions, the warehouse may confirm **14 units sold when there were only 10 initially**. One update overwrote the result of the other; this is a **lost update**. Checking a quantity and only then performing an action also creates a **check-then-act race condition**: a condition true at check time may no longer be true at write time.

Both problems frequently appear in multi-user applications where transactions read and write the same data. Handling them requires combining **atomic SQL statements, locks, integrity constraints, transaction isolation levels, and retry logic**. You cannot rely solely on each individual SQL statement running without error.

This lesson belongs to the **Concurrent Access** chapter of the **DATABASE_FUNDAMENTALS** module. Its content connects directly to transactions, locks, constraints, SQL, consistency, indexes, and DBMS operations. Examples use PostgreSQL; exact locking and isolation level behaviors can differ across database management systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **lost update** and **check-then-act** using execution schedules of two concurrent transactions.
2. Distinguish reading stale data from updating against the DBMS's current value.
3. Use **atomic conditional UPDATE** to check conditions and modify data in the same statement.
4. Use **SELECT ... FOR UPDATE** to lock rows before reading and deciding to update.
5. Use **optimistic concurrency control** with a version column and checked update conditions.
6. Use PK, UNIQUE, CHECK, and operations such as `INSERT ... ON CONFLICT` to protect anti-duplication rules.
7. Compare how PostgreSQL handles `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`.
8. Recognize deadlocks, serialization failures, and ambiguous outcomes when clients disconnect; build a safe retry strategy.

## 2. Concurrent Access and Execution Schedules

A **transaction** consists of one or more read/write statements managed by the DBMS as a single unit. When multiple users work simultaneously, operations can interleave.

For example:

- Transaction **T1** reads inventory.
- Transaction **T2** also reads inventory before T1 writes.
- T1 and T2 both make decisions based on an old value.
- A later write can overwrite or invalidate the earlier transaction's result.

This is why we must examine **execution schedules**, meaning the order of operations across multiple transactions, rather than only reading individual SQL statements in isolation.

### 2.1. Illustrative Inventory Table

We use a product with:

| product_id | product_name | available_qty | version |
|---:|---|---:|---:|
| 1 | Mechanical Keyboard | 10 | 0 |

Meaning:

- `available_qty`: quantity still available to sell.
- `version`: version number, incremented each time a transaction successfully updates this row.
- Business rule: inventory must not be negative; a sales request may be accepted only if sufficient quantity remains.

The goal when two people both try to buy 7 units is that **only one request succeeds**, and the other must be rejected or retried after checking the new inventory.

## 3. Lost Update

A lost update occurs when two transactions both read a value, compute a new value based on that data themselves, and write results such that one transaction's change overwrites the other's.

### 3.1. Example with Two PostgreSQL Sessions

Suppose both sessions read `available_qty = 10` and the application computes `10 - 7 = 3`.

| Time | Session T1 | Session T2 |
|---|---|---|
| 1 | `BEGIN` | |
| 2 | `SELECT available_qty` → 10 | |
| 3 | | `BEGIN` |
| 4 | | `SELECT available_qty` → 10 |
| 5 | `UPDATE ... SET available_qty = 3` | |
| 6 | `COMMIT` | |
| 7 | | `UPDATE ... SET available_qty = 3` |
| 8 | | `COMMIT` |

The final state is 3. Both requests were treated as successful by the application, yet inventory decreased by 7 instead of 14. One deduction was **lost** because the later write set the same constant computed from stale data.

### 3.2. SQL to Reproduce the Bug

Prepare the table in a practice database:

```sql
CREATE SCHEMA training_concurrency;

CREATE TABLE training_concurrency.inventory (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO training_concurrency.inventory
    (product_id, product_name, available_qty)
VALUES (1, 'Mechanical Keyboard', 10);
```

Run the commands below in **two separate SQL sessions**. The interleaving order matters.

**Session T1:**

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
-- 10

-- Application computes 10 - 7 = 3.
UPDATE training_concurrency.inventory
SET available_qty = 3
WHERE product_id = 1;

COMMIT;
```

**Session T2** must start and read the value 10 **before T1 executes its UPDATE**:

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
-- 10

-- After T1 commits, T2 writes the value 3 computed from the stale read.
UPDATE training_concurrency.inventory
SET available_qty = 3
WHERE product_id = 1;

COMMIT;
```

If T2 sends the `UPDATE` while T1 still holds the row lock, T2's statement waits. Once T1 commits, under PostgreSQL's default `READ COMMITTED`, T2 can update the latest row version yet still set `available_qty = 3` because that value is a constant precomputed by the application. T1's result is overwritten in business terms.

`CHECK (available_qty >= 0)` does not prevent this bug: 3 is still non-negative. The constraint protects the **value domain**, not whether two sales requests consumed the same old stock.

### 3.3. Why Does UPDATE Still Lose Updates Even Though It Locks?

PostgreSQL locks the row during an update and prevents two concurrent UPDATEs from writing to the same row version in an uncontrolled way. However, the row lock cannot know that the application previously read 10 and computed 3 externally.

T2 can wait for T1 and then write 3 onto the latest version. This is physically serialized at write time, yet **the written value was computed from an old state**. Locking must be combined with appropriate calculation or conditional update logic.

## 4. Check-Then-Act

**Check-then-act** is the processing pattern:

1. Read or check a condition.
2. If the condition is true, perform an action.

The problem arises when there is a gap between the two steps and another transaction can modify the data in that interval. This phenomenon is also called **TOCTOU (time-of-check to time-of-use)**.

### 4.1. Two People Placing Orders Together

Two staff members both run:

```sql
SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
```

Each sees 10, then the application checks `available_qty >= 7` and decides to create an order. If both create orders without reserving stock or doing a conditional inventory update, the system can accept orders for 14 units when only 10 exist.

A successful read does not grant exclusive ownership over the value read. **The condition must be checked at the time the change takes effect**, or protected by locks/constraints.

### 4.2. Common Check-Then-Act Scenarios

| Workflow | Check Step | Subsequent Action | Concurrency Risk |
|---|---|---|---|
| Ticket booking | Check seat availability | Insert reservation | Two people receive the same seat |
| Username signup | Check username does not exist | INSERT account | Two sessions create the same username |
| Inventory deduction | Check quantity is sufficient | Deduct quantity, create order | Overselling inventory |
| Member limit | Count current members | Add member | Exceeding limit |
| Task state transition | Check status is `PENDING` | Change to `APPROVED` | Two people approve or overwrite decision |

Not every check is wrong. The issue is that **the condition can be altered by another transaction** without the system locking, re-checking, or protecting it with a constraint.

## 5. Solution 1: Atomic Conditional UPDATE

A usually simple and effective approach is combining **condition checking and updating** into a single statement:

```sql
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 7
WHERE product_id = 1
  AND available_qty >= 7
RETURNING product_id, available_qty;
```

Key points:

- The DBMS checks `available_qty >= 7` and updates in the same SQL operation.
- When two sessions run concurrently, updates on the same row are coordinated by row locks.
- In PostgreSQL `READ COMMITTED`, if an UPDATE must wait for another transaction updating the same row, PostgreSQL re-evaluates the WHERE condition against the latest row version before updating.
- After the first session reduces 10 to 3 and commits, the second session re-evaluates `available_qty >= 7`; the condition is false, so no rows are updated.

### 5.1. How to Interpret RETURNING Results

| Result | Meaning | Application Handling |
|---|---|---|
| Returns exactly 1 row | Reserved/deducted quantity per condition | Proceed to create order in the same transaction and commit |
| Returns no rows | No matching product or insufficient quantity | Reject request or report out-of-stock |
| Raises SQL error | Transaction/statement failed | Roll back and classify error; do not treat as success |

Never ignore the returned row count. If the statement updates no rows and the application still creates the order, the check has been separated from the action and the check-then-act bug returns.

### 5.2. Combining Stock Deduction and Reservation Creation

The example below combines updating inventory and inserting a reservation record into **one statement**:

```sql
CREATE TABLE training_concurrency.reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES training_concurrency.inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    request_key UUID NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```sql
WITH reserved AS (
    UPDATE training_concurrency.inventory
    SET available_qty = available_qty - $2
    WHERE product_id = $1
      AND $2 > 0
      AND available_qty >= $2
    RETURNING product_id
)
INSERT INTO training_concurrency.reservations
    (product_id, quantity, request_key)
SELECT product_id, $2, $3
FROM reserved
RETURNING reservation_id, product_id, quantity;
```

`$1`, `$2`, `$3` are prepared statement parameters (product ID, quantity, and request key respectively). If stock is insufficient, the `reserved` CTE returns 0 rows so no reservation is inserted. If INSERT violates the UNIQUE constraint on `request_key`, the entire statement fails; the inventory change in the same statement is not committed separately.

On retries with the same `request_key`, the application should handle the duplicate-key error by reading the existing reservation to return the previous result rather than performing a new inventory deduction. Do not naively use `ON CONFLICT DO NOTHING` in this statement: if the CTE already decremented inventory while INSERT was skipped due to conflict, the application might inadvertently commit the stock deduction. Design idempotency so the entire operation is handled as a single unit.

### 5.3. Why Does This Prevent Lost Updates?

The two transactions no longer write a constant computed from a stale read. They both ask the DBMS to execute:

```text
available_qty = current value - requested quantity
```

subject to `available_qty >= requested quantity`. Operations on the same row are serialized by locking and re-evaluating conditions according to the isolation level. One transaction succeeds in reducing the quantity; the other sees the new quantity and cannot reduce further if insufficient.

**This is usually the best choice** when the business rule can be expressed as a conditional UPDATE on the same row.

## 6. Solution 2: SELECT ... FOR UPDATE

When business logic needs to read multiple attributes, perform calculations, or check several conditions before updating, you can lock the row first:

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1
FOR UPDATE;

-- The application checks the quantity just read.
-- If sufficient:
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 7
WHERE product_id = 1;

-- Insert related order/reservation in the same transaction.
COMMIT;
```

`FOR UPDATE` acquires an appropriate row lock until the transaction ends. Other transactions wanting to update or acquire conflicting locks on that row must wait. Thus, two sessions cannot simultaneously rely on a row value while both hold update rights.

### 6.1. Execution Schedule When Using Locks

| Time | T1 | T2 |
|---|---|---|
| 1 | `BEGIN` | |
| 2 | `SELECT ... FOR UPDATE` → locks row, reads 10 | |
| 3 | | `BEGIN` |
| 4 | | `SELECT ... FOR UPDATE` → waits for T1 |
| 5 | Checks sufficient, UPDATE 10 → 3 | |
| 6 | `COMMIT`, releases lock | |
| 7 | | Acquires lock and reads new version, quantity 3 |
| 8 | | Checks 3 < 7, does not order; `ROLLBACK` |

In PostgreSQL under `READ COMMITTED`, a `SELECT FOR UPDATE` waiting on a row modified by another transaction locks and returns the updated row version if that transaction commits; if that transaction rolls back, it proceeds with the still-valid version. Under `REPEATABLE READ` or `SERIALIZABLE`, a row having changed since the snapshot can trigger a serialization error; the application must retry the entire transaction.

### 6.2. Keep Transactions Short

Do not hold locks while:

- Calling external payment services.
- Waiting for user confirmation in the UI.
- Sending emails or uploading files.
- Running unnecessarily multi-second tasks.

Holding locks long increases wait times, reduces throughput, and raises deadlock risk. Perform the reads/writes needing locks in a short transaction, and design external side effects through appropriate mechanisms such as an outbox or separate confirmation workflow.

### 6.3. Locking Multiple Rows and Deadlocks

If T1 locks row A then B, while T2 locks B then A, the two transactions can wait on each other. This is a **deadlock**. A useful rule is locking multiple rows in the same stable order (for example ascending `product_id` or `account_id`) across all transactions.

The DBMS can detect and abort one transaction to break the deadlock. The application must handle the error, roll back, and retry with bounded attempts and appropriate random delay; never loop infinitely.

## 7. Solution 3: Optimistic Concurrency with Version

Not every application wants to lock rows right at read time. When conflicts are rare and users can be asked to retry, you can use **optimistic concurrency control**.

Idea:

1. Read the row along with its `version` column.
2. Application computes the new value.
3. Update only if `version` still equals the version read.
4. If no rows are updated, data has changed; report a conflict or re-read and retry.

### 7.1. Version-Conditioned UPDATE

Suppose the application read `available_qty = 10`, `version = 0`:

```sql
UPDATE training_concurrency.inventory
SET available_qty = 3,
    version = version + 1
WHERE product_id = 1
  AND version = 0
RETURNING available_qty, version;
```

If another transaction already updated and incremented `version` to 1, the old UPDATE no longer matches `version = 0`; it returns 0 rows. The application detects the conflict and avoids overwriting new data.

### 7.2. Two-Session Schedule

| Step | T1 | T2 |
|---|---|---|
| 1 | Reads qty=10, version=0 | |
| 2 | | Reads qty=10, version=0 |
| 3 | UPDATE WHERE version=0 → succeeds, version=1 | |
| 4 | COMMIT | |
| 5 | | UPDATE WHERE version=0 → 0 rows |
| 6 | | Detects conflict; re-reads and decides whether to retry |

### 7.3. When to Use It?

Optimistic concurrency is appropriate when:

- Write conflicts are rare.
- Reads take long or users edit data before saving.
- The application can notify "data has changed, please reload."
- You want to avoid holding locks while users think.

It is unsuitable if conflicts occur constantly and retries add heavy load. A version column also does not replace business constraints such as `CHECK`, `UNIQUE`, or FKs.

## 8. Blocking Race Conditions with Constraints

Some check-then-act cases can be solved directly using a **unique constraint**.

### 8.1. Example: Username Does Not Exist Yet

```sql
CREATE TABLE training_concurrency.users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL UNIQUE
);
```

An error-prone pattern is checking before inserting:

```sql
SELECT 1
FROM training_concurrency.users
WHERE username = 'an';
```

If no row is found, the application then INSERTs. Two sessions can both see no `an` and both INSERT. Therefore, the `UNIQUE(username)` constraint must reside in the DBMS; the SELECT check can serve only for early user feedback, not as the uniqueness enforcement mechanism.

Then use:

```sql
INSERT INTO training_concurrency.users (username)
VALUES ('an')
ON CONFLICT (username) DO NOTHING
RETURNING user_id;
```

Only one session can create that username. The other session inserts no row and can read the existing account to return an appropriate result.

### 8.2. Constraints Protect Data at the DBMS Layer

| Mechanism | Example | Effect |
|---|---|---|
| `PRIMARY KEY` | `user_id` | Prevents two rows with the same identifier |
| `UNIQUE` | `username` | Prevents two rows with the same username |
| `CHECK` | `available_qty >= 0` | Prevents negative inventory state |
| `FOREIGN KEY` | `order.customer_id` | Prevents orders pointing to nonexistent customers |
| Conditional UPDATE | `WHERE available_qty >= quantity` | Checks and modifies quantity in the same statement |
| Version check | `WHERE version = old_version` | Detects data modified since read time |

Constraints are the final line of defense for data. Application-level checks improve UX, but **do not replace DBMS constraints** when multiple applications or sessions write concurrently.

### 8.3. Constraints Are Not Always Enough for Aggregate Rules

Suppose a class can have at most 30 students. A `CHECK` on individual enrollment rows cannot directly count the total rows in the class to enforce the cap. Two sessions can both count 29 and each add one student, leaving the class with 31 students.

Ways to handle this:

- Maintain a class row with an `enrolled_count` column and use a conditional UPDATE `WHERE enrolled_count < 30`, then insert the enrollment in the same transaction.
- Lock the class row with `SELECT ... FOR UPDATE`, check the count, and insert.
- Use `SERIALIZABLE` transactions and handle serialization failures/retries.
- Redesign the model so each seat/slot is a uniquely identified resource; use UNIQUE to prevent two people from claiming the same seat.

Rules spanning multiple rows require a **shared synchronization point** or suitable conflict detection; locking only a newly inserted enrollment row does not protect the class total.

## 9. Isolation Levels and Lost Updates in PostgreSQL

The isolation level governs how a transaction sees changes from other transactions and which anomalies the DBMS prevents.

### 9.1. READ COMMITTED

This is PostgreSQL's typical default level:

- Each statement gets its own snapshot when the statement starts.
- A subsequent SELECT in the same transaction can see newer committed data.
- UPDATE/DELETE statements that wait on another transaction modifying the same row process the latest version and re-evaluate the WHERE clause under `READ COMMITTED` rules.
- However, the application can still suffer lost updates if it computes a new value from an old read and writes a constant like `SET available_qty = 3`.

`READ COMMITTED` does not turn an application-side SELECT followed by an UPDATE into an atomic operation.

### 9.2. REPEATABLE READ

PostgreSQL implements `REPEATABLE READ` via snapshot isolation:

- Read statements within the transaction share the same snapshot.
- If a transaction tries to update a row already updated and committed by another transaction since its snapshot began, PostgreSQL aborts the transaction with a serialization error (e.g., `could not serialize access due to concurrent update`).
- The application must retry **the entire transaction** from the start, not merely re-run the final UPDATE against stale state.

This level prevents the single-row lost update shown above by rejecting the conflicting transaction, though it does not mean every multi-row business rule is automatically safe in every model.

### 9.3. SERIALIZABLE

PostgreSQL `SERIALIZABLE` adds detection for interactions that could yield results not equivalent to any valid serial order. The DBMS may abort a transaction with a serialization failure so the application retries.

In return:

- The application must implement retry logic.
- Dependency tracking overhead and retry frequency can increase.
- Long transactions increase conflict probability.
- Effects outside the DBMS (sending emails, calling payment APIs) are not rolled back automatically; separate design is needed to avoid duplicate execution.

### 9.4. Comparison Table

| PostgreSQL Isolation Level | Read Snapshot | Same-Row Update Conflict | What Must the Application Handle? |
|---|---|---|---|
| `READ COMMITTED` | Each statement gets a new snapshot | UPDATE may wait and update the new row; client-computed stale values can still overwrite | Use atomic UPDATE/locks/versioning and check results |
| `REPEATABLE READ` | One stable snapshot for the transaction | Updating a row modified since the snapshot can cause a serialization failure | Retry the entire transaction |
| `SERIALIZABLE` | Snapshot + serializability dependency checks | May abort when a non-serializable schedule is detected | Retry the entire transaction; keep transactions short |

### 9.5. Setting Isolation Level in PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Business read/write operations here.

COMMIT;
```

If commit or a statement raises a serialization failure, the application must roll back (if the transaction is still open/errored) and re-execute **the entire unit of work** against fresh data. Never retry only the last statement if earlier decisions relied on the old snapshot.

## 10. Deadlocks, Serialization Failures, and Retries

Two error types to distinguish:

- **Deadlock:** transactions wait on each other's locks in a cycle. The DBMS detects and aborts one side.
- **Serialization failure:** the DBMS rejects a transaction because it cannot guarantee results equivalent to a serial schedule under the isolation level.

Applications should:

1. Catch the exact retryable error codes (e.g., serialization failure `40001`, deadlock `40P01` in PostgreSQL).
2. Roll back the entire failed transaction.
3. Wait a short randomized duration (*backoff with jitter*) and retry up to a limit.
4. Do not retry permanent business errors like out-of-stock, username already exists, or invalid amount.
5. Ensure external side effects are idempotent or use an outbox to emit events after commit.

Never retry infinitely, as that can overload the system precisely during high contention.

## 11. Process for Choosing a Solution

| Scenario | Usually Suitable Solution | Reason |
|---|---|---|
| Decrementing stock on one row, simple condition | Atomic conditional UPDATE | Checks and updates in one statement |
| Reading multiple attributes then deciding to update | `SELECT ... FOR UPDATE` | Holds lock during check and write |
| User editing a form slowly, rare conflicts | Version column | Avoids holding locks while user edits |
| Disallowing duplicate usernames/business codes | `UNIQUE` + `INSERT ... ON CONFLICT` | DBMS enforces uniqueness |
| Multi-row aggregate rules | Coordination row lock, counter row, or SERIALIZABLE | Needs synchronization on a common business point |
| Multi-step transactions with deadlock risk | Consistent lock ordering + retry | Reduces deadlocks and recovers on conflict |

### 11.1. Suggested Decision Tree

```mermaid
flowchart TD
    A["Can condition and update be combined in one SQL?"] -->|Yes| B["Atomic conditional UPDATE"]
    A -->|No| C["Need to read then decide on the same row?"]
    C -->|Yes| D["SELECT FOR UPDATE"]
    C -->|No| E["Are conflicts rare and retry prompt acceptable?"]
    E -->|Yes| F["Version / optimistic concurrency"]
    E -->|No| G["UNIQUE constraint or SERIALIZABLE / redesign"]
```

This is an initial selection guide. Real systems often combine multiple mechanisms: atomic UPDATE to reserve stock, UNIQUE to prevent duplicate requests, and idempotency keys to handle client retries.

## 12. Comprehensive Example: Safe Order Placement

Suppose an API receives a product purchase request with a unique `request_key`. Order placement must:

1. Decrement inventory if sufficient.
2. Create a reservation/order.
3. Commit both changes together.

If inserting the reservation fails, the inventory deduction must also roll back. The CTE in section 5.2 puts the inventory update and INSERT in the same statement; if the system also has orders, order items, and audit tables, all related writes must go into the same transaction.

### 12.1. Business Flow

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as PostgreSQL
    A->>DB: UPDATE inventory WHERE available_qty >= quantity
    DB-->>A: RETURNING 1 row or 0 rows
    alt Row updated
        A->>DB: INSERT reservation with request_key
        DB-->>A: reservation_id
        A->>DB: COMMIT
        DB-->>A: COMMIT succeeded
    else Insufficient stock
        A->>DB: ROLLBACK
        DB-->>A: No reservation created
    end
```

### 12.2. Points to Verify

- The inventory update must return exactly one row; never ignore `RETURNING`.
- `request_key` must have a UNIQUE constraint so the same request cannot create two reservations.
- The reservation must be created in the same transaction as the inventory update.
- If commit times out, the application looks up by `request_key` before retrying.
- If an order has multiple products, define how multiple rows are locked/updated in a stable order and roll back everything if any item is short.
- Sending emails or calling payment gateways must not be treated as auto-rollbackable parts of the DB transaction; use an outbox or separate coordination.

## 13. Testing Lost Update and Check-Then-Act

### 13.1. Two-Session Testing

In a practice database:

1. Reset inventory to 10.
2. Open two SQL sessions.
3. Test the schedule where both sessions read 10 and then update with the constant 3; observe lost update.
4. Reset inventory back to 10.
5. Test both sessions running an atomic conditional UPDATE subtracting 7; only one session gets a row back.
6. Reset again and test `SELECT FOR UPDATE`; the second session must wait and then read the new state.
7. Test version checks; one session succeeds, the other gets 0 rows and handles the conflict.

Do not run these tests on production data. You can run them in two `psql` terminals or two independent connections in an admin tool.

### 13.2. What to Observe

| Test Method | Expected Result When Two Requests Take 7 from 10 |
|---|---|
| Read then write constant 3 | Both may report success; one deduction is lost |
| Atomic conditional UPDATE | One succeeds; the other has insufficient stock and updates 0 rows |
| `SELECT FOR UPDATE` | Second session waits; reads quantity after first commits |
| Version check | One update succeeds; the other detects stale version |
| `SERIALIZABLE` | One transaction may hit a serialization failure; application must retry the whole thing |

### 13.3. Do Not Look Only at the Final Balance

Store request keys and outcome statuses to reconcile:

- How many requests were accepted?
- How many reservations were created?
- Does the total reserved quantity exceed initial stock?
- Did a single `request_key` create multiple reservations?
- Were any transactions rolled back or retried?

A final balance of 3 is not enough to prove correctness: either only one request succeeded, or both succeeded while one deduction was lost. Always reconcile **both business events and balances**.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "UPDATE automatically prevents lost updates in every case." | UPDATE locks the row, but a constant calculated from an old read can still overwrite. |
| "SELECT immediately followed by UPDATE has no race." | Another transaction can alter data between the two statements without protection. |
| "CHECK available_qty >= 0 prevents overselling." | It prevents negative numbers, not two requests acting on the same stale read. |
| "READ COMMITTED makes all read-then-write operations safe." | Each statement has its own snapshot; application decisions can become stale. |
| "SELECT FOR UPDATE locks the entire table." | It locks the selected rows with the appropriate lock mode, not the whole table exclusively. |
| "UNIQUE in the application is enough." | Two sessions can check concurrently before writing; a DBMS UNIQUE constraint is required. |
| "SERIALIZABLE means errors never happen." | The DBMS can abort transactions; the application must retry. |
| "On retry, only re-run the last statement." | Earlier decisions used an old snapshot; the entire transaction must be retried. |
| "Holding locks longer is safer." | Long locks reduce throughput and increase waits/deadlocks. |
| "Idempotency keys make transactions durable on their own." | They prevent duplicate processing on retry; WAL/commit and recovery protect committed data. |
| "Two child rows sharing an FK cannot multiply results." | Joining two 1:N branches together can cause an N×M fan-out. |

## 15. Practice Exercises

### Exercise 1. Identifying Lost Update

Two sessions both read `available_qty = 12`. T1 needs 5, T2 needs 4. Both compute the new value in the application and write remaining quantities 7 and 8 respectively.

1. If T1 writes 7 and then T2 writes 8, what is the final value?
2. Business-wise, what should the correct value be if both requests are accepted?
3. Which change was lost?

### Exercise 2. Writing an Atomic Conditional UPDATE

Write a SQL statement subtracting 4 units from `product_id = 1` only when at least 4 remain. Use `RETURNING` so the application knows whether the operation succeeded.

### Exercise 3. Check-Then-Act in Seat Booking

A show has one seat `A10`. Two people both run SELECT to check that the seat is not in the booking table yet, then INSERT. Propose an appropriate PK/UNIQUE constraint so the DBMS lets only one person reserve the seat.

### Exercise 4. Optimistic Version

A row has `version = 5`. Write an UPDATE statement changing the product name that succeeds only if version is still 5; increment version to 6 and return the result.

### Exercise 5. Isolation and Retry

In PostgreSQL `REPEATABLE READ`, T1 begins a transaction and reads a row. T2 modifies that row and commits. T1 then UPDATEs the same row.

1. Why might T1 receive a serialization failure?
2. Should the application retry the UPDATE statement or the entire transaction?

### Exercise 6. Capping Total Enrollments

A class allows at most 30 students. Currently 29 are enrolled. Two transactions both count 29 and each inserts one student. State two design approaches to prevent exceeding the limit.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** The final value in order T1 then T2 is 8. The correct value if both orders are accepted is `12 - 5 - 4 = 3`. T1's deduction of 5 was overwritten when T2 wrote 8 computed from the initial read.

**Exercise 2.**

```sql
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 4
WHERE product_id = 1
  AND available_qty >= 4
RETURNING product_id, available_qty;
```

One returned row means the update succeeded; no rows means insufficient quantity or product not found.

**Exercise 3.** Create `PRIMARY KEY (show_id, seat_code)` or `UNIQUE (show_id, seat_code)` on the booking table. Two sessions may both check that the seat is open, yet only one INSERT succeeds; the other receives a unique violation or handles it with `ON CONFLICT DO NOTHING` and reports that the seat is already taken.

**Exercise 4.**

```sql
UPDATE training_concurrency.inventory
SET product_name = 'New Mechanical Keyboard',
    version = version + 1
WHERE product_id = 1
  AND version = 5
RETURNING product_id, product_name, version;
```

If version is no longer 5, no rows are updated; the application must re-read and handle the conflict.

**Exercise 5.** T1's snapshot started before T2's change. PostgreSQL `REPEATABLE READ` does not allow T1 to overwrite a row updated by another transaction after T1's snapshot; T1 can be aborted with a serialization failure. The application must roll back and retry **the entire transaction** so all decisions are evaluated on a fresh snapshot.

**Exercise 6.** Two approaches:

1. Keep a `classes` row with an `enrolled_count` column; use conditional UPDATE `SET enrolled_count = enrolled_count + 1 WHERE enrolled_count < 30 RETURNING ...`, then INSERT the enrollment in the same transaction.
2. Lock the class row with `SELECT ... FOR UPDATE`, count/check quantity, INSERT, and commit in the same transaction.

`SERIALIZABLE` with full-transaction retry can also be used if designed appropriately. Merely counting and then INSERTing without locks/constraints still has a race condition.

</details>

## 16. Summary

- **Lost update** occurs when a transaction writes a value computed from stale data and overwrites another transaction's change.
- **Check-then-act** is dangerous when a condition is checked at one point while the action runs later and data can change in between.
- **Atomic conditional UPDATE** is usually the cleanest approach when the condition and change lie on the same row; check `RETURNING` row counts before creating related records.
- **SELECT FOR UPDATE** fits cases needing to read, check, and update in the same transaction; keep transactions short and lock multiple rows in a consistent order.
- **Optimistic version checks** detect data modified since read time; on conflict, do not overwrite and require re-processing.
- **PRIMARY KEY, UNIQUE, CHECK, and FOREIGN KEY** enforce invariants in the DBMS; applications must not rely solely on a pre-INSERT SELECT check.
- `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` behave differently; PostgreSQL may abort transactions due to serialization failures or deadlocks, so applications must retry at the proper scope.
- Idempotency keys ensure safe client retries, but do not replace transactions, WAL, or durability.

Before implementing a concurrent write operation, ask yourself: **"Will the condition I just checked still hold at the moment of writing, and what DBMS mechanism protects that condition?"**. Answering this question prevents lost updates, overselling, and many other data contention bugs.
